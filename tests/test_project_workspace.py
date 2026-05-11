from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from embedded_driver_pipeline.project_workspace import (
    append_chat,
    create_project,
    list_project_files,
    module_documents,
    hardware_facts,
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
            self.assertIn('"kimi_image_input_mode": "base64"', text)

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

    def test_hardware_facts_extract_relevant_pin_roles(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "user_file"
            workspace = create_project(root, "facts")
            workspace.output_dir.mkdir(exist_ok=True)
            (workspace.output_dir / "pin_map.json").write_text(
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
            self.assertIn("PA1", facts["pin_roles"])
            self.assertIn("PA2", facts["pin_roles"])
            self.assertIn("PA3", facts["pin_roles"])
            self.assertIn("PB10", facts["pin_roles"])
            self.assertEqual(facts["pin_roles"]["PB10"][0]["signal"], "I2C2_SCL")
            self.assertEqual(facts["led_circuits"][0]["gpio_pin"], "PA1")
            self.assertEqual(facts["led_circuits"][0]["on_level"], "GPIO_LOW")


if __name__ == "__main__":
    unittest.main()
