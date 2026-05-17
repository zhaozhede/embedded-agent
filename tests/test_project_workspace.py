import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from embedded_driver_pipeline.project_workspace import (
    append_chat,
    append_repair_chat,
    confirm_hardware_verification,
    create_project,
    delete_generated_project_outputs,
    generated_stm32_cleanup_status,
    hardware_verification_status,
    list_project_files,
    module_documents,
    hardware_facts,
    parsed_artifact_context,
    read_metadata,
    read_repair_chat,
    refresh_project_context,
    rollback_generated_stm32_project,
    save_upload,
    vision_documents,
    write_project_config,
)
from embedded_driver_pipeline.output_layout import (
    board_preflight_report_path,
    hardware_knowledge_path,
    model_output_path,
    pin_map_path,
    raw_schematic_pages_path,
    schematic_pages_dir,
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

            append_repair_chat(workspace, "user", "串口没有 [STATE]")
            self.assertEqual(read_repair_chat(workspace)[-1]["content"], "串口没有 [STATE]")
            self.assertNotIn("repair_chat.jsonl", [item["path"] for item in list_project_files(workspace)])

    def test_create_project_rejects_existing_non_empty_directory(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            create_project(root, "demo")

            with self.assertRaises(FileExistsError):
                create_project(root, "demo")

    def test_project_config_uses_project_docs_and_output(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, "demo")

            save_upload(workspace, "schematic.png", b"not a real png")
            save_upload(workspace, "module.md", b"# EEPROM\nI2C")
            (workspace.root / "requirements.md").write_text("Generate I2C driver", encoding="utf-8")
            (workspace.root / "derived").mkdir(exist_ok=True)
            (workspace.root / "derived" / "selected_manuals.md").write_text("## 已选手册\n默认波特率是9600", encoding="utf-8")

            with patch.dict(os.environ, {}, clear=True):
                config_path = write_project_config(workspace, Path(tmp) / "stm32_catalog.json")
            text = config_path.read_text(encoding="utf-8")
            config = json.loads(text)

            self.assertEqual([path.name for path in vision_documents(workspace)], ["schematic.png"])
            self.assertIn("schematic.png", text)
            self.assertIn("requirements.md", text)
            self.assertIn("selected_manuals.md", text)
            self.assertIn("module_knowledge.md", text)
            self.assertTrue(any(path.name == "selected_manuals.md" for path in module_documents(workspace)))
            self.assertTrue(any(path.name == "module_knowledge.md" for path in module_documents(workspace)))
            module_knowledge = workspace.root / "derived" / "module_knowledge.md"
            module_knowledge_text = module_knowledge.read_text(encoding="utf-8")
            self.assertIn("I2C", module_knowledge_text)
            self.assertNotIn("默认波特率是9600", module_knowledge_text)
            self.assertIn(str(workspace.output_dir), text)
            self.assertIn('"kimi_image_input_mode": "base64"', text)
            self.assertFalse(config["models"]["kimi_thinking_enabled"])
            self.assertEqual(config["models"]["kimi_max_completion_tokens"], 4096)
            self.assertEqual(config["models"]["deepseek_max_tokens"], 32000)
            self.assertEqual(config["serial_debug"]["port"], "auto")
            self.assertEqual(config["serial_debug"]["baud"], 115200)
            self.assertFalse(config["module_milestone_debug"])
            self.assertEqual(config["code_agent"]["backend"], "opencode")
            self.assertIn("run_opencode_source_bridge.sh", config["code_agent"]["command"])
            self.assertEqual(config["code_agent"]["model"], "deepseek/deepseek-v4-pro")
            self.assertEqual(config["code_agent"]["agent"], "embedded-stm32")
            self.assertEqual(config["code_agent"]["variant"], "runtime-repair")
            self.assertEqual(config["code_agent"]["idle_timeout_seconds"], 180)

    def test_context_includes_kimi_parsed_artifacts(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, "parsed")

            save_upload(workspace, "board.txt", b"STM32F103")
            before = refresh_project_context(workspace)
            self.assertEqual(before["parsed_artifacts"], [])

            hardware_knowledge_path(workspace.output_dir).parent.mkdir(parents=True, exist_ok=True)
            hardware_knowledge_path(workspace.output_dir).write_text("USART3_TX is PB10\nLED is PB5", encoding="utf-8")
            pin_map_path(workspace.output_dir).write_text('{"pins":[{"pin":"PB10","signal":"USART3_TX"}]}', encoding="utf-8")
            after = refresh_project_context(workspace)

            self.assertNotEqual(before["digest"], after["digest"])
            self.assertEqual([item["path"] for item in after["parsed_artifacts"]], ["output/analysis/hardware_knowledge.md", "output/analysis/pin_map.json"])
            parsed_text = "\n".join(item["text"] for item in parsed_artifact_context(workspace))
            self.assertIn("USART3_TX", parsed_text)

    def test_hardware_verification_requires_human_confirmation_and_invalidates_on_upload_change(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, "verify_hw")
            save_upload(workspace, "schematic.txt", b"USART2 PA2 PA3")
            hardware_knowledge_path(workspace.output_dir).parent.mkdir(parents=True, exist_ok=True)
            hardware_knowledge_path(workspace.output_dir).write_text("USART2 PA2 PA3", encoding="utf-8")
            pin_map_path(workspace.output_dir).write_text('{"pins":[{"pin":"PA2"}]}', encoding="utf-8")

            before = hardware_verification_status(workspace)
            self.assertTrue(before["ready"])
            self.assertFalse(before["verified"])

            confirmed = confirm_hardware_verification(workspace, "yes")
            self.assertTrue(confirmed["verified"])

            save_upload(workspace, "extra_note.txt", b"new board evidence")
            after = hardware_verification_status(workspace)
            self.assertTrue(after["ready"])
            self.assertFalse(after["verified"])

    def test_delete_generated_outputs_keeps_uploads_and_kimi_artifacts(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, "generated")
            save_upload(workspace, "schematic.png", b"png")
            append_chat(workspace, "user", "blink led")
            append_repair_chat(workspace, "user", "build failed")
            (workspace.root / "requirements.md").write_text("blink led", encoding="utf-8")
            (workspace.root / "project_config.json").write_text("{}", encoding="utf-8")
            (workspace.root / "logs").mkdir()
            (workspace.root / "logs" / "model_calls.jsonl").write_text("{}", encoding="utf-8")
            hardware_knowledge_path(workspace.output_dir).parent.mkdir(parents=True, exist_ok=True)
            hardware_knowledge_path(workspace.output_dir).write_text("hardware", encoding="utf-8")
            pin_map_path(workspace.output_dir).write_text('{"pins":[]}', encoding="utf-8")
            raw_schematic_pages_path(workspace.output_dir).write_text("[]", encoding="utf-8")
            schematic_pages_dir(workspace.output_dir).mkdir(parents=True)
            (schematic_pages_dir(workspace.output_dir) / "p1.png").write_bytes(b"png")
            (workspace.output_dir / "stm32_project").mkdir()
            (workspace.output_dir / "stm32_project" / "Makefile").write_text("all:", encoding="utf-8")
            model_output_path(workspace.output_dir, "deepseek_response_round_0.md").parent.mkdir(parents=True, exist_ok=True)
            model_output_path(workspace.output_dir, "deepseek_response_round_0.md").write_text("code", encoding="utf-8")
            (workspace.output_dir / "repair_context_round_0.json").write_text("{}", encoding="utf-8")
            (workspace.output_dir / "reports").mkdir(exist_ok=True)
            (workspace.output_dir / "reports" / "build_report_round_0.json").write_text("{}", encoding="utf-8")

            result = delete_generated_project_outputs(workspace)

            self.assertIn("output/stm32_project/", result["removed"])
            self.assertFalse(workspace.chat_path.exists())
            self.assertFalse(workspace.repair_chat_path.exists())
            self.assertFalse((workspace.root / "requirements.md").exists())
            self.assertFalse(model_output_path(workspace.output_dir, "deepseek_response_round_0.md").exists())
            self.assertTrue((workspace.root / "uploads" / "schematic.png").exists())
            self.assertTrue(hardware_knowledge_path(workspace.output_dir).exists())
            self.assertTrue(pin_map_path(workspace.output_dir).exists())
            self.assertTrue(raw_schematic_pages_path(workspace.output_dir).exists())
            self.assertTrue((schematic_pages_dir(workspace.output_dir) / "p1.png").exists())

    def test_rollback_generated_stm32_project_keeps_requirements_and_chat(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, "rollback")
            append_chat(workspace, "user", "blink led")
            append_repair_chat(workspace, "user", "serial log missing")
            (workspace.root / "requirements.md").write_text("blink led", encoding="utf-8")
            (workspace.root / "project_config.json").write_text("{}", encoding="utf-8")
            hardware_knowledge_path(workspace.output_dir).parent.mkdir(parents=True, exist_ok=True)
            hardware_knowledge_path(workspace.output_dir).write_text("hardware", encoding="utf-8")
            pin_map_path(workspace.output_dir).write_text('{"pins":[]}', encoding="utf-8")
            board_preflight_report_path(workspace.output_dir).parent.mkdir(parents=True, exist_ok=True)
            board_preflight_report_path(workspace.output_dir).write_text("{}", encoding="utf-8")
            project_dir = workspace.output_dir / "stm32_project"
            project_dir.mkdir()
            (project_dir / "Makefile").write_text("all:", encoding="utf-8")
            model_output_path(workspace.output_dir, "deepseek_plan_round_0.md").parent.mkdir(parents=True, exist_ok=True)
            model_output_path(workspace.output_dir, "deepseek_plan_round_0.md").write_text("plan", encoding="utf-8")
            model_output_path(workspace.output_dir, "deepseek_response_round_0.md").write_text("code", encoding="utf-8")
            (workspace.output_dir / "sdk").mkdir(exist_ok=True)
            (workspace.output_dir / "sdk" / "sdk_api_index.json").write_text("{}", encoding="utf-8")
            (workspace.output_dir / "repair_context_round_0.json").write_text("{}", encoding="utf-8")
            (workspace.output_dir / "pipeline_summary.json").write_text("{}", encoding="utf-8")
            (workspace.output_dir / "build_report.json").write_text("{}", encoding="utf-8")
            (workspace.output_dir / "reports").mkdir(exist_ok=True)
            (workspace.output_dir / "reports" / "build_report_round_0.json").write_text("{}", encoding="utf-8")
            metadata = read_metadata(workspace)
            metadata["generated_project_dir"] = str(project_dir)
            metadata["template_status"] = "ready"
            workspace.metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

            result = rollback_generated_stm32_project(workspace)

            self.assertIn("output/stm32_project/", result["removed"])
            self.assertIn("output/model_outputs/", result["removed"])
            self.assertIn("output/sdk/", result["removed"])
            self.assertFalse(project_dir.exists())
            self.assertFalse((workspace.output_dir / "sdk").exists())
            self.assertFalse((workspace.output_dir / "pipeline_summary.json").exists())
            self.assertTrue(workspace.chat_path.exists())
            self.assertFalse(workspace.repair_chat_path.exists())
            self.assertTrue((workspace.root / "requirements.md").exists())
            self.assertTrue((workspace.root / "project_config.json").exists())
            self.assertTrue(hardware_knowledge_path(workspace.output_dir).exists())
            self.assertTrue(pin_map_path(workspace.output_dir).exists())
            self.assertTrue(board_preflight_report_path(workspace.output_dir).exists())
            self.assertNotIn("generated_project_dir", read_metadata(workspace))
            self.assertEqual(read_metadata(workspace)["status"], "stm32_project_removed")

    def test_generated_cleanup_available_without_stm32_project_dir(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, "partial-generation")
            board_preflight_report_path(workspace.output_dir).parent.mkdir(parents=True, exist_ok=True)
            board_preflight_report_path(workspace.output_dir).write_text("{}", encoding="utf-8")
            (workspace.output_dir / "sdk").mkdir(exist_ok=True)
            (workspace.output_dir / "sdk" / "sdk_manifest.json").write_text("{}", encoding="utf-8")
            (workspace.output_dir / "reports" / "validation_report.json").write_text("{}", encoding="utf-8")
            (workspace.output_dir / "repair").mkdir(exist_ok=True)

            status = generated_stm32_cleanup_status(workspace)

            self.assertTrue(status["available"])
            self.assertIn("output/sdk/", status["paths"])
            self.assertIn("output/reports/validation_report.json", status["paths"])
            self.assertNotIn("output/reports/board_preflight_report.json", status["paths"])

            result = rollback_generated_stm32_project(workspace)

            self.assertIn("output/sdk/", result["removed"])
            self.assertIn("output/reports/validation_report.json", result["removed"])
            self.assertTrue(board_preflight_report_path(workspace.output_dir).exists())
            self.assertFalse(generated_stm32_cleanup_status(workspace)["available"])

    def test_hardware_facts_extract_relevant_pin_roles(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, "facts")
            workspace.output_dir.mkdir(exist_ok=True)
            pin_map_path(workspace.output_dir).parent.mkdir(parents=True, exist_ok=True)
            pin_map_path(workspace.output_dir).write_text(
                """
{
  "modules": [
    {"name": "用户LED", "interface": "GPIO", "evidence": "D2 blue User LED driven by PA1"},
    {"name": "P5_ESP8266_WIFI", "interface": "UART/GPIO", "evidence": "ESP8266 connected to USART2_TX/RX"}
  ],
  "led_circuits": [
    {
      "name": "用户LED",
      "refdes": "D2",
      "gpio_pin": "PA1",
      "series_resistor": "R5",
      "anode_net": "3V3",
      "cathode_net": "PA1",
      "drive_polarity": "active_low",
      "on_level": "GPIO_LOW",
      "evidence": "D2 anode to 3V3 via R5, cathode to PA1"
    }
  ],
  "peripherals": [
    {"name": "USART2", "type": "UART", "pins": ["PA2", "PA3"], "evidence": "P5 ESP8266 module uses USART2_TX/RX"}
  ],
  "pins": [
    {"pin": "PA1", "signal": "PA1", "net": "LED", "evidence": "D2 blue User LED"},
    {"pin": "PA2", "signal": "USART2_TX", "net": "USART2_TX", "evidence": "ESP8266 RXD"},
    {"pin": "PA3", "signal": "USART2_RX", "net": "USART2_RX", "evidence": "ESP8266 TXD"},
    {"pin": "PB10", "signal": "I2C2_SCL", "net": "I2C2_SCL", "evidence": "not UART"}
  ]
}
""",
                encoding="utf-8",
            )

            facts = hardware_facts(workspace)

            self.assertTrue(facts["authoritative"])
            self.assertEqual(facts["modules"][0]["name"], "用户LED")
            self.assertEqual(facts["peripherals"][0]["name"], "USART2")
            self.assertIn("PA1", facts["pin_roles"])
            self.assertIn("PA2", facts["pin_roles"])
            self.assertIn("PA3", facts["pin_roles"])
            self.assertIn("PB10", facts["pin_roles"])
            self.assertEqual(facts["pin_roles"]["PB10"][0]["signal"], "I2C2_SCL")
            self.assertEqual(facts["led_circuits"][0]["gpio_pin"], "PA1")
            self.assertEqual(facts["led_circuits"][0]["on_level"], "GPIO_LOW")
            self.assertNotIn("esp8266_modules", facts)


if __name__ == "__main__":
    unittest.main()
