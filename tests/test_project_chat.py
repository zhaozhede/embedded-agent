import unittest

from embedded_driver_pipeline.project_chat import _messages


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


if __name__ == "__main__":
    unittest.main()
