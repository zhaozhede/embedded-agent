import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from embedded_driver_pipeline.llm import ChatResponse
from embedded_driver_pipeline.project_chat import chat_with_project, _messages, _messages_with_tool_results, _retrieval_query
from embedded_driver_pipeline.project_workspace import create_project


class ProjectChatTest(unittest.TestCase):
    def test_messages_include_parsed_hardware_evidence(self):
        messages = _messages(
            "demo",
            {
                "digest": "abc",
                "files": [],
                "document_index": {},
                "parsed_artifacts": [{"path": "output/pin_map.json", "sha256": "123", "text_excerpt": "PB10"}],
            },
            [],
            [],
            [],
            [{"path": "output/pin_map.json", "sha256": "123", "text": '{"pin":"PB10","signal":"USART3_TX"}'}],
            {},
            [],
            "前三个问题从原理图查询",
        )
        joined = "\n".join(message["content"] for message in messages)
        self.assertIn("Kimi 已解析的原理图硬件证据", joined)
        self.assertIn("USART3_TX", joined)

    def test_messages_skip_stale_assistant_guesses_when_hardware_facts_exist(self):
        messages = _messages(
            "demo",
            {"digest": "abc", "files": [], "document_index": {}, "parsed_artifacts": []},
            [],
            [],
            [],
            [],
            {
                "source": "output/pin_map.json",
                "authoritative": True,
                "pin_roles": {
                    "PA1": [{"signal": "LED", "net": "LED", "evidence": "D2 blue User LED"}],
                    "PA2": [{"signal": "USART2_TX", "net": "USART2_TX", "evidence": "ESP8266 uses USART2"}],
                    "PA3": [{"signal": "USART2_RX", "net": "USART2_RX", "evidence": "ESP8266 uses USART2"}],
                },
            },
            [
                {"role": "user", "content": "控制 ESP8266 和 LED"},
                {"role": "assistant", "content": "错误猜测：PC13 LED, USART3 PB10/PB11"},
            ],
            "请继续",
        )
        joined = "\n".join(message["content"] for message in messages)
        self.assertIn("当前权威硬件事实", joined)
        self.assertIn("PA1", joined)
        self.assertNotIn("错误猜测", joined)

    def test_messages_include_selected_manual_catalog_and_retrieved_chunks(self):
        messages = _messages(
            "demo",
            {
                "digest": "abc",
                "files": [{"path": "derived/selected_manuals.md"}],
                "document_index": {},
                "parsed_artifacts": [],
            },
            [],
            [
                {
                    "manual_id": "esp",
                    "filename": "ESP8266WiFi 模块用户手册V1.0.pdf",
                    "page": 25,
                    "title": "设置波特率：AT+CIOBAUD",
                    "text": "默认波特率是9600",
                }
            ],
            [
                {
                    "manual_id": "esp",
                    "filename": "ESP8266WiFi 模块用户手册V1.0.pdf",
                    "available_for_search": True,
                    "topics": ["第 25 页 · 设置波特率：AT+CIOBAUD"],
                }
            ],
            [],
            {},
            [],
            "ESP8266 怎么初始化",
        )
        joined = "\n".join(message["content"] for message in messages)
        self.assertIn("项目已选手册清单", joined)
        self.assertIn("manual_search", joined)
        self.assertIn("默认波特率是9600", joined)

    def test_esp8266_retrieval_query_adds_uart_manual_terms(self):
        query = _retrieval_query(
            "生成联网功能",
            {"esp8266_modules": [{"name": "P5_ESP8266_WIFI"}]},
        )
        self.assertIn("AT+CIOBAUD", query)
        self.assertIn("波特率", query)

    def test_messages_require_chinese_visible_reasoning(self):
        messages = _messages(
            "demo",
            {"digest": "abc", "files": [], "document_index": {}, "parsed_artifacts": []},
            [],
            [],
            [],
            [],
            {},
            [],
            "整理需求",
        )
        system_prompt = messages[0]["content"]
        self.assertIn("reasoning_content", system_prompt)
        self.assertIn("思维链", system_prompt)
        self.assertIn("避免输出", system_prompt)
        self.assertIn("The user wants", system_prompt)
        self.assertIn("点击页面操作区的“生成工程”按钮", system_prompt)
        self.assertIn("不要告诉用户在聊天框输入“生成工程”", system_prompt)

    def test_tool_followup_keeps_reasoning_content_for_deepseek_thinking_mode(self):
        messages = _messages_with_tool_results(
            [],
            {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "",
                            "reasoning_content": "<｜｜DSML｜｜tool_calls>...</｜｜DSML｜｜tool_calls>",
                        }
                    }
                ]
            },
            None,  # type: ignore[arg-type]
            Path("."),
            [],
            [],
            None,
        )

        self.assertEqual(messages[-1]["reasoning_content"], "<｜｜DSML｜｜tool_calls>...</｜｜DSML｜｜tool_calls>")

    def test_chat_loops_local_manual_tools_until_final_answer(self):
        payloads = []

        def raw_response(reasoning: str, content: str = "", tool_call_id: str | None = None, query: str = ""):
            message = {"role": "assistant", "content": content, "reasoning_content": reasoning}
            finish_reason = "stop"
            if tool_call_id:
                finish_reason = "tool_calls"
                message["tool_calls"] = [
                    {
                        "id": tool_call_id,
                        "type": "function",
                        "function": {
                            "name": "manual_search",
                            "arguments": json.dumps({"query": query, "limit": 1}, ensure_ascii=False),
                        },
                    }
                ]
            return {
                "choices": [
                    {
                        "index": 0,
                        "message": message,
                        "finish_reason": finish_reason,
                    }
                ],
                "usage": {},
            }

        responses = [
            ChatResponse("deepseek-v4-pro", "", raw_response("r1", tool_call_id="call-1", query="AT+CWSAP"), 0.1),
            ChatResponse("deepseek-v4-pro", "", raw_response("r2", tool_call_id="call-2", query="AT+CIPSERVER"), 0.1),
            ChatResponse("deepseek-v4-pro", "最终回答", raw_response("r3", content="最终回答"), 0.1),
        ]

        class FakeClient:
            def __init__(self, *args, **kwargs):
                pass

            def chat_completions(self, payload, input_files=None, on_stream_delta=None):
                payloads.append(payload)
                return responses.pop(0)

        events = []
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp) / "user_file", "demo")
            manual_root = Path(tmp) / "manuals"
            with patch("embedded_driver_pipeline.project_chat.OpenAICompatibleClient", FakeClient), patch(
                "embedded_driver_pipeline.project_chat.selected_manual_catalog_for_project",
                return_value=[{"manual_id": "esp", "filename": "ESP8266.pdf", "available_for_search": True}],
            ), patch(
                "embedded_driver_pipeline.project_chat.search_project_manuals",
                return_value=[{"manual_id": "esp", "filename": "ESP8266.pdf", "page": 1, "title": "AT", "text": "AT 命令"}],
            ):
                result = chat_with_project(
                    workspace,
                    "查 ESP8266 TCP server",
                    manual_root=manual_root,
                    on_stream_delta=lambda delta: events.append(delta),
                )

        self.assertEqual(result["reply"], "最终回答")
        self.assertEqual(len(payloads), 3)
        self.assertIn("tools", payloads[1])
        self.assertIn("tools", payloads[2])
        self.assertEqual(payloads[1]["messages"][-2]["reasoning_content"], "r1")
        self.assertEqual(payloads[2]["messages"][-2]["reasoning_content"], "r2")
        self.assertTrue(any("本地工具 manual_search" in event.get("content", "") for event in events))


if __name__ == "__main__":
    unittest.main()
