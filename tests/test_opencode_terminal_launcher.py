from __future__ import annotations

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from embedded_driver_pipeline.project_workspace import create_project
from embedded_driver_pipeline.web_server import open_opencode_terminal, prepare_opencode_terminal_launcher


class OpenCodeTerminalLauncherTest(unittest.TestCase):
    def test_prepare_launcher_writes_project_script(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            (repo / "scripts").mkdir(parents=True)
            (repo / "scripts" / "run_opencode.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
            workspace = create_project(root / "user_file", "demo")
            (workspace.output_dir / "stm32_project").mkdir(parents=True)

            result = prepare_opencode_terminal_launcher(repo, workspace)

            script = Path(str(result["script"]))
            self.assertTrue(script.exists())
            self.assertTrue(os.access(script, os.X_OK))
            text = script.read_text(encoding="utf-8")
            self.assertIn("EMBEDDED_AGENT_ROOT=", text)
            self.assertIn("scripts/run_opencode.sh", text)
            self.assertIn(str(workspace.output_dir / "stm32_project"), text)
            self.assertEqual(result["project_dir"], str((workspace.output_dir / "stm32_project").resolve()))
            self.assertIn("bash ", str(result["manual_command"]))

    def test_missing_stm32_project_is_clear_error(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            (repo / "scripts").mkdir(parents=True)
            (repo / "scripts" / "run_opencode.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
            workspace = create_project(root / "user_file", "demo")

            with self.assertRaises(FileNotFoundError) as cm:
                prepare_opencode_terminal_launcher(repo, workspace)
            self.assertIn("output/stm32_project", str(cm.exception))

    def test_open_terminal_without_display_returns_manual_command(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            (repo / "scripts").mkdir(parents=True)
            (repo / "scripts" / "run_opencode.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
            workspace = create_project(root / "user_file", "demo")
            (workspace.output_dir / "stm32_project").mkdir(parents=True)

            with patch.dict(os.environ, {}, clear=True):
                result = open_opencode_terminal(repo, workspace)

            self.assertEqual(result["status"], "manual")
            self.assertIn("manual_command", result)
            self.assertTrue(Path(str(result["script"])).exists())

    def test_frontend_contains_open_opencode_button_and_binding(self):
        app_js = Path("embedded_driver_pipeline/web_static/app.js").read_text(encoding="utf-8")
        index_html = Path("embedded_driver_pipeline/web_static/index.html").read_text(encoding="utf-8")

        self.assertIn("openOpencodeTerminalBtn", index_html)
        self.assertIn("openOpencodeTerminalBtn", app_js)
        self.assertIn("opencode-terminal", app_js)


if __name__ == "__main__":
    unittest.main()
