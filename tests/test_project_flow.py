from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from embedded_driver_pipeline.project_flow import parse_project_documents
from embedded_driver_pipeline.project_workspace import create_project, save_upload


class ProjectFlowTest(unittest.TestCase):
    def test_text_only_parse_does_not_require_kimi_visual_pages(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, "text_only")
            save_upload(workspace, "module_manual.md", b"# Sensor\nUses I2C address 0x50.")

            result = parse_project_documents(workspace, Path(tmp) / "stm32_catalog.json")

            self.assertEqual(result["kimi_visual_pages"], 0)
            self.assertTrue(Path(result["hardware_knowledge_path"]).exists())
            self.assertTrue(Path(result["pin_map_path"]).exists())
            self.assertIn("module_manual.md", Path(result["hardware_knowledge_path"]).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
