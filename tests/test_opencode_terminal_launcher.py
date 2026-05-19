from __future__ import annotations

import os
import io
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from embedded_driver_pipeline.project_workspace import create_project, save_cubemx_project_upload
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
            self.assertIn("code_agent_pick_session", text)
            self.assertIn("code_agent_record_session", text)
            self.assertIn("state_cleared", text)
            self.assertIn("--session", text)
            self.assertIn(str(workspace.output_dir / "stm32_project"), text)
            self.assertEqual(result["project_dir"], str((workspace.output_dir / "stm32_project").resolve()))
            self.assertIn(".embedded_agent/code_agent_session.json", result["session_state"])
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

    def test_open_terminal_initializes_missing_stm32_project_from_cubemx_base(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            (repo / "scripts").mkdir(parents=True)
            (repo / "scripts" / "run_opencode.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
            workspace = create_project(root / "user_file", "demo")
            archive = io.BytesIO()
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("Demo/Demo.ioc", "Mcu.Name=STM32F103C8Tx\nProjectManager.TargetToolchain=Makefile\n")
                zf.writestr("Demo/Makefile", "build:\n\t@echo ok\n")
                zf.writestr("Demo/Core/Inc/main.h", "#pragma once\n")
                zf.writestr("Demo/Core/Src/main.c", "int main(void){return 0;}\n")
                zf.writestr("Demo/Core/Inc/stm32f1xx_hal_conf.h", "#pragma once\n")
                zf.writestr("Demo/STM32F103C8TX_FLASH.ld", "MEMORY {}\n")
                zf.writestr("Demo/startup_stm32f103xb.s", "startup\n")
            save_cubemx_project_upload(workspace, [("demo.zip", archive.getvalue())])
            self.assertFalse((workspace.output_dir / "stm32_project").exists())

            with patch.dict(os.environ, {}, clear=True):
                result = open_opencode_terminal(repo, workspace, root / "catalog.json")

            self.assertEqual(result["status"], "manual")
            self.assertTrue((workspace.output_dir / "stm32_project" / "Makefile").exists())
            self.assertIn("initialized_project", result)
            self.assertEqual(result["initialized_project"]["status"], "ready")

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

    def test_open_terminal_uses_only_xdg_default_terminal(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            (repo / "scripts").mkdir(parents=True)
            (repo / "scripts" / "run_opencode.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
            workspace = create_project(root / "user_file", "demo")
            (workspace.output_dir / "stm32_project").mkdir(parents=True)

            with patch.dict(os.environ, {"DISPLAY": ":1"}, clear=True), \
                patch("embedded_driver_pipeline.web_server.shutil.which", return_value="/usr/bin/xdg-terminal-exec"), \
                patch("embedded_driver_pipeline.web_server.subprocess.Popen") as popen:
                result = open_opencode_terminal(repo, workspace)

            self.assertEqual(result["status"], "opened")
            self.assertEqual(result["terminal"], "/usr/bin/xdg-terminal-exec")
            command = result["terminal_command"]
            self.assertEqual(command[0], "/usr/bin/xdg-terminal-exec")
            self.assertIn(f"--dir={(workspace.output_dir / 'stm32_project').resolve()}", command)
            self.assertIn("--hold", command)
            self.assertIn("--", command)
            popen.assert_called_once()

    def test_frontend_contains_guided_code_agent_action(self):
        app_js = Path("embedded_driver_pipeline/web_static/app.js").read_text(encoding="utf-8")
        index_html = Path("embedded_driver_pipeline/web_static/index.html").read_text(encoding="utf-8")

        self.assertIn("projectPrimaryActionBtn", index_html)
        self.assertIn("runProjectWorkflowAction", app_js)
        self.assertIn("open_code_agent", app_js)
        self.assertIn("opencode-terminal", app_js)


if __name__ == "__main__":
    unittest.main()
