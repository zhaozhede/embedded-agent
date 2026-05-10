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
            [],
            "前三个问题从原理图查询",
        )
        joined = "\n".join(message["content"] for message in messages)
        self.assertIn("Kimi 已解析的原理图硬件证据", joined)
        self.assertIn("USART3_TX", joined)


if __name__ == "__main__":
    unittest.main()
