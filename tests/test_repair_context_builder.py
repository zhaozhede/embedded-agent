import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from embedded_driver_pipeline.project_workspace import append_repair_chat, create_project
from embedded_driver_pipeline.repair_context_builder import build_manual_repair_context


class RepairContextBuilderTest(unittest.TestCase):
    def test_build_manual_repair_context_uses_reports_chat_and_focus_files(self):
        with TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp) / "user_file", "debug-repair")
            project_dir = workspace.output_dir / "stm32_project"
            (project_dir / "Src" / "modules").mkdir(parents=True)
            (project_dir / "Inc" / "modules").mkdir(parents=True)
            (project_dir / "Makefile").write_text("build:\n\t@true\n", encoding="utf-8")
            (project_dir / "Src" / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
            (project_dir / "Src" / "modules" / "esp8266_at.c").write_text("void esp(void){}\n", encoding="utf-8")
            state_dir = project_dir / ".embedded_agent_codegen" / "state"
            state_dir.mkdir(parents=True)
            (state_dir / "project_state.json").write_text(
                json.dumps(
                    {
                        "project": "debug-repair",
                        "recent_writes": [{"path": "Src/modules/esp8266_at.c"}],
                        "source_files": [{"path": "Src/main.c"}, {"path": "Src/modules/esp8266_at.c"}],
                    }
                ),
                encoding="utf-8",
            )
            report_dir = workspace.output_dir / "reports"
            report_dir.mkdir(parents=True)
            (report_dir / "runtime_log_gate_report.json").write_text(
                json.dumps({"target": "runtime_log_gate", "status": "failed", "missing_events": ["[STATE]"]}),
                encoding="utf-8",
            )
            append_repair_chat(workspace, "user", "ESP8266 连接后没有串口状态日志")

            context_path = build_manual_repair_context(
                workspace,
                "ESP8266 AT+CIPSERVER 后没有 [STATE]",
                manual_serial_log="[BOOT] ok\n[WARN] ESP8266 no response\n",
            )
            payload = json.loads(context_path.read_text(encoding="utf-8"))

            self.assertEqual(payload["kind"], "manual_debug_repair")
            self.assertEqual(payload["diagnosis_mode"]["mode"], "symptom_driven_incremental_repair")
            self.assertTrue(payload["diagnosis_mode"]["user_can_be_brief"])
            self.assertIn("Src/main.c", payload["focus_files"])
            self.assertIn("Src/modules/esp8266_at.c", payload["focus_files"])
            self.assertIn("必须先输出根因假设", "；".join(payload["read_strategy"]))
            self.assertIn("单次修复最多读取 8 个项目文件", "；".join(payload["read_strategy"]))
            self.assertIn("必须直接修改文件", "；".join(payload["repair_execution_contract"]))
            self.assertTrue(payload["protocol_repair_hints"])
            self.assertIn("字节流", "；".join(payload["protocol_repair_hints"]))
            self.assertIn("ESP8266 no response", payload["manual_serial_log"]["text_tail"])
            self.assertTrue(payload["repair_chat_tail"])
            self.assertEqual(payload["latest_reports"][0]["status"], "failed")


if __name__ == "__main__":
    unittest.main()
