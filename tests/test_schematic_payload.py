import tempfile
import unittest
from pathlib import Path

from embedded_driver_pipeline.config import ProjectConfig
from embedded_driver_pipeline.schematic import _kimi_payload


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


if __name__ == "__main__":
    unittest.main()
