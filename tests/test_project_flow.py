from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from embedded_driver_pipeline.config import ProjectConfig
from embedded_driver_pipeline.pipeline import _runtime_required_events
from embedded_driver_pipeline.project_flow import initialize_project_template, parse_project_documents, reset_generated_project_to_template
from embedded_driver_pipeline.project_workspace import create_project, read_metadata, save_upload, update_metadata
from embedded_driver_pipeline.output_layout import hardware_knowledge_path, pin_map_path
from tests.test_generator import _fake_f103_sdk_and_catalog


class ProjectFlowTest(unittest.TestCase):
    def test_runtime_required_events_always_include_state(self):
        with TemporaryDirectory() as tmp:
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=Path(tmp) / "sdk",
                output_dir=Path(tmp) / "out",
            )

            self.assertEqual(_runtime_required_events(config), ("[BOOT]", "[INIT]", "[STATE]"))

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

    def test_initialize_project_template_copies_base_project_on_chip_selection(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _sdk, catalog_path = _fake_f103_sdk_and_catalog(root)
            workspace = create_project(root / "user_file", "template_on_create")
            update_metadata(
                workspace,
                {
                    "target_vendor": "STMicroelectronics",
                    "target_chip": "STM32F103C8T6",
                    "target_package": "LQFP48",
                },
            )

            result = initialize_project_template(workspace, catalog_path)

            project_dir = workspace.output_dir / "stm32_project"
            self.assertEqual(result["status"], "ready")
            self.assertTrue((project_dir / "Makefile").exists())
            self.assertTrue((project_dir / "Linker" / "memory.ld").exists())
            self.assertTrue((project_dir / ".embedded_template.json").exists())
            self.assertEqual(read_metadata(workspace)["template_status"], "ready")
            self.assertEqual(read_metadata(workspace)["generated_project_dir"], str(project_dir))

    def test_reset_generated_project_replaces_with_standard_template(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _sdk, catalog_path = _fake_f103_sdk_and_catalog(root)
            workspace = create_project(root / "user_file", "reset_to_template")
            update_metadata(
                workspace,
                {
                    "target_vendor": "STMicroelectronics",
                    "target_chip": "STM32F103C8T6",
                    "target_package": "LQFP48",
                },
            )
            project_dir = workspace.output_dir / "stm32_project"
            project_dir.mkdir(parents=True)
            (project_dir / "Makefile").write_text("old generated project\n", encoding="utf-8")
            (project_dir / "Src").mkdir()
            (project_dir / "Src" / "old_model_file.c").write_text("old\n", encoding="utf-8")
            (workspace.root / "chat_history.jsonl").write_text("old chat\n", encoding="utf-8")
            hardware_knowledge_path(workspace.output_dir).parent.mkdir(parents=True, exist_ok=True)
            hardware_knowledge_path(workspace.output_dir).write_text("hardware", encoding="utf-8")
            pin_map_path(workspace.output_dir).write_text("{}", encoding="utf-8")

            result = reset_generated_project_to_template(workspace, catalog_path)

            self.assertEqual(result["status"], "ready")
            self.assertIn("output/stm32_project/", result["cleared"]["removed"])
            self.assertEqual(result["template"]["status"], "ready")
            self.assertTrue((project_dir / "Makefile").exists())
            self.assertTrue((project_dir / "Linker" / "memory.ld").exists())
            self.assertTrue((project_dir / ".embedded_template.json").exists())
            self.assertFalse((project_dir / "Src" / "old_model_file.c").exists())
            self.assertFalse(workspace.chat_path.exists())
            self.assertTrue(hardware_knowledge_path(workspace.output_dir).exists())
            self.assertTrue(pin_map_path(workspace.output_dir).exists())
            self.assertEqual(read_metadata(workspace)["template_status"], "ready")
            self.assertEqual(read_metadata(workspace)["generated_project_dir"], str(project_dir))

    def test_reset_generated_project_reports_template_failure(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = create_project(root / "user_file", "reset_without_chip")
            project_dir = workspace.output_dir / "stm32_project"
            project_dir.mkdir(parents=True)
            (project_dir / "Makefile").write_text("old generated project\n", encoding="utf-8")

            result = reset_generated_project_to_template(workspace, root / "missing_catalog.json")

            self.assertEqual(result["status"], "template_not_ready")
            self.assertIn("output/stm32_project/", result["cleared"]["removed"])
            self.assertEqual(result["template"]["status"], "skipped")
            self.assertEqual(result["template"]["reason"], "未设置目标芯片")
            self.assertFalse(project_dir.exists())


if __name__ == "__main__":
    unittest.main()
