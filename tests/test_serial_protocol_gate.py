import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest


class SerialProtocolGateTest(unittest.TestCase):
    def test_line_based_ipd_parser_and_zero_link_sentinel_are_flagged(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "Core" / "Src" / "ea_modules"
            inc = root / "Core" / "Inc" / "ea_modules"
            src.mkdir(parents=True)
            inc.mkdir(parents=True)
            (src / "esp8266_at.c").write_text(
                "static char g_at_line[256];\n"
                "static int g_at_line_pos;\n"
                "static unsigned char g_client_link_id = 0; /* 0=无连接 */\n"
                "void esp_poll(void){\n"
                "  char ch='\\n';\n"
                "  if (ch == '\\n') {\n"
                "    if (line_starts_with(g_at_line, AT_RESP_IPD_PREFIX)) {}\n"
                "  }\n"
                "  if (g_client_link_id == 0) {}\n"
                "}\n",
                encoding="utf-8",
            )
            (inc / "esp8266_at.h").write_text(
                "#define AT_RESP_IPD_PREFIX \"+IPD,\"\n"
                "/* 获取当前连接的客户端 link_id（第一个有效的）; 0 表示无连接 */\n",
                encoding="utf-8",
            )
            (root / "Core" / "Src" / "app_controller.c").write_text(
                "typedef enum { APP_ST_WAIT_CLIENT, APP_ST_RUNNING } app_state_t;\n"
                "static app_state_t g_app_state;\n"
                "void esp_on_ipd_frame(void *frame){ if (g_app_state != APP_ST_RUNNING) return; }\n",
                encoding="utf-8",
            )

            result = subprocess.run(
                [sys.executable, "scripts/check_serial_protocol.py", str(root)],
                cwd=Path(__file__).resolve().parents[1],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            payload = json.loads(result.stdout)
            kinds = {item["kind"] for item in payload["findings"]}
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ipd_line_based_parser", kinds)
            self.assertIn("link_id_zero_sentinel", kinds)
            self.assertIn("ipd_first_frame_state_gate", kinds)

    def test_byte_stream_ipd_parser_with_ff_sentinel_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "Core" / "Src" / "ea_modules"
            src.mkdir(parents=True)
            (src / "esp8266_at.c").write_text(
                "#define AT_RESP_IPD_PREFIX \"+IPD,\"\n"
                "static unsigned char current_link_id = 0xFF;\n"
                "typedef enum { ST_PREFIX, ST_LINK, ST_LEN, ST_PAYLOAD } parser_state_t;\n"
                "void esp_feed_byte(unsigned char ch){\n"
                "  static parser_state_t state;\n"
                "  if (state == ST_PAYLOAD) { /* copy exact declared payload length */ }\n"
                "}\n",
                encoding="utf-8",
            )

            result = subprocess.run(
                [sys.executable, "scripts/check_serial_protocol.py", str(root)],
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
