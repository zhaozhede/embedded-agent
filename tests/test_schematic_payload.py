import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from embedded_driver_pipeline.config import ModelConfig, ProjectConfig
from embedded_driver_pipeline.schematic import _kimi_payload, analyze_schematics, build_pin_map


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
            prompt_text = payload["messages"][1]["content"][1]["text"]
            system_text = payload["messages"][0]["content"]
            self.assertIn("led_circuits", prompt_text)
            self.assertIn("drive_polarity", prompt_text)
            self.assertIn("anode", prompt_text)
            self.assertIn("cathode", prompt_text)
            self.assertIn("series_resistor", prompt_text)
            self.assertIn("MCU GPIO", prompt_text)
            self.assertNotIn("PA1", prompt_text)
            self.assertIn("active_low", system_text)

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

    def test_pin_map_preserves_led_circuit_details(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=root,
                output_dir=root / "out",
            )

            pin_map = build_pin_map(
                config,
                [
                    {
                        "pins": [{"pin": "PA1", "signal": "GPIO_Output", "net": "LED_PA1"}],
                        "led_circuits": [
                            {
                                "name": "USER_LED",
                                "refdes": "D2",
                                "gpio_pin": "PA1",
                                "series_resistor": "R5",
                                "drive_polarity": "active_low",
                                "on_level": "GPIO_LOW",
                                "evidence": "D2 anode to 3V3 via R5, cathode to PA1",
                            }
                        ],
                    }
                ],
            )

            self.assertEqual(pin_map["led_circuits"][0]["gpio_pin"], "PA1")
            self.assertEqual(pin_map["led_circuits"][0]["drive_polarity"], "active_low")

    def test_pin_map_infers_active_low_led_from_supply_to_gpio_topology(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=root,
                output_dir=root / "out",
            )

            pin_map = build_pin_map(
                config,
                [
                    {
                        "pins": [
                            {
                                "pin": "PA1",
                                "signal": "User LED",
                                "net": "LED",
                                "circuit_role": "LED",
                                "active_level": "unknown",
                            }
                        ],
                        "led_circuits": [
                            {
                                "name": "User LED",
                                "refdes": "D2",
                                "gpio_pin": "PA1",
                                "gpio_net": "LED",
                                "anode_net": "3V3",
                                "cathode_net": "LED",
                                "series_resistor": "R22",
                                "resistor_value": "10K",
                                "drive_polarity": "unknown",
                                "on_level": "unknown",
                                "evidence": "D2 一端接 3V3，经 R22 接 LED 网络至 PA1",
                            }
                        ],
                    }
                ],
            )

            led = pin_map["led_circuits"][0]
            self.assertEqual(led["drive_polarity"], "active_low")
            self.assertEqual(led["on_level"], "GPIO_LOW")
            self.assertEqual(led["topology_rule"]["rule"], "led_supply_to_gpio_sink")
            self.assertEqual(pin_map["pins"][0]["active_level"], "low")

    def test_pin_map_infers_active_high_led_from_gpio_to_ground_topology(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=root,
                output_dir=root / "out",
            )

            pin_map = build_pin_map(
                config,
                [
                    {
                        "pins": [
                            {
                                "pin": "PB5",
                                "signal": "LED_RUN",
                                "net": "LED_RUN",
                                "circuit_role": "LED",
                                "active_level": "unknown",
                            }
                        ],
                        "led_circuits": [
                            {
                                "name": "RUN_LED",
                                "refdes": "D3",
                                "gpio_pin": "PB5",
                                "gpio_net": "LED_RUN",
                                "anode_net": "LED_RUN",
                                "cathode_net": "GND",
                                "series_resistor": "R9",
                                "drive_polarity": "unknown",
                                "on_level": "unknown",
                            }
                        ],
                    }
                ],
            )

            led = pin_map["led_circuits"][0]
            self.assertEqual(led["drive_polarity"], "active_high")
            self.assertEqual(led["on_level"], "GPIO_HIGH")
            self.assertEqual(led["topology_rule"]["rule"], "led_gpio_source_to_ground")
            self.assertEqual(pin_map["pins"][0]["active_level"], "high")


if __name__ == "__main__":
    unittest.main()
