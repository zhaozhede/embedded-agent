from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from embedded_driver_pipeline.config import ProjectConfig
from embedded_driver_pipeline.agent_overlay import ensure_embedded_agent_make_targets
from embedded_driver_pipeline.pipeline import _runtime_required_events
from embedded_driver_pipeline.project_flow import (
    initialize_project_template,
    parse_project_documents,
    reset_generated_project_to_template,
    restore_project_base,
)
from embedded_driver_pipeline.project_workspace import create_project, read_metadata, save_cubemx_project_upload, save_upload, update_metadata
from embedded_driver_pipeline.output_layout import hardware_knowledge_path, pin_map_path, raw_schematic_pages_path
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

    def test_parse_reuses_existing_schematic_artifacts_when_only_docs_change(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, "reuse_schematic")
            save_upload(workspace, "schematic.png", b"fake image")
            hardware_knowledge_path(workspace.output_dir).parent.mkdir(parents=True, exist_ok=True)
            hardware_knowledge_path(workspace.output_dir).write_text("cached hardware", encoding="utf-8")
            pin_map_path(workspace.output_dir).write_text('{"pins":[]}', encoding="utf-8")
            raw_schematic_pages_path(workspace.output_dir).write_text("[]", encoding="utf-8")

            with patch("embedded_driver_pipeline.project_flow.analyze_schematics") as analyze:
                result = parse_project_documents(workspace, Path(tmp) / "stm32_catalog.json")

            analyze.assert_not_called()
            self.assertEqual(result["hardware_knowledge_path"], str(hardware_knowledge_path(workspace.output_dir)))
            self.assertEqual(Path(result["hardware_knowledge_path"]).read_text(encoding="utf-8"), "cached hardware")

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

    def test_initialize_project_template_prefers_cubemx_project_base(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = create_project(root / "user_file", "cubemx_base")
            update_metadata(
                workspace,
                {
                    "target_vendor": "STMicroelectronics",
                    "target_chip": "STM32F103C8T6",
                    "target_package": "LQFP48",
                },
            )
            files = [
                ("Demo.ioc", b"Mcu.Name=STM32F103C8Tx\nProjectManager.TargetToolchain=Makefile\n"),
                ("Makefile", b"build:\n\t@echo cubemx\n"),
                ("Core/Inc/main.h", b"#pragma once\n"),
                ("Core/Src/main.c", b"int main(void){return 0;}\n"),
                ("Core/Inc/stm32f1xx_hal_conf.h", b"#pragma once\n"),
            ]
            upload = save_cubemx_project_upload(workspace, files)

            result = initialize_project_template(workspace, root / "missing_catalog.json")

            project_dir = workspace.output_dir / "stm32_project"
            self.assertEqual(upload["status"], "ready")
            self.assertEqual(result["status"], "ready")
            self.assertEqual(result["base_type"], "cubemx_project")
            self.assertTrue((project_dir / "Core" / "Src" / "main.c").exists())
            self.assertFalse((project_dir / "Linker" / "memory.ld").exists())
            self.assertEqual(read_metadata(workspace)["template_name"], "CubeMX 工程基座")

    def test_restore_project_base_restores_uploaded_cubemx_without_deleting_requirements(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = create_project(root / "user_file", "cubemx_restore")
            update_metadata(
                workspace,
                {
                    "target_vendor": "STMicroelectronics",
                    "target_chip": "STM32F103C8T6",
                    "target_package": "LQFP48",
                },
            )
            save_cubemx_project_upload(
                workspace,
                [
                    ("Demo.ioc", b"Mcu.Name=STM32F103C8Tx\nProjectManager.TargetToolchain=Makefile\n"),
                    ("Makefile", b"C_SOURCES = Core/Src/main.c\nOBJECTS = $(C_SOURCES:.c=.o)\nbuild:\n\t@echo cubemx\n"),
                    ("Core/Inc/main.h", b"#pragma once\n"),
                    (
                        "Core/Src/main.c",
                        b'/* USER CODE BEGIN Includes */\n/* USER CODE END Includes */\nint main(void){\n/* USER CODE BEGIN 2 */\n/* USER CODE END 2 */\nwhile (1) {\n/* USER CODE BEGIN 3 */\n/* USER CODE END 3 */\n}\n}\n',
                    ),
                    ("Core/Inc/stm32f1xx_hal_conf.h", b"#pragma once\n"),
                ],
            )
            initialize_project_template(workspace, root / "missing_catalog.json")
            project_dir = workspace.output_dir / "stm32_project"
            (project_dir / "Core" / "Src" / "model_added.c").write_text("generated\n", encoding="utf-8")
            (project_dir / "Core" / "Src" / "ea_modules").mkdir(parents=True, exist_ok=True)
            (project_dir / "Core" / "Src" / "ea_modules" / "app_module.c").write_text("void app_module_tick(void){}\n", encoding="utf-8")
            (project_dir / "Core" / "Inc" / "ea_modules").mkdir(parents=True, exist_ok=True)
            (project_dir / "Core" / "Inc" / "ea_modules" / "app_module.h").write_text("#pragma once\n", encoding="utf-8")
            (project_dir / "Core" / "Inc" / "driver_api.h").write_text("#pragma once\nvoid Driver_Init(void);\nvoid Driver_Tick(void);\n", encoding="utf-8")
            (project_dir / "Core" / "Src" / "driver_api.c").write_text('#include "driver_api.h"\nvoid Driver_Init(void){}\nvoid Driver_Tick(void){}\n', encoding="utf-8")
            workspace.chat_path.write_text("chat\n", encoding="utf-8")
            (workspace.root / "requirements.md").write_text("requirements\n", encoding="utf-8")

            result = restore_project_base(workspace, root / "missing_catalog.json")

            self.assertEqual(result["status"], "ready")
            self.assertEqual(result["template"]["base_type"], "cubemx_project")
            self.assertTrue((project_dir / "Core" / "Src" / "main.c").exists())
            self.assertFalse((project_dir / "Core" / "Src" / "model_added.c").exists())
            self.assertTrue((project_dir / "Core" / "Src" / "ea_modules" / "app_module.c").exists())
            self.assertTrue((project_dir / "Core" / "Inc" / "driver_api.h").exists())
            self.assertTrue((project_dir / "embedded_agent.mk").exists())
            overlay_make = (project_dir / "embedded_agent.mk").read_text(encoding="utf-8")
            self.assertIn("make all      编译 CubeMX 工程", overlay_make)
            self.assertIn("make reset    使用 OpenOCD 复位目标板", overlay_make)
            self.assertIn(".DEFAULT_GOAL := all", overlay_make)
            self.assertNotIn("build: all", overlay_make)
            self.assertIn("EMBEDDED_AGENT_FLASH_CMD", overlay_make)
            self.assertIn("EMBEDDED_AGENT_OPENOCD_TARGET ?= target/stm32f1x.cfg", overlay_make)
            makefile_text = (project_dir / "Makefile").read_text(encoding="utf-8")
            self.assertIn("-include embedded_agent.mk", makefile_text)
            self.assertLess(makefile_text.index("-include embedded_agent.mk"), makefile_text.index("OBJECTS"))
            main_text = (project_dir / "Core" / "Src" / "main.c").read_text(encoding="utf-8")
            self.assertIn('#include "driver_api.h"', main_text)
            self.assertIn("Driver_Init();", main_text)
            self.assertIn("Driver_Tick();", main_text)
            self.assertTrue((workspace.root / "requirements.md").exists())
            self.assertTrue(workspace.chat_path.exists())
            self.assertTrue((workspace.output_dir / "base_project" / "cubemx" / "Makefile").exists())
            self.assertTrue((workspace.output_dir / "agent_overlay" / "Core" / "Src" / "ea_modules" / "app_module.c").exists())

    def test_embedded_agent_make_targets_are_restored_after_model_rewrite(self):
        with TemporaryDirectory() as tmp:
            project_dir = Path(tmp) / "stm32_project"
            project_dir.mkdir()
            makefile = project_dir / "embedded_agent.mk"
            makefile.write_text(
                "# model generated overlay\n"
                "EA_C_SOURCES += \\\n"
                "Core/Src/ea_modules/app.c\n"
                "C_SOURCES += $(EA_C_SOURCES)\n",
                encoding="utf-8",
            )

            written = ensure_embedded_agent_make_targets(project_dir)

            self.assertEqual(written, [makefile])
            text = makefile.read_text(encoding="utf-8")
            self.assertIn("Core/Src/ea_modules/app.c", text)
            self.assertIn("embedded-agent managed commands begin", text)
            self.assertIn("make flash    先编译，再自动使用 OpenOCD 或 st-flash 烧录", text)
            self.assertIn("make reset    使用 OpenOCD 复位目标板", text)
            self.assertIn(".DEFAULT_GOAL := all", text)
            self.assertNotIn("build: all", text)

    def test_reupload_cubemx_project_replaces_base_and_resets_current_project(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = create_project(root / "user_file", "cubemx_reupload")
            update_metadata(
                workspace,
                {
                    "target_vendor": "STMicroelectronics",
                    "target_chip": "STM32F103C8T6",
                    "target_package": "LQFP48",
                },
            )
            save_cubemx_project_upload(
                workspace,
                [
                    ("Old.ioc", b"Mcu.Name=STM32F103C8Tx\nProjectManager.TargetToolchain=Makefile\n"),
                    ("Makefile", b"build:\n\t@echo old\n"),
                    ("Core/Inc/main.h", b"#pragma once\n"),
                    ("Core/Src/main.c", b"int old_main(void){return 0;}\n"),
                    ("Core/Inc/stm32f1xx_hal_conf.h", b"#pragma once\n"),
                ],
            )
            initialize_project_template(workspace, root / "missing_catalog.json")
            self.assertTrue((workspace.output_dir / "stm32_project").exists())
            project_dir = workspace.output_dir / "stm32_project"
            (project_dir / "Core" / "Src" / "ea_modules").mkdir(parents=True, exist_ok=True)
            (project_dir / "Core" / "Src" / "ea_modules" / "kept.c").write_text("void kept(void){}\n", encoding="utf-8")

            result = save_cubemx_project_upload(
                workspace,
                [
                    ("New.ioc", b"Mcu.Name=STM32F103C8Tx\nProjectManager.TargetToolchain=Makefile\n"),
                    ("Makefile", b"build:\n\t@echo new\n"),
                    ("Core/Inc/main.h", b"#pragma once\n"),
                    ("Core/Src/main.c", b"int new_main(void){return 0;}\n"),
                    ("Core/Inc/stm32f1xx_hal_conf.h", b"#pragma once\n"),
                ],
            )

            self.assertEqual(result["status"], "ready")
            self.assertFalse((workspace.output_dir / "stm32_project").exists())
            self.assertIn("new", (workspace.output_dir / "base_project" / "cubemx" / "Makefile").read_text(encoding="utf-8"))
            self.assertFalse((workspace.output_dir / "base_project" / "cubemx" / "Old.ioc").exists())
            self.assertTrue((workspace.output_dir / "agent_overlay" / "Core" / "Src" / "ea_modules" / "kept.c").exists())

            initialize_project_template(workspace, root / "missing_catalog.json")
            self.assertTrue((workspace.output_dir / "stm32_project" / "Core" / "Src" / "ea_modules" / "kept.c").exists())
            self.assertIn("new", (workspace.output_dir / "stm32_project" / "Makefile").read_text(encoding="utf-8"))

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

    def test_reset_generated_project_keeps_uploaded_cubemx_base(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = create_project(root / "user_file", "reset_cubemx")
            update_metadata(
                workspace,
                {
                    "target_vendor": "STMicroelectronics",
                    "target_chip": "STM32F103C8T6",
                    "target_package": "LQFP48",
                },
            )
            save_cubemx_project_upload(
                workspace,
                [
                    ("Demo.ioc", b"Mcu.Name=STM32F103C8Tx\nProjectManager.TargetToolchain=Makefile\n"),
                    ("Makefile", b"build:\n\t@echo cubemx\n"),
                    ("Core/Inc/main.h", b"#pragma once\n"),
                    ("Core/Src/main.c", b"int main(void){return 0;}\n"),
                    ("Core/Inc/stm32f1xx_hal_conf.h", b"#pragma once\n"),
                ],
            )
            project_dir = workspace.output_dir / "stm32_project"
            initialize_project_template(workspace, root / "missing_catalog.json")
            (project_dir / "Core" / "Src" / "generated.c").write_text("generated\n", encoding="utf-8")

            result = reset_generated_project_to_template(workspace, root / "missing_catalog.json")

            self.assertEqual(result["status"], "ready")
            self.assertEqual(result["template"]["base_type"], "cubemx_project")
            self.assertTrue((workspace.output_dir / "base_project" / "cubemx" / "Makefile").exists())
            self.assertTrue((project_dir / "Core" / "Src" / "main.c").exists())
            self.assertFalse((project_dir / "Core" / "Src" / "generated.c").exists())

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
