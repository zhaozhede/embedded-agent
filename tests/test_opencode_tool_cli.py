from __future__ import annotations

import contextlib
import io
import json
import tempfile
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from embedded_driver_pipeline.cli import main
from embedded_driver_pipeline.output_layout import hardware_knowledge_path, pin_map_path
from embedded_driver_pipeline.project_workspace import create_project, save_upload, update_metadata


class OpenCodeToolCliTest(unittest.TestCase):
    def test_build_tool_runs_command_and_writes_report(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Makefile").write_text("all:\n\t@echo build-ok\n", encoding="utf-8")
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["opencode-tool", "build", "--cwd", str(root)])

            self.assertEqual(code, 0)
            payload = json.loads(stdout.getvalue())
            self.assertEqual(payload["status"], "passed")
            self.assertIn("build-ok", payload["stdout"])
            self.assertTrue(Path(payload["report"]).exists())

    def test_flash_tool_runs_command_and_writes_report(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Makefile").write_text("flash:\n\t@echo flash-ok\n", encoding="utf-8")
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["opencode-tool", "flash", "--cwd", str(root), "--command", "make flash"])

            self.assertEqual(code, 0)
            payload = json.loads(stdout.getvalue())
            self.assertEqual(payload["tool"], "flash")
            self.assertEqual(payload["status"], "passed")
            self.assertIn("flash-ok", payload["stdout"])

    def test_runtime_validate_captures_serial_and_syncs_workspace_reports(self):
        class FakeSerial:
            def __init__(self, *args, **kwargs):
                self.data = bytearray(b"[BOOT] ok\r\n[INIT] ok\r\n[STATE] running\r\n")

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

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            workspace = create_project(root / "user_file", "runtime_ok")
            project_dir = workspace.output_dir / "stm32_project"
            project_dir.mkdir(parents=True)
            fake_serial = SimpleNamespace(Serial=FakeSerial)
            stdout = io.StringIO()
            with patch.dict("sys.modules", {"serial": fake_serial}), contextlib.redirect_stdout(stdout):
                code = main(
                    [
                        "opencode-tool",
                        "runtime-validate",
                        "--cwd",
                        str(project_dir),
                        "--no-flash",
                        "--reset-command",
                        "true",
                        "--port",
                        "/dev/ttyUSB0",
                        "--seconds",
                        "0.1",
                    ]
                )

            self.assertEqual(code, 0)
            payload = json.loads(stdout.getvalue())
            self.assertEqual(payload["tool"], "runtime-validate")
            self.assertEqual(payload["status"], "passed")
            self.assertTrue((workspace.output_dir / "reports" / "serial_debug_report.json").exists())
            self.assertTrue((workspace.output_dir / "reports" / "runtime_log_gate_report.json").exists())

    def test_manual_search_without_selected_manuals_returns_empty_result(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manual_root = root / "manual_library"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(
                    [
                        "opencode-tool",
                        "manual-search",
                        "--cwd",
                        str(root),
                        "--manual-root",
                        str(manual_root),
                        "--query",
                        "AT+CIPSERVER",
                    ]
                )

            self.assertEqual(code, 0)
            payload = json.loads(stdout.getvalue())
            self.assertEqual(payload["tool"], "manual-search")
            self.assertEqual(payload["count"], 0)
            self.assertEqual(payload["results"], [])

    def test_project_context_returns_board_profile_and_platform(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            workspace = create_project(root / "user_file", "ctx")
            update_metadata(
                workspace,
                {
                    "target_vendor": "STMicroelectronics",
                    "target_chip": "STM32F103C8T6",
                    "target_package": "LQFP48",
                },
            )
            save_upload(workspace, "schematic.txt", b"USART1 PA9 PA10")
            hardware_knowledge_path(workspace.output_dir).parent.mkdir(parents=True, exist_ok=True)
            hardware_knowledge_path(workspace.output_dir).write_text("USART1_TX PA9 USART1_RX PA10", encoding="utf-8")
            pin_map_path(workspace.output_dir).write_text(
                '{"pins":[{"pin":"PA9","signal":"USART1_TX"},{"pin":"PA10","signal":"USART1_RX"}]}',
                encoding="utf-8",
            )
            project_dir = workspace.output_dir / "stm32_project"
            project_dir.mkdir(parents=True)

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["opencode-tool", "project-context", "--cwd", str(project_dir)])

            self.assertEqual(code, 0)
            payload = json.loads(stdout.getvalue())
            self.assertEqual(payload["tool"], "project-context")
            self.assertEqual(payload["platform"]["mcu_capability"]["family"], "stm32f1")
            self.assertEqual(payload["project_base"]["type"], "template")
            self.assertFalse(payload["cubemx_ioc_summary"]["available"])
            self.assertIn("output/analysis/board_profile.json", [item["path"] for item in payload["parsed_artifacts"]])

    def test_ensure_overlay_creates_makefile_overlay_and_include(self):
        with tempfile.TemporaryDirectory() as temp:
            project_dir = Path(temp) / "stm32_project"
            project_dir.mkdir()
            (project_dir / "Makefile").write_text(
                "C_SOURCES = Core/Src/main.c\n"
                "OBJECTS = $(addprefix $(BUILD_DIR)/,$(notdir $(C_SOURCES:.c=.o)))\n"
                "all:\n\t@echo build\n",
                encoding="utf-8",
            )

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["opencode-tool", "ensure-overlay", "--cwd", str(project_dir)])

            self.assertEqual(code, 0)
            payload = json.loads(stdout.getvalue())
            self.assertEqual(payload["tool"], "ensure-overlay")
            self.assertTrue((project_dir / "embedded_agent.mk").exists())
            makefile = (project_dir / "Makefile").read_text(encoding="utf-8")
            self.assertIn("-include embedded_agent.mk", makefile)
            overlay = (project_dir / "embedded_agent.mk").read_text(encoding="utf-8")
            self.assertIn("embedded-agent managed commands begin", overlay)
            self.assertIn("make flash", overlay)


if __name__ == "__main__":
    unittest.main()
