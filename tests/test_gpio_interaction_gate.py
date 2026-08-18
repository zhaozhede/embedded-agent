import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest


class GpioInteractionGateTest(unittest.TestCase):
    def test_button_scan_inside_running_state_is_flagged(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "Core" / "Src"
            src.mkdir(parents=True)
            (src / "app_controller.c").write_text(
                "#include <stdbool.h>\n"
                "typedef enum { APP_STATE_WAIT_CLIENT, APP_STATE_RUNNING } app_state_t;\n"
                "extern bool key_scan(void);\n"
                "extern void debug_log_printf(const char *fmt, ...);\n"
                "static app_state_t app_state;\n"
                "void app_tick(void){\n"
                "  switch(app_state){\n"
                "  case APP_STATE_WAIT_CLIENT: break;\n"
                "  case APP_STATE_RUNNING:\n"
                "    if (key_scan()) { debug_log_printf(\"[BUTTON] name=K2 event=press\\r\\n\"); }\n"
                "    break;\n"
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            (src / "key.c").write_text("bool key_scan(void){ return false; }\n", encoding="utf-8")

            result = subprocess.run(
                [sys.executable, "scripts/check_gpio_interaction.py", str(root)],
                cwd=Path(__file__).resolve().parents[1],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            payload = json.loads(result.stdout)
            kinds = {item["kind"] for item in payload["findings"]}
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("button_scan_state_gated", kinds)

    def test_button_scan_before_state_switch_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "Core" / "Src"
            src.mkdir(parents=True)
            (src / "app_controller.c").write_text(
                "#include <stdbool.h>\n"
                "typedef enum { APP_STATE_WAIT_CLIENT, APP_STATE_RUNNING } app_state_t;\n"
                "extern bool key_scan(void);\n"
                "extern void debug_log_printf(const char *fmt, ...);\n"
                "static app_state_t app_state;\n"
                "void app_tick(void){\n"
                "  if (key_scan()) { debug_log_printf(\"[BUTTON] name=K2 event=press\\r\\n\"); }\n"
                "  switch(app_state){\n"
                "  case APP_STATE_WAIT_CLIENT: break;\n"
                "  case APP_STATE_RUNNING: break;\n"
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            (src / "key.c").write_text("bool key_scan(void){ return false; }\n", encoding="utf-8")

            result = subprocess.run(
                [sys.executable, "scripts/check_gpio_interaction.py", str(root)],
                cwd=Path(__file__).resolve().parents[1],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 0)
            self.assertTrue(payload["ok"])

    def test_button_event_direct_blocking_flow_is_flagged(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "Core" / "Src"
            src.mkdir(parents=True)
            (src / "driver_api.c").write_text(
                "typedef enum { BUTTON_EVENT_NONE, BUTTON_EVENT_LONG } button_event_t;\n"
                "extern button_event_t Button_Scan(int id);\n"
                "extern void ESP8266_Reset(void);\n"
                "extern void debug_log_printf(const char *fmt, ...);\n"
                "void Driver_Tick(void){\n"
                "  button_event_t evt = Button_Scan(0);\n"
                "  if (evt == BUTTON_EVENT_LONG) {\n"
                "    debug_log_printf(\"[BUTTON] name=PA0 event=long\\r\\n\");\n"
                "    ESP8266_Reset();\n"
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            (src / "main.c").write_text("extern void Driver_Tick(void);\nint main(void){ while(1){ Driver_Tick(); } }\n", encoding="utf-8")

            result = subprocess.run(
                [sys.executable, "scripts/check_gpio_interaction.py", str(root)],
                cwd=Path(__file__).resolve().parents[1],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            payload = json.loads(result.stdout)
            kinds = {item["kind"] for item in payload["findings"]}
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("button_event_calls_blocking_flow", kinds)

    def test_button_event_request_flag_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "Core" / "Src"
            src.mkdir(parents=True)
            (src / "driver_api.c").write_text(
                "typedef enum { BUTTON_EVENT_NONE, BUTTON_EVENT_LONG } button_event_t;\n"
                "extern button_event_t Button_Scan(int id);\n"
                "extern void ESP8266_RequestReset(void);\n"
                "extern void debug_log_printf(const char *fmt, ...);\n"
                "void Driver_Tick(void){\n"
                "  button_event_t evt = Button_Scan(0);\n"
                "  if (evt == BUTTON_EVENT_LONG) {\n"
                "    debug_log_printf(\"[BUTTON] name=PA0 event=long\\r\\n\");\n"
                "    ESP8266_RequestReset();\n"
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            (src / "main.c").write_text("extern void Driver_Tick(void);\nint main(void){ while(1){ Driver_Tick(); } }\n", encoding="utf-8")

            result = subprocess.run(
                [sys.executable, "scripts/check_gpio_interaction.py", str(root)],
                cwd=Path(__file__).resolve().parents[1],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 0)
            self.assertTrue(payload["ok"])


if __name__ == "__main__":
    unittest.main()
