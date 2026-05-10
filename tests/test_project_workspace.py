from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from embedded_driver_pipeline.project_workspace import (
    append_chat,
    create_project,
    list_project_files,
    module_documents,
    parsed_artifact_context,
    refresh_project_context,
    save_upload,
    vision_documents,
    write_project_config,
)


class ProjectWorkspaceTest(unittest.TestCase):
    def test_project_files_are_isolated_and_context_is_stable(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, " Demo Board ")

            save_upload(workspace, "board.txt", b"STM32F103 USART1 PA9 PA10")
            (workspace.root / "requirements.md").write_text("blink LED", encoding="utf-8")
            (workspace.output_dir / "build_report.json").write_text("{}", encoding="utf-8")

            files = list_project_files(workspace)
            self.assertEqual([item["path"] for item in files], ["uploads/board.txt"])

            context_before = refresh_project_context(workspace)
            self.assertEqual(context_before["document_index"]["routing"]["text_chunk_count"], 1)
            self.assertEqual(context_before["document_index"]["routing"]["kimi_visual_page_count"], 0)
            append_chat(workspace, "user", "add UART smoke test")
            context_after = refresh_project_context(workspace)
            self.assertEqual(context_before["digest"], context_after["digest"])

    def test_project_config_uses_project_docs_and_output(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, "demo")

            save_upload(workspace, "schematic.png", b"not a real png")
            save_upload(workspace, "module.md", b"# EEPROM\nI2C")
            (workspace.root / "requirements.md").write_text("Generate I2C driver", encoding="utf-8")

            config_path = write_project_config(workspace, Path(tmp) / "stm32_catalog.json")
            text = config_path.read_text(encoding="utf-8")

            self.assertEqual([path.name for path in vision_documents(workspace)], ["schematic.png"])
            self.assertIn("schematic.png", text)
            self.assertIn("requirements.md", text)
            self.assertIn("module_knowledge.md", text)
            self.assertTrue(any(path.name == "module_knowledge.md" for path in module_documents(workspace)))
            self.assertIn(str(workspace.output_dir), text)

    def test_context_includes_kimi_parsed_artifacts(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, "parsed")

            save_upload(workspace, "board.txt", b"STM32F103")
            before = refresh_project_context(workspace)
            self.assertEqual(before["parsed_artifacts"], [])

            (workspace.output_dir / "hardware_knowledge.md").write_text("USART3_TX is PB10\nLED is PB5", encoding="utf-8")
            (workspace.output_dir / "pin_map.json").write_text('{"pins":[{"pin":"PB10","signal":"USART3_TX"}]}', encoding="utf-8")
            after = refresh_project_context(workspace)

            self.assertNotEqual(before["digest"], after["digest"])
            self.assertEqual([item["path"] for item in after["parsed_artifacts"]], ["output/hardware_knowledge.md", "output/pin_map.json"])
            parsed_text = "\n".join(item["text"] for item in parsed_artifact_context(workspace))
            self.assertIn("USART3_TX", parsed_text)


if __name__ == "__main__":
    unittest.main()
