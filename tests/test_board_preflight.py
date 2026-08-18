from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from embedded_driver_pipeline.board_preflight import read_board_live_status, run_board_preflight
from embedded_driver_pipeline.output_layout import board_preflight_report_path
from embedded_driver_pipeline.project_workspace import create_project, read_metadata, update_metadata
from embedded_driver_pipeline.st_catalog import build_st_catalog


class BoardPreflightTest(unittest.TestCase):
    def test_valid_chip_without_connected_tools_is_warning(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            catalog_path = _write_f103_catalog(root)
            workspace = create_project(root / "user_file", "demo")
            update_metadata(
                workspace,
                {
                    "target_vendor": "STMicroelectronics",
                    "target_chip": "STM32F103C8T6",
                    "target_package": "LQFP48",
                },
            )

            with patch("embedded_driver_pipeline.board_preflight.shutil.which", return_value=None), patch(
                "embedded_driver_pipeline.board_preflight.glob.glob", return_value=[]
            ):
                report = run_board_preflight(workspace, catalog_path)

            self.assertEqual(report["status"], "warning")
            self.assertEqual(report["target"]["resolved_chip_id"], "stm32f103xb")
            self.assertTrue(report["target"]["known_orderable_part"])
            self.assertIn("未检测到烧录/调试工具", " ".join(report["warnings"]))
            self.assertTrue(board_preflight_report_path(workspace.output_dir).exists())
            self.assertEqual(read_metadata(workspace)["board_preflight_status"], "warning")

    def test_chip_without_downloaded_sdk_is_warning_not_blocker(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            catalog_path = _write_f103_catalog(root, without_sdk=True)
            workspace = create_project(root / "user_file", "demo")
            update_metadata(
                workspace,
                {
                    "target_vendor": "STMicroelectronics",
                    "target_chip": "STM32F103C8T6",
                    "target_package": "LQFP48",
                },
            )

            with patch("embedded_driver_pipeline.board_preflight.shutil.which", return_value=None), patch(
                "embedded_driver_pipeline.board_preflight.glob.glob", return_value=[]
            ):
                report = run_board_preflight(workspace, catalog_path)

            self.assertEqual(report["status"], "warning")
            self.assertEqual(report["blockers"], [])
            self.assertTrue(any("独立 ST SDK" in warning for warning in report["warnings"]))

    def test_non_orderable_chip_blocks_generation(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            catalog_path = _write_f103_catalog(root)
            workspace = create_project(root / "user_file", "demo")
            update_metadata(
                workspace,
                {
                    "target_vendor": "STMicroelectronics",
                    "target_chip": "STM32F103CT6",
                    "target_package": "LQFP48",
                },
            )

            with patch("embedded_driver_pipeline.board_preflight.shutil.which", return_value=None), patch(
                "embedded_driver_pipeline.board_preflight.glob.glob", return_value=[]
            ):
                report = run_board_preflight(workspace, catalog_path)

            self.assertEqual(report["status"], "failed")
            self.assertIn("不是芯片库中的具体订货号", " ".join(report["blockers"]))

    def test_live_board_status_reports_flash_and_serial(self):
        def fake_which(command: str) -> str | None:
            if command in {"lsusb", "openocd", "STM32_Programmer_CLI"}:
                return f"/usr/bin/{command}"
            return None

        def fake_run_command(argv: list[str], timeout: float) -> dict[str, object]:
            return {
                "command": " ".join(argv),
                "returncode": 0,
                "ok": True,
                "elapsed_seconds": 0.01,
                "stdout": "Bus 001 Device 002: ID 0483:3748 STMicroelectronics ST-LINK/V2\n",
                "stderr": "",
            }

        with patch("embedded_driver_pipeline.board_preflight.shutil.which", side_effect=fake_which), patch(
            "embedded_driver_pipeline.board_preflight._run_command", side_effect=fake_run_command
        ), patch("embedded_driver_pipeline.board_preflight.glob.glob", return_value=["/dev/ttyUSB0"]), patch(
            "embedded_driver_pipeline.board_preflight.os.open", return_value=3
        ), patch("embedded_driver_pipeline.board_preflight.os.close"):
            status = read_board_live_status()

        self.assertIn("SWD/ST-Link", status["summary"]["flash"])
        self.assertIn("UART Bootloader", status["summary"]["flash"])
        self.assertEqual(status["summary"]["serial"], "/dev/ttyUSB0")
        self.assertEqual(status["serial"]["status"], "usable")

    def test_live_board_status_ignores_builtin_ttyS_ports(self):
        with patch.dict("sys.modules", {"serial": None, "serial.tools": None, "serial.tools.list_ports": None}), patch(
            "embedded_driver_pipeline.board_preflight.shutil.which", return_value=None
        ), patch(
            "embedded_driver_pipeline.board_preflight.glob.glob",
            side_effect=lambda pattern: ["/dev/ttyS0"] if pattern == "/dev/ttyS*" else [],
        ), patch("embedded_driver_pipeline.board_preflight.os.open", return_value=3), patch(
            "embedded_driver_pipeline.board_preflight.os.close"
        ):
            status = read_board_live_status()

        self.assertEqual(status["serial"]["status"], "missing")
        self.assertEqual(status["summary"]["serial"], "未接入")

    def test_live_board_status_does_not_summarize_tool_ready_as_connected(self):
        def fake_which(command: str) -> str | None:
            if command == "openocd":
                return "/usr/bin/openocd"
            return None

        with patch("embedded_driver_pipeline.board_preflight.shutil.which", side_effect=fake_which), patch(
            "embedded_driver_pipeline.board_preflight.glob.glob", return_value=["/dev/ttyUSB0"]
        ), patch("embedded_driver_pipeline.board_preflight.os.open", return_value=3), patch(
            "embedded_driver_pipeline.board_preflight.os.close"
        ):
            status = read_board_live_status()

        self.assertEqual(status["summary"]["flash"], "UART Bootloader")
        self.assertIn(
            {"method": "SWD/ST-Link", "status": "tool_ready", "tools": ["openocd"], "note": "用于常规 SWD 下载、读芯片 ID、复位和调试。"},
            status["flash_methods"],
        )

    def test_live_board_status_prefers_stable_serial_by_id_alias(self):
        def fake_glob(pattern: str) -> list[str]:
            if pattern == "/dev/serial/by-id/*":
                return ["/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"]
            if pattern == "/dev/ttyUSB*":
                return ["/dev/ttyUSB0"]
            return []

        def fake_resolve(self: Path) -> Path:
            if str(self) in {"/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0", "/dev/ttyUSB0"}:
                return Path("/dev/ttyUSB0")
            return self

        with patch.dict("sys.modules", {"serial": None, "serial.tools": None, "serial.tools.list_ports": None}), patch(
            "embedded_driver_pipeline.board_preflight.shutil.which", return_value=None
        ), patch("embedded_driver_pipeline.board_preflight.glob.glob", side_effect=fake_glob), patch.object(
            Path, "resolve", fake_resolve
        ), patch(
            "embedded_driver_pipeline.board_preflight.os.open", return_value=3
        ), patch("embedded_driver_pipeline.board_preflight.os.close"):
            status = read_board_live_status()

        ports = [item["device"] for item in status["serial"]["ports"]]
        self.assertEqual(ports, ["/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"])


def _write_f103_catalog(root: Path, without_sdk: bool = False) -> Path:
    sdk = root / "st_sdks" / "STM32CubeF1"
    chip_data = root / "chip-data" / "cmsis-device-f1" / "Include"
    (sdk / "Drivers" / "STM32F1xx_HAL_Driver").mkdir(parents=True)
    cmsis = sdk / "Drivers" / "CMSIS" / "Device" / "ST" / "STM32F1xx"
    (cmsis / "Source" / "Templates" / "gcc" / "linker").mkdir(parents=True)
    (cmsis / "Source" / "Templates" / "gcc" / "startup_stm32f103xb.s").write_text("", encoding="utf-8")
    (cmsis / "Source" / "Templates" / "gcc" / "linker" / "STM32F103XB_FLASH.ld").write_text("", encoding="utf-8")
    chip_data.mkdir(parents=True)
    (chip_data / "stm32f103xb.h").write_text("", encoding="utf-8")
    (chip_data / "stm32f1xx.h").write_text(
        """
#if defined(STM32F103xB)
#endif
/* #define STM32F103xB */ /*!< STM32F103C8 and STM32F103CB */
""",
        encoding="utf-8",
    )
    catalog = build_st_catalog(root / "st_sdks", root / "chip-data")
    if without_sdk:
        catalog = catalog.to_dict()
        for chip in catalog["chips"]:
            for key in ("sdk_path", "startup_path", "linker_path", "cmsis_device_path", "device_header_path", "hal_driver_path"):
                chip[key] = ""
        catalog_path = root / "stm32_catalog.json"
        catalog_path.write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
        return catalog_path
    catalog_path = root / "stm32_catalog.json"
    catalog.write(catalog_path)
    return catalog_path


if __name__ == "__main__":
    unittest.main()
