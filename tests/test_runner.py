from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import unittest
from unittest.mock import patch

from embedded_driver_pipeline.config import SerialDebugConfig
from embedded_driver_pipeline.runner import capture_serial_debug, make_repair_context, run_runtime_log_gate, run_static_quality_gate


class RunnerTest(unittest.TestCase):
    def test_capture_serial_debug_reports_missing_port(self):
        with TemporaryDirectory() as tmp, patch("embedded_driver_pipeline.runner.glob.glob", return_value=[]):
            report = capture_serial_debug(
                SerialDebugConfig(port="auto", capture_seconds=0.1),
                Path(tmp),
                Path(tmp) / "serial.json",
            )

            self.assertEqual(report.status, "missing")
            self.assertTrue(report.path.exists())
            self.assertIn("no usable serial port", report.path.read_text(encoding="utf-8"))

    def test_capture_serial_debug_reads_pyserial_output(self):
        class FakeSerial:
            def __init__(self, *args, **kwargs):
                self.data = bytearray(b"BOOT OK\r\n")

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            @property
            def in_waiting(self):
                return len(self.data)

            def reset_input_buffer(self):
                pass

            def read(self, size):
                chunk = self.data[:size]
                del self.data[:size]
                return bytes(chunk)

        fake_serial = SimpleNamespace(Serial=FakeSerial)
        with TemporaryDirectory() as tmp, patch.dict("sys.modules", {"serial": fake_serial}):
            report = capture_serial_debug(
                SerialDebugConfig(port="/dev/ttyUSB0", capture_seconds=0.1),
                Path(tmp),
                Path(tmp) / "serial.json",
            )

            self.assertEqual(report.status, "captured")
            self.assertEqual(report.bytes_read, len(b"BOOT OK\r\n"))
            self.assertIn("BOOT OK", report.path.read_text(encoding="utf-8"))

    def test_static_quality_gate_rejects_todo_and_void_only_function(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Src").mkdir()
            (root / "Src" / "esp8266_at.c").write_text(
                "void ESP8266_SendData(int client_id, const unsigned char *data, unsigned short length) {\n"
                "    (void)client_id;\n"
                "    (void)data;\n"
                "    (void)length;\n"
                "    /* TODO: 通过 USART2 发送数据 */\n"
                "}\n",
                encoding="utf-8",
            )

            report = run_static_quality_gate(root, root / "quality.json")

            self.assertEqual(report.status, "failed")
            text = report.path.read_text(encoding="utf-8")
            self.assertIn("placeholder_text", text)
            self.assertIn("empty_or_void_only_function", text)

    def test_static_quality_gate_ignores_control_blocks_and_newlib_syscalls(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Src").mkdir()
            (root / "Src" / "main.c").write_text(
                "static void Error_Handler(void)\n"
                "{\n"
                "    __disable_irq();\n"
                "    while (1) {\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "Src" / "syscalls.c").write_text(
                "off_t _lseek(int file, off_t ptr, int dir)\n"
                "{\n"
                "    (void)file;\n"
                "    (void)ptr;\n"
                "    (void)dir;\n"
                "    return 0;\n"
                "}\n"
                "ssize_t _read(int file, void *ptr, size_t len)\n"
                "{\n"
                "    (void)file;\n"
                "    (void)ptr;\n"
                "    (void)len;\n"
                "    return 0;\n"
                "}\n",
                encoding="utf-8",
            )

            report = run_static_quality_gate(root, root / "quality.json")

            self.assertEqual(report.status, "passed")

    def test_runtime_log_gate_requires_real_serial_events(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            serial = root / "serial.json"
            serial.write_text(
                '{"target":"serial_debug","status":"no_data","stdout":"","stderr":"","bytes_read":0}',
                encoding="utf-8",
            )

            report = run_runtime_log_gate(serial, root / "runtime_gate.json", required_events=("[BOOT]", "[INIT]"))

            self.assertEqual(report.status, "failed")
            self.assertIn("[BOOT]", report.missing)

    def test_runtime_log_gate_does_not_treat_plain_fail_as_forbidden(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            serial = root / "serial.json"
            serial.write_text(
                '{"target":"serial_debug","status":"captured","stdout":"[BOOT]\\n[INIT]\\n[STATE] WIFI_SETUP fail, continue anyway\\n","stderr":"","bytes_read":64}',
                encoding="utf-8",
            )

            report = run_runtime_log_gate(serial, root / "runtime_gate.json", required_events=("[BOOT]", "[INIT]"))

            self.assertEqual(report.status, "passed")
            self.assertEqual(report.forbidden, ())

    def test_runtime_log_gate_rejects_bracketed_fail(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            serial = root / "serial.json"
            serial.write_text(
                '{"target":"serial_debug","status":"captured","stdout":"[BOOT]\\n[INIT]\\n[FAIL] ESP8266\\n","stderr":"","bytes_read":32}',
                encoding="utf-8",
            )

            report = run_runtime_log_gate(serial, root / "runtime_gate.json", required_events=("[BOOT]", "[INIT]"))

            self.assertEqual(report.status, "failed")
            self.assertIn("[FAIL]", report.forbidden)

    def test_repair_context_includes_focus_files_and_cache_strategy(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "stm32_project"
            for rel in ("Inc", "Src", "ThirdParty/STM32Cube/Drivers/STM32F1xx_HAL_Driver/Inc"):
                (project / rel).mkdir(parents=True)
            for rel in ("Inc/debug_log.h", "Src/debug_log.c", "Inc/driver_api.h", "Src/driver_api.c", "Src/main.c", "Makefile"):
                path = project / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("// test\n", encoding="utf-8")
            vendor_header = project / "ThirdParty" / "STM32Cube" / "Drivers" / "STM32F1xx_HAL_Driver" / "Inc" / "stm32f1xx_hal_gpio.h"
            vendor_header.write_text("// gpio api\n", encoding="utf-8")
            runtime_gate = root / "runtime_gate.json"
            runtime_gate.write_text(
                json.dumps(
                    {
                        "target": "runtime_log_gate",
                        "status": "failed",
                        "missing_events": ["[BOOT]", "[INIT]"],
                        "stdout_excerpt": "[STATE] only",
                        "stderr": "ThirdParty/STM32Cube/Drivers/STM32F1xx_HAL_Driver/Inc/stm32f1xx_hal_gpio.h: GPIO_InitTypeDef",
                    }
                ),
                encoding="utf-8",
            )

            context_path = make_repair_context(project, [runtime_gate], root / "repair_context.json")
            payload = json.loads(context_path.read_text(encoding="utf-8"))

        self.assertIn("focus_files", payload)
        self.assertIn("Src/debug_log.c", payload["focus_files"])
        self.assertIn("Src/driver_api.c", payload["focus_files"])
        self.assertIn("ThirdParty/STM32Cube/Drivers/STM32F1xx_HAL_Driver/Inc/stm32f1xx_hal_gpio.h", payload["focus_files"])
        self.assertTrue(any("project_state" in item for item in payload["read_strategy"]))
        self.assertTrue(any("不要重新扫描全工程" in item for item in payload["read_strategy"]))
        self.assertTrue(any("允许按需读取 ThirdParty/STM32Cube" in item for item in payload["read_strategy"]))


if __name__ == "__main__":
    unittest.main()
