import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from embedded_driver_pipeline.llm import ChatResponse
from embedded_driver_pipeline.project_chat import (
    REQUIREMENTS_SUMMARY_END,
    REQUIREMENTS_SUMMARY_START,
    chat_with_project,
    requirements_summary_status,
    write_requirements_log,
    _messages,
    _messages_with_tool_results,
    _retrieval_query,
)
from embedded_driver_pipeline.project_workspace import append_chat, create_project, save_upload, update_metadata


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
            {"target": {"vendor": "STMicroelectronics", "chip": "STM32F103C8T6"}},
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
            {"target": {"vendor": "STMicroelectronics", "chip": "STM32F103C8T6"}},
            [],
            "ESP8266 怎么初始化",
        )
        joined = "\n".join(message["content"] for message in messages)
        self.assertIn("项目已选手册清单", joined)
        self.assertIn("manual_search", joined)
        self.assertIn("默认波特率是9600", joined)

    def test_tool_result_messages_cover_every_requested_tool_call(self):
        tool_calls = [
            {
                "id": f"call-{index}",
                "type": "function",
                "function": {
                    "name": "project_doc_search",
                    "arguments": json.dumps({"query": f"query {index}", "limit": 1}),
                },
            }
            for index in range(6)
        ]
        raw = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": tool_calls,
                    }
                }
            ]
        }

        messages = _messages_with_tool_results([], raw, None, None, tool_calls, [], None)
        tool_messages = [message for message in messages if message.get("role") == "tool"]

        self.assertEqual(len(tool_messages), 6)
        self.assertEqual({message["tool_call_id"] for message in tool_messages}, {f"call-{index}" for index in range(6)})
        self.assertIn("执行上限", tool_messages[-1]["content"])

    def test_messages_include_cubemx_ioc_summary_as_stable_fact(self):
        messages = _messages(
            "demo",
            {
                "digest": "abc",
                "files": [],
                "document_index": {
                    "protocol_highlights": [
                        {
                            "path": "uploads/protocol.xlsx",
                            "sheet": "串口协议",
                            "row": 3,
                            "text": "数据帧基础格式：包头1，包头2，长度，功能字，数据，校验位；包头为0x7E 0x23；校验位为累加和低8位",
                        }
                    ]
                },
                "parsed_artifacts": [],
                "cubemx_ioc_summary": {
                    "available": True,
                    "summary_lines": ["USART2；配置 VirtualMode=VM_ASYNC；引脚 PA2=USART2_TX, PA3=USART2_RX；NVIC 已启用"],
                },
            },
            [],
            [],
            [],
            [],
            {"target": {"vendor": "STMicroelectronics", "chip": "STM32F103C8T6"}},
            [],
            "USART2 配置了吗",
        )
        joined = "\n".join(message["content"] for message in messages)
        self.assertIn("cubemx_ioc_summary", joined)
        self.assertIn("PA2=USART2_TX", joined)
        self.assertIn("project_protocol_highlights", joined)
        self.assertIn("0x7E 0x23", joined)

    def test_retrieval_query_adds_generic_terms_from_hardware_facts(self):
        query = _retrieval_query(
            "生成联网功能",
            {
                "modules": [{"name": "P5_ESP8266_WIFI", "interface": "UART/GPIO"}],
                "peripherals": [{"name": "USART2", "type": "UART", "pins": ["PA2", "PA3"]}],
            },
        )
        self.assertIn("P5_ESP8266_WIFI", query)
        self.assertIn("USART2", query)
        self.assertIn("PA2", query)

    def test_messages_require_chinese_visible_reasoning(self):
        messages = _messages(
            "demo",
            {"digest": "abc", "files": [], "document_index": {}, "parsed_artifacts": []},
            [],
            [],
            [],
            [],
            {"target": {"vendor": "STMicroelectronics", "chip": "STM32F103C8T6"}},
            [],
            "整理需求",
        )
        system_prompt = messages[0]["content"]
        self.assertIn("reasoning_content", system_prompt)
        self.assertIn("思维链", system_prompt)
        self.assertIn("避免输出", system_prompt)
        self.assertIn("The user wants", system_prompt)
        self.assertIn("按页面下一步打开代码智能体", system_prompt)
        self.assertIn("不要告诉用户在聊天框输入“生成工程”", system_prompt)
        self.assertIn("不要把 IMU 协议表中的地址或寄存器事实套用到 OLED", system_prompt)
        self.assertIn("不要用控制器手册的通用规格覆盖用户给出的模块规格", system_prompt)
        self.assertIn("如果用户已明确给出工程参数", system_prompt)
        self.assertIn(REQUIREMENTS_SUMMARY_START, system_prompt)
        self.assertIn("结构化需求摘要块", system_prompt)
        self.assertIn("生成文件树", system_prompt)
        self.assertIn("Inc/main.h", system_prompt)
        self.assertIn("Inc/board_config.h", system_prompt)
        self.assertIn("Inc/debug_log.h", system_prompt)
        self.assertIn("Src/debug_log.c", system_prompt)
        self.assertIn("Inc/driver_api.h", system_prompt)
        self.assertIn("Inc/modules/<module>.h", system_prompt)
        self.assertIn("Src/modules/<module>.c", system_prompt)

    def test_messages_preserve_latest_summary_even_when_assistant_history_skipped(self):
        messages = _messages(
            "demo",
            {"digest": "abc", "files": [], "document_index": {}, "parsed_artifacts": []},
            [],
            [],
            [],
            [],
            {"source": "output/analysis/pin_map.json", "authoritative": True, "pin_roles": {"PA1": []}},
            [
                {"role": "user", "content": "第一轮需求"},
                {
                    "role": "assistant",
                    "content": (
                        "回复\n"
                        f"{REQUIREMENTS_SUMMARY_START}\n"
                        "### 项目目标\n- A\n\n"
                        "### 生成文件树\n- `Inc/a.h`: A 接口。\n"
                        f"{REQUIREMENTS_SUMMARY_END}"
                    ),
                },
            ],
            "继续补充",
        )

        joined = "\n".join(message["content"] for message in messages)
        self.assertIn("上一轮已经沉淀的结构化需求摘要", joined)
        self.assertIn("`Inc/a.h`", joined)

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

    def test_chat_can_search_project_uploaded_docs_without_manual_library(self):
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
                            "name": "project_doc_search",
                            "arguments": json.dumps({"query": query, "limit": 2}, ensure_ascii=False),
                        },
                    }
                ]
            return {
                "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}],
                "usage": {},
            }

        responses = [
            ChatResponse("deepseek-v4-pro", "", raw_response("r1", tool_call_id="call-1", query="IMU 帧头 校验 输出频率"), 0.1),
            ChatResponse("deepseek-v4-pro", "协议已确认", raw_response("r2", content="协议已确认"), 0.1),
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
            save_upload(workspace, "protocol.txt", "IMU 帧头 0x7E 0x23；校验位为逐字节累加；默认输出频率 25Hz。".encode("utf-8"))
            with patch("embedded_driver_pipeline.project_chat.OpenAICompatibleClient", FakeClient):
                result = chat_with_project(
                    workspace,
                    "IMU 协议帧格式是什么",
                    on_stream_delta=lambda delta: events.append(delta),
                )

        self.assertEqual(result["reply"], "协议已确认")
        self.assertEqual(len(payloads), 2)
        tool_names = [tool["function"]["name"] for tool in payloads[0]["tools"]]
        self.assertEqual(tool_names, ["project_doc_search"])
        self.assertGreaterEqual(result["local_tool_results"][0]["chunk_count"], 1)
        self.assertTrue(any("本地工具 project_doc_search" in event.get("content", "") for event in events))

    def test_requirements_log_uses_latest_deepseek_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp) / "user_file", "demo")
            analysis_dir = workspace.output_dir / "analysis"
            analysis_dir.mkdir(parents=True, exist_ok=True)
            (analysis_dir / "pin_map.json").write_text(
                json.dumps(
                    {
                        "target": {"chip": "STM32F103C8T6", "package": "LQFP48"},
                        "led_circuits": [
                            {
                                "name": "USER_LED",
                                "gpio_pin": "PA1",
                                "drive_polarity": "active_low",
                                "on_level": "GPIO_LOW",
                            }
                        ],
                        "pins": [
                            {"pin": "PA0", "signal": "KEY", "evidence": "KEY ↔ PA0"},
                            {"pin": "PA2", "signal": "USART2_TX", "evidence": "ESP8266 USART2_TX"},
                            {"pin": "PA3", "signal": "USART2_RX", "evidence": "ESP8266 USART2_RX"},
                            {"pin": "PA9", "signal": "USART1_TX", "evidence": "CH340G debug TX"},
                            {"pin": "PA10", "signal": "USART1_RX", "evidence": "CH340G debug RX"},
                        ],
                        "modules": [{"name": "ESP8266 WIFI模块", "interface": "UART"}],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            append_chat(workspace, "user", "原始用户说了一大段未整理需求")
            append_chat(
                workspace,
                "assistant",
                (
                    "已整理当前需求。\n"
                    f"{REQUIREMENTS_SUMMARY_START}\n"
                    "### 项目目标\n"
                    "- 生成一个可构建的 STM32 固件工程。\n\n"
                    "### 已确认功能需求\n"
                    "- 功能 A 来自当前需求对话。\n"
                    "- 功能 B 需要遵守硬件事实。\n\n"
                    "### 硬件事实约束\n"
                    "- 具体引脚以 `output/analysis/pin_map.json` 为准。\n\n"
                    "### 建议模块拆分\n"
                    "- `Inc/modules/feature_a.h` / `Src/modules/feature_a.c`：实现功能 A。\n\n"
                    "### 生成文件树\n"
                    "- `Inc/main.h`: 主头文件，放全局声明和 HAL 入口声明。\n"
                    "- `Inc/board_config.h`: 板级引脚和串口配置。\n"
                    "- `Inc/debug_log.h`: 调试日志接口。\n"
                    "- `Src/main.c`: 系统初始化和主循环调度。\n"
                    "- `Inc/driver_api.h`: embedded-agent 统一入口声明。\n"
                    "- `Src/driver_api.c`: 调用需求模块并实现 Driver_Init/Driver_Tick。\n"
                    "- `Src/debug_log.c`: 调试日志输出实现。\n"
                    "- `Inc/modules/feature_a.h`: 功能 A 对外接口。\n"
                    "- `Src/modules/feature_a.c`: 功能 A 实现。\n"
                    "- `Makefile`: 纳入 Src/modules/*.c。\n\n"
                    "### 验收标准\n"
                    "- 工程能编译通过。\n"
                    f"{REQUIREMENTS_SUMMARY_END}"
                ),
            )

            write_requirements_log(workspace)

            text = (workspace.root / "requirements.md").read_text(encoding="utf-8")
            status = requirements_summary_status(workspace)

        self.assertIn("## 结构化需求摘要", text)
        self.assertIn("功能 A 来自当前需求对话", text)
        self.assertIn("`Inc/modules/feature_a.h` / `Src/modules/feature_a.c`", text)
        self.assertIn("### 生成文件树", text)
        self.assertIn("Inc/main.h", text)
        self.assertIn("Src/driver_api.c", text)
        self.assertIn("Inc/modules/feature_a.h", text)
        self.assertNotIn("## embedded-agent 通用支撑文件规划", text)
        self.assertIn("## 权威硬件事实来源", text)
        self.assertIn("output/analysis/pin_map.json", text)
        self.assertIn("## 原始需求对话来源", text)
        self.assertIn("chat_history.jsonl", text)
        self.assertNotIn("原始用户说了一大段未整理需求", text)
        self.assertTrue(status["ready"])

    def test_requirements_status_rejects_summary_without_file_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp) / "user_file", "demo")
            update_metadata(workspace, {"target_vendor": "STMicroelectronics", "target_chip": "STM32F103C8T6"})
            append_chat(
                workspace,
                "assistant",
                (
                    f"{REQUIREMENTS_SUMMARY_START}\n"
                    "### 项目目标\n- A\n\n"
                    "### 验收标准\n- 编译通过。\n"
                    f"{REQUIREMENTS_SUMMARY_END}"
                ),
            )

            status = requirements_summary_status(workspace)

        self.assertFalse(status["ready"])
        self.assertTrue(any("生成文件树" in item for item in status["missing"]))

    def test_requirements_log_adds_generic_support_plan_when_summary_omits_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp) / "user_file", "demo")
            append_chat(
                workspace,
                "assistant",
                (
                    f"{REQUIREMENTS_SUMMARY_START}\n"
                    "### 项目目标\n- A\n\n"
                    "### 生成文件树\n"
                    "- `Inc/main.h`: 主头文件。\n"
                    "- `Src/main.c`: 主循环。\n"
                    "- `Inc/driver_api.h`: 统一入口声明。\n"
                    "- `Src/driver_api.c`: 统一入口实现。\n"
                    "- `Inc/modules/feature_a.h`: 功能接口。\n"
                    "- `Src/modules/feature_a.c`: 功能实现。\n"
                    "- `Makefile`: 构建入口。\n\n"
                    "### 验收标准\n- 编译通过。\n"
                    f"{REQUIREMENTS_SUMMARY_END}"
                ),
            )

            write_requirements_log(workspace)
            text = (workspace.root / "requirements.md").read_text(encoding="utf-8")

        self.assertIn("## embedded-agent 通用支撑文件规划", text)
        self.assertIn("board_config", text)
        self.assertIn("debug_log", text)

    def test_requirements_status_rejects_file_tree_without_required_architecture(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp) / "user_file", "demo")
            append_chat(
                workspace,
                "assistant",
                (
                    f"{REQUIREMENTS_SUMMARY_START}\n"
                    "### 项目目标\n- A\n\n"
                    "### 生成文件树\n"
                    "- `Inc/feature_a.h`: 功能 A 接口。\n"
                    "- `Src/feature_a.c`: 功能 A 实现。\n\n"
                    "### 验收标准\n- 编译通过。\n"
                    f"{REQUIREMENTS_SUMMARY_END}"
                ),
            )

            status = requirements_summary_status(workspace)

        self.assertFalse(status["ready"])
        self.assertTrue(any("主入口" in item or "main 骨架" in item for item in status["missing"]))
        self.assertTrue(any("driver_api" in item for item in status["missing"]))
        self.assertTrue(any("模块目录" in item for item in status["missing"]))

    def test_requirements_status_accepts_directory_tree_file_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp) / "user_file", "demo")
            append_chat(
                workspace,
                "assistant",
                (
                    f"{REQUIREMENTS_SUMMARY_START}\n"
                    "### 项目目标\n- A\n\n"
                    "### 生成文件树\n"
                    "```\n"
                    "Inc/\n"
                    "├── main.h\n"
                    "├── driver_api.h\n"
                    "├── modules/\n"
                    "│   └── feature_a.h\n"
                    "Src/\n"
                    "├── main.c\n"
                    "├── driver_api.c\n"
                    "├── modules/\n"
                    "│   └── feature_a.c\n"
                    "```\n\n"
                    "### 验收标准\n- 编译通过。\n"
                    f"{REQUIREMENTS_SUMMARY_END}"
                ),
            )

            status = requirements_summary_status(workspace)

        self.assertTrue(status["ready"], status["missing"])

    def test_requirements_status_accepts_cubemx_tree_with_subsection_main_hook(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp) / "user_file", "demo")
            update_metadata(workspace, {"target_vendor": "STMicroelectronics", "target_chip": "STM32F103C8T6"})
            append_chat(
                workspace,
                "assistant",
                (
                    f"{REQUIREMENTS_SUMMARY_START}\n"
                    "### 项目目标\n- A\n\n"
                    "## 生成文件树（基于 CubeMX 工程 + embedded-agent overlay 增量修改）\n"
                    "```\n"
                    "Core/Inc/board_config.h\n"
                    "Core/Inc/driver_api.h\n"
                    "Core/Inc/ea_modules/feature_a.h\n"
                    "Core/Src/driver_api.c\n"
                    "Core/Src/ea_modules/feature_a.c\n"
                    "embedded_agent.mk\n"
                    "```\n\n"
                    "### CubeMX 基座最小接入\n"
                    "- `Core/Src/main.c`：USER CODE 区调用 `Driver_Init()` 和 `Driver_Tick()`。\n"
                    "- `Core/Inc/main.h`：保留 CubeMX 主头文件。\n\n"
                    "### 验收标准\n- 编译通过。\n"
                    f"{REQUIREMENTS_SUMMARY_END}"
                ),
            )

            status = requirements_summary_status(workspace)

        self.assertTrue(status["ready"], status["missing"])

    def test_requirements_status_accepts_cubemx_base_existing_main_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp) / "user_file", "demo")
            base = workspace.output_dir / "base_project" / "cubemx"
            (base / "Core" / "Inc").mkdir(parents=True)
            (base / "Core" / "Src").mkdir(parents=True)
            (base / "Core" / "Inc" / "main.h").write_text("#pragma once\n", encoding="utf-8")
            (base / "Core" / "Src" / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
            (workspace.output_dir / "base_project").mkdir(parents=True, exist_ok=True)
            (workspace.output_dir / "base_project" / "project_base.json").write_text(
                json.dumps(
                    {
                        "type": "cubemx_project",
                        "toolchain": "makefile",
                        "project_root": str(base),
                        "path": str(base),
                        "usable_as_base": True,
                    }
                ),
                encoding="utf-8",
            )
            update_metadata(
                workspace,
                {
                    "target_vendor": "STMicroelectronics",
                    "target_chip": "STM32F103C8T6",
                },
            )
            append_chat(
                workspace,
                "assistant",
                (
                    f"{REQUIREMENTS_SUMMARY_START}\n"
                    "### 项目目标\n- A\n\n"
                    "### 生成文件树\n"
                    "- `Core/Src/main.c`：USER CODE 区调用 `Driver_Init()` 和 `Driver_Tick()`。\n"
                    "- `Core/Inc/driver_api.h`：统一入口声明。\n"
                    "- `Core/Src/driver_api.c`：统一入口实现。\n"
                    "- `Core/Inc/ea_modules/feature_a.h`：功能接口。\n"
                    "- `Core/Src/ea_modules/feature_a.c`：功能实现。\n"
                    "- `embedded_agent.mk`：构建增量。\n\n"
                    "### 验收标准\n- 编译通过。\n"
                    f"{REQUIREMENTS_SUMMARY_END}"
                ),
            )

            status = requirements_summary_status(workspace)

        self.assertTrue(status["ready"], status["missing"])

    def test_requirements_status_accepts_cubemx_overlay_tree_with_bsp_sibling(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp) / "user_file", "demo")
            update_metadata(workspace, {"target_vendor": "STMicroelectronics", "target_chip": "STM32F103C8T6"})
            append_chat(
                workspace,
                "assistant",
                (
                    f"{REQUIREMENTS_SUMMARY_START}\n"
                    "### 项目目标\n- A\n\n"
                    "### 生成文件树\n"
                    "```\n"
                    "Core/Inc/\n"
                    "├── main.h\n"
                    "├── board_config.h\n"
                    "├── driver_api.h\n"
                    "├── ea_bsp/\n"
                    "│   └── bsp_led.h\n"
                    "├── ea_modules/\n"
                    "│   └── feature_a.h\n"
                    "Core/Src/\n"
                    "├── main.c\n"
                    "├── driver_api.c\n"
                    "├── ea_bsp/\n"
                    "│   └── bsp_led.c\n"
                    "├── ea_modules/\n"
                    "│   └── feature_a.c\n"
                    "embedded_agent.mk\n"
                    "```\n\n"
                    "### CubeMX 基座最小接入\n"
                    "- `Core/Src/main.c`：USER CODE 区调用 `Driver_Init()` 和 `Driver_Tick()`。\n"
                    "- `Core/Inc/main.h`：保留 CubeMX 主头文件。\n\n"
                    "### 验收标准\n- 编译通过。\n"
                    f"{REQUIREMENTS_SUMMARY_END}"
                ),
            )

            status = requirements_summary_status(workspace)

        self.assertTrue(status["ready"], status["missing"])


if __name__ == "__main__":
    unittest.main()
