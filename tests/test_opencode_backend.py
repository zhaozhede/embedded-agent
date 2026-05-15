import tempfile
import unittest
from pathlib import Path

from embedded_driver_pipeline.config import CodeAgentConfig
from embedded_driver_pipeline.opencode_backend import OpenCodeBackend


class OpenCodeBackendTest(unittest.TestCase):
    def test_opencode_backend_tracks_project_file_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "project"
            work = root / "out"
            (project / "Src").mkdir(parents=True)
            (project / "ThirdParty" / "STM32Cube").mkdir(parents=True)
            (project / "Src" / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
            (project / "ThirdParty" / "STM32Cube" / "vendor.c").write_text("vendor\n", encoding="utf-8")
            fake = root / "fake_opencode.sh"
            fake.write_text(
                """#!/usr/bin/env bash
set -euo pipefail
cat >/dev/null
printf 'int main(void){return 1;}\\n' > Src/main.c
echo '{"type":"tool_use","part":{"tool":"edit","state":{"status":"completed","output":"edited"}}}'
echo '{"type":"text","part":{"text":"已修改 main.c"}}'
""",
                encoding="utf-8",
            )
            fake.chmod(fake.stat().st_mode | 0o111)
            events = []

            result = OpenCodeBackend(
                CodeAgentConfig(command=str(fake), timeout_seconds=5, dangerously_skip_permissions=False)
            ).run_task(
                project_dir=project,
                work_dir=work,
                round_index=0,
                phase="opencode_test",
                title="测试",
                prompt="读取 task.md",
                batch=None,
                on_event=lambda event, payload: events.append((event, payload)),
            )

            self.assertEqual(result.content, "已修改 main.c")
            self.assertEqual([path.relative_to(project).as_posix() for path in result.written], ["Src/main.c"])
            self.assertEqual(result.write_records[0]["mode"], "opencode_edit")
            self.assertTrue((project / "AGENTS.md").exists())
            self.assertTrue((project / "opencode.json").exists())
            self.assertTrue(result.event_log_path.exists())
            self.assertTrue(any(event == "opencode_event" for event, _payload in events))
            self.assertTrue(any(event == "opencode_files_changed" for event, _payload in events))
            self.assertLess(
                next(index for index, (event, _payload) in enumerate(events) if event == "opencode_event"),
                next(index for index, (event, _payload) in enumerate(events) if event == "llm_done"),
            )

    def test_opencode_backend_streams_reasoning_steps_and_tool_details(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "project"
            work = root / "out"
            (project / "Src").mkdir(parents=True)
            (project / "Src" / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
            fake = root / "fake_opencode.sh"
            fake.write_text(
                """#!/usr/bin/env bash
set -euo pipefail
cat >/dev/null
echo '{"type":"step_start","part":{"type":"step-start","snapshot":"scan"}}'
echo '{"type":"reasoning","part":{"text":"先看任务，再修改文件。"}}'
echo '{"type":"tool_use","part":{"tool":"read","state":{"status":"completed","title":"Read Src/main.c","input":{"file":"Src/main.c"},"output":"int main(void){return 0;}","time":{"start":1000,"end":1300}}}}'
printf 'int main(void){return 2;}\\n' > Src/main.c
echo '{"type":"step_finish","part":{"type":"step-finish","reason":"stop","tokens":{"input":10,"output":20,"reasoning":3,"cache":{"read":8,"write":0}},"cost":0.001}}'
echo '{"type":"text","part":{"text":"完成修改。"}}'
""",
                encoding="utf-8",
            )
            fake.chmod(fake.stat().st_mode | 0o111)
            events = []

            OpenCodeBackend(CodeAgentConfig(command=str(fake), timeout_seconds=5)).run_task(
                project_dir=project,
                work_dir=work,
                round_index=0,
                phase="opencode_test",
                title="测试",
                prompt="读取 task.md",
                batch="core",
                on_event=lambda event, payload: events.append((event, payload)),
            )

            opencode_payloads = [payload for event, payload in events if event == "opencode_event"]
            self.assertTrue(any(payload.get("kind") == "step" for payload in opencode_payloads))
            self.assertTrue(any(payload.get("kind") == "reasoning" for payload in opencode_payloads))
            tool_payload = next(payload for payload in opencode_payloads if payload.get("kind") == "tool")
            self.assertEqual(tool_payload["tool"], "read")
            self.assertEqual(tool_payload["label"], "读取文件: Src/main.c")
            self.assertEqual(tool_payload["target"], "Src/main.c")
            self.assertEqual(tool_payload["elapsed_seconds"], 0.3)
            self.assertTrue(any(event == "llm_delta" and payload.get("reasoning_delta") for event, payload in events))

    def test_opencode_backend_rejects_vendor_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "project"
            work = root / "out"
            (project / "ThirdParty" / "STM32Cube").mkdir(parents=True)
            (project / "ThirdParty" / "STM32Cube" / "vendor.c").write_text("vendor\n", encoding="utf-8")
            fake = root / "fake_opencode.sh"
            fake.write_text(
                """#!/usr/bin/env bash
set -euo pipefail
cat >/dev/null
printf 'changed\\n' > ThirdParty/STM32Cube/vendor.c
echo '{"type":"text","part":{"text":"改了 vendor"}}'
""",
                encoding="utf-8",
            )
            fake.chmod(fake.stat().st_mode | 0o111)

            with self.assertRaisesRegex(RuntimeError, "ThirdParty"):
                OpenCodeBackend(CodeAgentConfig(command=str(fake), timeout_seconds=5)).run_task(
                    project_dir=project,
                    work_dir=work,
                    round_index=0,
                    phase="opencode_test",
                    title="测试",
                    prompt="读取 task.md",
                    batch=None,
                    on_event=None,
                )

    def test_opencode_backend_reasoning_keeps_silent_idle_timeout_alive(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "project"
            work = root / "out"
            project.mkdir()
            fake = root / "fake_opencode.sh"
            fake.write_text(
                """#!/usr/bin/env bash
set -euo pipefail
cat >/dev/null
for i in 1 2 3 4 5; do
  echo '{"type":"reasoning","part":{"text":"still thinking"}}'
  sleep 0.35
done
echo '{"type":"text","part":{"text":"完成"}}'
""",
                encoding="utf-8",
            )
            fake.chmod(fake.stat().st_mode | 0o111)
            events = []

            result = OpenCodeBackend(
                CodeAgentConfig(command=str(fake), timeout_seconds=5, idle_timeout_seconds=1)
            ).run_task(
                project_dir=project,
                work_dir=work,
                round_index=0,
                phase="opencode_test",
                title="测试",
                prompt="读取 task.md",
                batch=None,
                on_event=lambda event, payload: events.append((event, payload)),
            )

            opencode_payloads = [payload for event, payload in events if event == "opencode_event"]
            self.assertEqual(result.content, "完成")
            self.assertTrue(any(payload.get("kind") == "reasoning" for payload in opencode_payloads))
            self.assertTrue(
                all(payload.get("raw_type") != "idle_timeout" for payload in opencode_payloads)
            )

    def test_opencode_backend_marks_interrupted_tools_cancelled(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "project"
            work = root / "out"
            project.mkdir()
            fake = root / "fake_opencode.sh"
            fake.write_text(
                """#!/usr/bin/env bash
set -euo pipefail
cat >/dev/null
echo '{"type":"tool_use","part":{"tool":"read","callID":"call_cancelled","state":{"status":"error","input":{},"metadata":{"interrupted":true}}}}'
echo '{"type":"text","part":{"text":"继续执行"}}'
""",
                encoding="utf-8",
            )
            fake.chmod(fake.stat().st_mode | 0o111)
            events = []

            OpenCodeBackend(CodeAgentConfig(command=str(fake), timeout_seconds=5)).run_task(
                project_dir=project,
                work_dir=work,
                round_index=0,
                phase="opencode_test",
                title="测试",
                prompt="读取 task.md",
                batch=None,
                on_event=lambda event, payload: events.append((event, payload)),
            )

            tool_payload = next(
                payload
                for event, payload in events
                if event == "opencode_event" and payload.get("kind") == "tool"
            )
            self.assertEqual(tool_payload["status"], "cancelled")
            self.assertEqual(tool_payload["label"], "工具调用已取消")
            self.assertIn("不是本项目工具层执行失败", tool_payload["detail"])
            self.assertFalse(any(event == "local_tool_done" for event, _payload in events))


if __name__ == "__main__":
    unittest.main()
