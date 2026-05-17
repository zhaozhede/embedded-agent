from __future__ import annotations

import contextlib
import io
import json
import tempfile
from pathlib import Path
import unittest

from embedded_driver_pipeline.cli import main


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


if __name__ == "__main__":
    unittest.main()
