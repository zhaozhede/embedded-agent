from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from embedded_driver_pipeline.config import SerialDebugConfig
from embedded_driver_pipeline.runner import capture_serial_debug, run_runtime_log_gate, run_static_quality_gate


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


if __name__ == "__main__":
    unittest.main()
