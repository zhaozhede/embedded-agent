from __future__ import annotations

import contextlib
import io
import json
import tempfile
from pathlib import Path
import unittest

from embedded_driver_pipeline.cli import main
from embedded_driver_pipeline.output_layout import hardware_knowledge_path, pin_map_path
from embedded_driver_pipeline.project_workspace import create_project, save_upload, update_metadata


class OpenCodeToolCliTest(unittest.TestCase):
    def test_build_tool_runs_command_and_writes_report(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Makefile").write_text("build:\n\t@echo build-ok\n", encoding="utf-8")
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["opencode-tool", "build", "--cwd", str(root), "--command", "make build"])

            self.assertEqual(code, 0)
            payload = json.loads(stdout.getvalue())
            self.assertEqual(payload["status"], "passed")
            self.assertIn("build-ok", payload["stdout"])
            self.assertTrue(Path(payload["report"]).exists())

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


if __name__ == "__main__":
    unittest.main()
