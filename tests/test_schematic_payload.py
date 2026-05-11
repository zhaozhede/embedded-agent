import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from embedded_driver_pipeline.config import ModelConfig, ProjectConfig
from embedded_driver_pipeline.schematic import _kimi_payload, analyze_schematics


class SchematicPayloadTest(unittest.TestCase):
    def test_kimi_payload_uses_documented_parameters(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            image = root / "page.png"
            image.write_bytes(b"png bytes")
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(image,),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=root,
                output_dir=root / "out",
            )

            payload = _kimi_payload(config, image, 1, image_ref="ms://file-123")

            self.assertEqual(payload["model"], "kimi-k2.6")
            self.assertEqual(payload["thinking"], {"type": "disabled"})
            self.assertEqual(payload["max_completion_tokens"], 4096)
            self.assertEqual(payload["response_format"], {"type": "json_object"})
            self.assertNotIn("temperature", payload)
            self.assertNotIn("top_p", payload)
            self.assertIsInstance(payload["messages"][1]["content"], list)
            self.assertEqual(payload["messages"][1]["content"][0]["image_url"]["url"], "ms://file-123")

    def test_kimi_payload_uses_base64_without_uploaded_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            image = root / "page.png"
            image.write_bytes(b"png bytes")
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(image,),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=root,
                output_dir=root / "out",
            )

            payload = _kimi_payload(config, image, 1)

            image_url = payload["messages"][1]["content"][0]["image_url"]["url"]
            self.assertTrue(image_url.startswith("data:image/png;base64,"))

    def test_analyze_schematics_falls_back_to_base64_when_file_upload_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            image = root / "page.png"
            image.write_bytes(b"png bytes")
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(image,),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=root,
                output_dir=root / "out",
                models=ModelConfig(kimi_image_input_mode="file"),
            )

            with patch("embedded_driver_pipeline.schematic.OpenAICompatibleClient") as client_cls:
                client = client_cls.return_value
                client.upload_file.side_effect = RuntimeError("ssl eof")
                client.chat_completions.return_value.content = '{"chip":"STM32F103C8T6","pins":[]}'

                analyze_schematics(config, root / "out")

                client.upload_file.assert_called_once()
                payload = client.chat_completions.call_args.args[0]
                image_url = payload["messages"][1]["content"][0]["image_url"]["url"]
                self.assertTrue(image_url.startswith("data:image/png;base64,"))


if __name__ == "__main__":
    unittest.main()
