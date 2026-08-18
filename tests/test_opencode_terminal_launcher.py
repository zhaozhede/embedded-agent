from __future__ import annotations

import os
import io
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from embedded_driver_pipeline.project_workspace import create_project, save_cubemx_project_upload
from embedded_driver_pipeline.web_server import open_opencode_terminal, open_validation_terminal, prepare_opencode_terminal_launcher


class OpenCodeTerminalLauncherTest(unittest.TestCase):
    def test_prepare_launcher_writes_project_script(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            (repo / "scripts").mkdir(parents=True)
            (repo / "scripts" / "run_opencode.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
            workspace = create_project(root / "user_file", "demo")
            (workspace.root / "requirements.md").write_text("# 需求\n\n点灯并输出日志。\n", encoding="utf-8")
            analysis_dir = workspace.output_dir / "analysis"
            analysis_dir.mkdir(parents=True)
            (analysis_dir / "pin_map.json").write_text('{"pins":[{"pin":"PA1","role":"LED"}]}', encoding="utf-8")
            (analysis_dir / "hardware_knowledge.md").write_text("PA1 连接 LED。\n", encoding="utf-8")
            (analysis_dir / "board_profile.json").write_text('{"target_chip":"STM32F103C8T6"}', encoding="utf-8")
            project_dir = workspace.output_dir / "stm32_project"
            project_dir.mkdir(parents=True)
            (project_dir / "Makefile").write_text(
                "OBJECTS = main.o\nall:\n\t@echo ok\n",
                encoding="utf-8",
            )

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
            self.assertTrue((project_dir / "embedded_agent.mk").exists())
            self.assertIn("-include embedded_agent.mk", (project_dir / "Makefile").read_text(encoding="utf-8"))
            context_dir = project_dir / ".embedded_agent_codegen" / "context"
            self.assertTrue((context_dir / "manifest.json").exists())
            self.assertIn("点灯并输出日志", (context_dir / "requirements.md").read_text(encoding="utf-8"))
            self.assertIn("PA1", (context_dir / "pin_map.json").read_text(encoding="utf-8"))
            self.assertIn("embedded-agent 需求文档同步副本", (project_dir / "requirements.md").read_text(encoding="utf-8"))
            self.assertEqual(result["project_dir"], str((workspace.output_dir / "stm32_project").resolve()))
            self.assertIn(".embedded_agent/code_agent_session.json", result["session_state"])
            self.assertIn(".embedded_agent_codegen/context/manifest.json", result["context_manifest"])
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
                patch("embedded_driver_pipeline.web_server._spawn_terminal_async") as spawn:
                result = open_opencode_terminal(repo, workspace)

            self.assertEqual(result["status"], "requested")
            self.assertEqual(result["terminal"], "/usr/bin/xdg-terminal-exec")
            command = result["terminal_command"]
            self.assertEqual(command[0], "/usr/bin/xdg-terminal-exec")
            self.assertIn(f"--dir={(workspace.output_dir / 'stm32_project').resolve()}", command)
            self.assertIn("--", command)
            spawn.assert_called_once()

    def test_open_validation_terminal_uses_default_terminal_and_make_help_script(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            workspace = create_project(root / "user_file", "demo")
            project_dir = workspace.output_dir / "stm32_project"
            project_dir.mkdir(parents=True)
            (project_dir / "Makefile").write_text(
                "all:\n\t@echo ok\n",
                encoding="utf-8",
            )

            with patch.dict(os.environ, {"DISPLAY": ":1"}, clear=True), \
                patch("embedded_driver_pipeline.web_server.shutil.which", return_value="/usr/bin/xdg-terminal-exec"), \
                patch("embedded_driver_pipeline.web_server._spawn_terminal_async") as spawn:
                result = open_validation_terminal(workspace)

            self.assertEqual(result["status"], "requested")
            self.assertEqual(result["terminal"], "/usr/bin/xdg-terminal-exec")
            command = result["terminal_command"]
            self.assertEqual(command[0], "/usr/bin/xdg-terminal-exec")
            self.assertIn(f"--dir={project_dir.resolve()}", command)
            self.assertIn("--", command)
            self.assertNotIn("--hold", command)
            script = Path(str(result["script"]))
            self.assertIn("make help", script.read_text(encoding="utf-8"))
            self.assertNotIn("embedded_agent.mk", (project_dir / "Makefile").read_text(encoding="utf-8"))
            spawn.assert_called_once()

    def test_frontend_contains_guided_code_agent_action(self):
        app_js = Path("embedded_driver_pipeline/web_static/app.js").read_text(encoding="utf-8")
        index_html = Path("embedded_driver_pipeline/web_static/index.html").read_text(encoding="utf-8")

        self.assertIn("projectPrimaryActionBtn", index_html)
        self.assertIn("runProjectWorkflowAction", app_js)
        self.assertIn("open_code_agent", app_js)
        self.assertIn("opencode-terminal", app_js)

    def test_guided_frontend_binds_validation_terminal_action(self):
        app_js = Path("embedded_driver_pipeline/web_guided_static/app.js").read_text(encoding="utf-8")

        self.assertIn("function bindValidationActions", app_js)
        self.assertIn("openValidationTerminalBtn", app_js)
        self.assertIn("function openValidationTerminal", app_js)
        self.assertIn("validation-terminal", app_js)


if __name__ == "__main__":
    unittest.main()
