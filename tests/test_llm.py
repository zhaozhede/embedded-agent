import os
import unittest
from unittest.mock import patch

from embedded_driver_pipeline.llm import _api_key_from_env, _http_error_message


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


if __name__ == "__main__":
    unittest.main()
