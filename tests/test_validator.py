import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from embedded_driver_pipeline.config import ProjectConfig
from embedded_driver_pipeline.validator import validate_inputs


class ValidatorTest(unittest.TestCase):
    def test_validate_allows_alternate_pin_labels(self):
        with TemporaryDirectory() as tmp:
            paths = self._fixture_paths(Path(tmp))
            paths["pin_map"].write_text(
                json.dumps(
                    {
                        "pins": [
                            {"pin": "PC13", "signal": "TAMPER", "circuit_role": "GPIO", "net": "PC13"},
                            {"pin": "PC13", "signal": "GPIO", "circuit_role": "GPIO", "net": "PC13"},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            report = validate_inputs(
                self._config(Path(tmp)),
                paths["pin_map"],
                paths["sdk_manifest"],
                paths["sdk_index"],
                paths["report"],
            )

            self.assertEqual(report["status"], "passed")
            self.assertFalse(report["errors"])
            self.assertTrue(any("pin duplicate: PC13" in warning for warning in report["warnings"]))

    def test_validate_rejects_hard_board_role_conflict(self):
        with TemporaryDirectory() as tmp:
            paths = self._fixture_paths(Path(tmp))
            paths["pin_map"].write_text(
                json.dumps(
                    {
                        "pins": [
                            {"pin": "PA1", "signal": "LED", "circuit_role": "LED"},
                            {"pin": "PA1", "signal": "KEY", "circuit_role": "KEY"},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaises(RuntimeError):
                validate_inputs(
                    self._config(Path(tmp)),
                    paths["pin_map"],
                    paths["sdk_manifest"],
                    paths["sdk_index"],
                    paths["report"],
                )

            report = json.loads(paths["report"].read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "failed")
            self.assertIn("pin conflict: PA1 is assigned to both LED and KEY", report["errors"])

    def _fixture_paths(self, root: Path) -> dict[str, Path]:
        paths = {
            "pin_map": root / "pin_map.json",
            "sdk_manifest": root / "sdk_manifest.json",
            "sdk_index": root / "sdk_api_index.json",
            "report": root / "validation_report.json",
        }
        paths["sdk_manifest"].write_text(
            json.dumps({"sdk_path": str(root / "sdk"), "sdk_name": "STM32F103C8T6 HAL"}),
            encoding="utf-8",
        )
        paths["sdk_index"].write_text(
            json.dumps(
                {
                    "headers": ["Drivers/CMSIS/Device/ST/STM32F1xx/Include/stm32f103c8t6.h"],
                    "sources": [],
                    "functions": [{"name": "HAL_Init"}],
                    "macros": [],
                }
            ),
            encoding="utf-8",
        )
        return paths

    def _config(self, root: Path) -> ProjectConfig:
        return ProjectConfig(
            project_name="demo",
            schematic_files=(),
            target_vendor="STMicroelectronics",
            target_chip="STM32F103C8T6",
            target_package="LQFP48",
            sdk_path=root / "sdk",
            output_dir=root,
        )


if __name__ == "__main__":
    unittest.main()
