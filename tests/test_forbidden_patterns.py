import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest


class ForbiddenPatternsTest(unittest.TestCase):
    def test_default_scan_skips_vendor_dirs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            vendor = root / "Drivers" / "STM32F1xx_HAL_Driver" / "Src"
            vendor.mkdir(parents=True)
            (vendor / "stm32f1xx_hal.c").write_text("void f(void){ HAL_Delay(1); }\n", encoding="utf-8")
            app = root / "Core" / "Src"
            app.mkdir(parents=True)
            (app / "main.c").write_text("void main_loop(void){}\n", encoding="utf-8")

            result = subprocess.run(
                [sys.executable, "scripts/check_forbidden_patterns.py", str(root)],
                cwd=Path(__file__).resolve().parents[1],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 0)
            self.assertTrue(payload["ok"])
            self.assertIn("Drivers", payload["skipped_vendor_dirs"])

    def test_receive_to_idle_requires_hal_callback_and_nvic(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "Core" / "Src"
            src.mkdir(parents=True)
            (src / "imu.c").write_text(
                "void imu_start(void){ HAL_UARTEx_ReceiveToIdle_DMA(&huart3, buf, sizeof(buf)); }\n",
                encoding="utf-8",
            )

            result = subprocess.run(
                [sys.executable, "scripts/check_forbidden_patterns.py", str(root)],
                cwd=Path(__file__).resolve().parents[1],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            payload = json.loads(result.stdout)
            kinds = {item["kind"] for item in payload["findings"]}
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("missing_rx_event_callback", kinds)
            self.assertIn("missing_usart_nvic", kinds)

    def test_vla_checker_ignores_macro_arrays_and_index_access(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "Core" / "Src"
            src.mkdir(parents=True)
            (src / "ring.c").write_text(
                "#define RING_SIZE 128\n"
                "static uint8_t ring_buf[RING_SIZE];\n"
                "void push(uint8_t ch, uint16_t head){ ring_buf[head] = ch; }\n",
                encoding="utf-8",
            )

            result = subprocess.run(
                [sys.executable, "scripts/check_forbidden_patterns.py", str(root)],
                cwd=Path(__file__).resolve().parents[1],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            payload = json.loads(result.stdout)
            self.assertEqual(result.returncode, 0)
            self.assertTrue(payload["ok"])

    def test_vla_checker_flags_runtime_sized_declaration(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "Core" / "Src"
            src.mkdir(parents=True)
            (src / "bad.c").write_text(
                "void parse(uint16_t len){ uint8_t tmp[len]; tmp[0] = 0; }\n",
                encoding="utf-8",
            )

            result = subprocess.run(
                [sys.executable, "scripts/check_forbidden_patterns.py", str(root)],
                cwd=Path(__file__).resolve().parents[1],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            payload = json.loads(result.stdout)
            kinds = {item["kind"] for item in payload["findings"]}
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("vla_candidate", kinds)

    def test_blocking_wait_checker_flags_dma_and_tick_busy_waits(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "Core" / "Src"
            src.mkdir(parents=True)
            (src / "wifi.c").write_text(
                "void send(void){\n"
                "  uint32_t start = HAL_GetTick();\n"
                "  while (__HAL_DMA_GET_COUNTER(huart2.hdmatx) > 0) {\n"
                "    if (HAL_GetTick() - start > 5000) return;\n"
                "  }\n"
                "}\n"
                "void wait_resp(void){\n"
                "  uint32_t start = HAL_GetTick();\n"
                "  while (HAL_GetTick() - start < 3000) { parse_rx(); }\n"
                "}\n",
                encoding="utf-8",
            )

            result = subprocess.run(
                [sys.executable, "scripts/check_forbidden_patterns.py", str(root)],
                cwd=Path(__file__).resolve().parents[1],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            payload = json.loads(result.stdout)
            kinds = [item["kind"] for item in payload["findings"]]
            self.assertNotEqual(result.returncode, 0)
            self.assertGreaterEqual(kinds.count("blocking_wait"), 2)


if __name__ == "__main__":
    unittest.main()
