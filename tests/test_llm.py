import os
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from embedded_driver_pipeline.llm import OpenAICompatibleClient, _api_key_from_env, _http_error_message


class FakeStreamResponse:
    def __init__(self, lines: list[str]):
        self.lines = lines

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def __iter__(self):
        return iter(line.encode("utf-8") for line in self.lines)


class LlmTest(unittest.TestCase):
    def test_api_key_from_env_strips_shell_style_quotes(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": '"sk-valid1234"'}, clear=False):
            self.assertEqual(_api_key_from_env("DEEPSEEK_API_KEY"), "sk-valid1234")

    def test_api_key_from_env_rejects_placeholder(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "..."}, clear=False):
            with self.assertRaisesRegex(RuntimeError, "DEEPSEEK_API_KEY"):
                _api_key_from_env("DEEPSEEK_API_KEY")

    def test_auth_error_message_redacts_key(self):
        message = _http_error_message(
            "deepseek-v4-pro",
            "DEEPSEEK_API_KEY",
            401,
            '{"error":{"message":"Authentication Fails, Your api key: sk-secret123456 is invalid"}}',
            "sk-secret123456",
        )
        self.assertIn("API Key 认证失败", message)
        self.assertIn("DEEPSEEK_API_KEY", message)
        self.assertNotIn("sk-secret123456", message)

    def test_stream_without_done_resumes_with_kimi_partial_mode(self):
        first = FakeStreamResponse(
            [
                'data: {"id":"r1","choices":[{"delta":{"content":"{\\"chip\\":\\"STM"},"finish_reason":null}]}\n\n',
            ]
        )
        second = FakeStreamResponse(
            [
                'data: {"id":"r2","choices":[{"delta":{"content":"32\\"}"},"finish_reason":"stop"}]}\n\n',
                "data: [DONE]\n\n",
            ]
        )

        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"MOONSHOT_API_KEY": "sk-valid1234"}, clear=False):
            client = OpenAICompatibleClient(
                base_url="https://api.moonshot.cn/v1",
                api_key_env="MOONSHOT_API_KEY",
                model="kimi-k2.6",
                call_log=Path(tmp) / "calls.jsonl",
                timeout_seconds=30,
            )
            requests: list[dict] = []
            emitted: list[str] = []
            responses = [first, second]

            def fake_urlopen(request, timeout):
                requests.append(json.loads(request.data.decode("utf-8")))
                return responses.pop(0)

            payload = {
                "model": "kimi-k2.6",
                "stream": True,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": "只输出 JSON"}],
            }
            with patch("urllib.request.urlopen", side_effect=fake_urlopen):
                response = client.chat_completions(
                    payload,
                    on_stream_delta=lambda delta: emitted.append(delta.get("content", "")) if delta.get("content") else None,
                )

            self.assertEqual(response.content, '{"chip":"STM32"}')
            self.assertEqual("".join(emitted), '{"chip":"STM32"}')
            self.assertEqual(len(requests), 2)
            self.assertEqual(requests[1]["messages"][-1]["role"], "assistant")
            self.assertTrue(requests[1]["messages"][-1]["partial"])
            self.assertEqual(requests[1]["messages"][-1]["content"], '{"chip":"STM')
            self.assertNotIn("response_format", requests[1])

    def test_stream_length_finish_reason_continues(self):
        first = FakeStreamResponse(
            [
                'data: {"id":"r1","choices":[{"delta":{"content":"half "},"finish_reason":"length"}]}\n\n',
                "data: [DONE]\n\n",
            ]
        )
        second = FakeStreamResponse(
            [
                'data: {"id":"r2","choices":[{"delta":{"content":"done"},"finish_reason":"stop"}]}\n\n',
                "data: [DONE]\n\n",
            ]
        )

        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"MOONSHOT_API_KEY": "sk-valid1234"}, clear=False):
            client = OpenAICompatibleClient(
                base_url="https://api.moonshot.cn/v1",
                api_key_env="MOONSHOT_API_KEY",
                model="kimi-k2.6",
                call_log=Path(tmp) / "calls.jsonl",
                timeout_seconds=30,
            )
            responses = [first, second]

            with patch("urllib.request.urlopen", side_effect=lambda request, timeout: responses.pop(0)):
                response = client.chat_completions(
                    {
                        "model": "kimi-k2.6",
                        "stream": True,
                        "messages": [{"role": "user", "content": "继续"}],
                    }
                )

            self.assertEqual(response.content, "half done")

    def test_stream_length_finish_reason_continues_for_deepseek_with_followup(self):
        first = FakeStreamResponse(
            [
                'data: {"id":"r1","choices":[{"delta":{"content":"```file: Src/main.c\\nint main"},"finish_reason":"length"}]}\n\n',
                "data: [DONE]\n\n",
            ]
        )
        second = FakeStreamResponse(
            [
                'data: {"id":"r2","choices":[{"delta":{"content":"(void) { return 0; }\\n```"},"finish_reason":"stop"}]}\n\n',
                "data: [DONE]\n\n",
            ]
        )
        requests = []

        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"DEEPSEEK_API_KEY": "sk-valid1234"}, clear=False):
            client = OpenAICompatibleClient(
                base_url="https://api.deepseek.com/v1",
                api_key_env="DEEPSEEK_API_KEY",
                model="deepseek-v4-pro",
                call_log=Path(tmp) / "calls.jsonl",
                timeout_seconds=30,
            )
            responses = [first, second]

            def fake_urlopen(request, timeout):
                requests.append(json.loads(request.data.decode("utf-8")))
                return responses.pop(0)

            with patch("urllib.request.urlopen", side_effect=fake_urlopen):
                response = client.chat_completions(
                    {
                        "model": "deepseek-v4-pro",
                        "stream": True,
                        "messages": [{"role": "user", "content": "生成文件"}],
                    }
                )

            self.assertEqual(response.content, "```file: Src/main.c\nint main(void) { return 0; }\n```")
            self.assertEqual(requests[1]["messages"][-2]["role"], "assistant")
            self.assertIn("达到输出长度上限", requests[1]["messages"][-1]["content"])

    def test_stream_collects_tool_calls(self):
        stream = FakeStreamResponse(
            [
                'data: {"id":"r1","choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"manual_search","arguments":"{\\"query\\":\\"ESP"}}]},"finish_reason":null}]}\n\n',
                'data: {"id":"r1","choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"8266\\",\\"limit\\":3}"}}]},"finish_reason":"tool_calls"}]}\n\n',
                "data: [DONE]\n\n",
            ]
        )

        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"DEEPSEEK_API_KEY": "sk-valid1234"}, clear=False):
            client = OpenAICompatibleClient(
                base_url="https://api.deepseek.com",
                api_key_env="DEEPSEEK_API_KEY",
                model="deepseek-v4-pro",
                call_log=Path(tmp) / "calls.jsonl",
                timeout_seconds=30,
            )
            with patch("urllib.request.urlopen", return_value=stream):
                response = client.chat_completions(
                    {
                        "model": "deepseek-v4-pro",
                        "stream": True,
                        "messages": [{"role": "user", "content": "查手册"}],
                    }
                )

            message = response.raw["choices"][0]["message"]
            self.assertEqual(response.raw["choices"][0]["finish_reason"], "tool_calls")
            self.assertEqual(message["tool_calls"][0]["function"]["name"], "manual_search")
            self.assertEqual(message["tool_calls"][0]["function"]["arguments"], '{"query":"ESP8266","limit":3}')

    def test_stream_preserves_provider_reasoning_content(self):
        stream = FakeStreamResponse(
            [
                'data: {"id":"r1","choices":[{"delta":{"reasoning_content":"I need more details on AT+CIPSERVER.\\n需要进一步检索命令格式。\\n<｜｜DSML｜｜tool_calls>"},"finish_reason":null}]}\n\n',
                'data: {"id":"r1","choices":[{"delta":{"reasoning_content":"<｜｜DSML｜｜invoke name=\\"manual_search\\"></｜｜DSML｜｜invoke></｜｜DSML｜｜tool_calls>"},"finish_reason":null}]}\n\n',
                'data: {"id":"r1","choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"manual_search","arguments":"{\\"query\\":\\"AT+CIPSERVER\\",\\"limit\\":5}"}}]},"finish_reason":"tool_calls"}]}\n\n',
                "data: [DONE]\n\n",
            ]
        )

        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"DEEPSEEK_API_KEY": "sk-valid1234"}, clear=False):
            client = OpenAICompatibleClient(
                base_url="https://api.deepseek.com",
                api_key_env="DEEPSEEK_API_KEY",
                model="deepseek-v4-pro",
                call_log=Path(tmp) / "calls.jsonl",
                timeout_seconds=30,
            )
            emitted: list[str] = []
            with patch("urllib.request.urlopen", return_value=stream):
                response = client.chat_completions(
                    {
                        "model": "deepseek-v4-pro",
                        "stream": True,
                        "messages": [{"role": "user", "content": "查手册"}],
                    },
                    on_stream_delta=lambda delta: emitted.append(delta.get("reasoning_content", "")),
                )

            visible_reasoning = "".join(emitted)
            message_reasoning = response.raw["choices"][0]["message"]["reasoning_content"]
            self.assertIn("需要进一步检索命令格式", visible_reasoning)
            self.assertEqual(message_reasoning, visible_reasoning)
            self.assertIn("I need", visible_reasoning)
            self.assertIn("DSML", visible_reasoning)
            self.assertEqual(response.raw["choices"][0]["finish_reason"], "tool_calls")


if __name__ == "__main__":
    unittest.main()
