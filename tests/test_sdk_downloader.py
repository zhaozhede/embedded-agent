import tempfile
import unittest
from pathlib import Path

from embedded_driver_pipeline.sdk_downloader import (
    fix_st_sdk_submodules,
    parse_families,
    run_stm32_sdk_download,
)


class SdkDownloaderTest(unittest.TestCase):
    def test_parse_families_accepts_all_and_aliases(self):
        available = ["F1", "L4+", "H7"]

        self.assertEqual(parse_families("f1 l4plus", available), ["F1", "L4+"])
        self.assertEqual(parse_families("all", available), available)

    def test_parse_families_rejects_unknown_family(self):
        with self.assertRaisesRegex(ValueError, "未知 STM32 系列"):
            parse_families("F1,Z9", ["F1"])

    def test_download_plan_defaults_to_selected_family(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            results = run_stm32_sdk_download(
                sdk_root=root / "st_sdks",
                chip_data_root=root / "chip-data",
                families="F1",
                dry_run=True,
            )

            names = {result.name for result in results}
            self.assertIn("STM32CubeF1", names)
            self.assertIn("STM32_open_pin_data", names)
            self.assertIn("cmsis-device-f1", names)
            self.assertNotIn("STM32CubeF4", names)
            self.assertNotIn("cmsis-svd", names)
            self.assertTrue(all(result.status == "planned" for result in results))

    def test_download_plan_maps_l4plus_to_l4_chip_data(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            results = run_stm32_sdk_download(
                sdk_root=root / "st_sdks",
                chip_data_root=root / "chip-data",
                families="L4+",
                dry_run=True,
            )

            names = {result.name for result in results}
            self.assertIn("STM32CubeL4Plus", names)
            self.assertIn("cmsis-device-l4", names)

    def test_download_skips_existing_sdk_without_calling_runner(self):
        calls: list[list[str]] = []

        def runner(command):
            calls.append(list(command))
            return 0

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            existing = root / "st_sdks" / "STM32CubeF1"
            existing.mkdir(parents=True)
            (existing / "README.md").write_text("exists", encoding="utf-8")

            results = run_stm32_sdk_download(
                sdk_root=root / "st_sdks",
                chip_data_root=root / "chip-data",
                families="F1",
                include_chip_data=False,
                runner=runner,
            )

            self.assertEqual(results[0].status, "skipped")
            self.assertEqual(calls, [])

    def test_fix_submodules_clones_missing_relative_submodule(self):
        calls: list[list[str]] = []

        def runner(command):
            calls.append(list(command))
            target = Path(command[-1])
            target.mkdir(parents=True)
            (target / "module.c").write_text("ok", encoding="utf-8")
            return 0

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sdk = root / "st_sdks" / "STM32CubeF1"
            sdk.mkdir(parents=True)
            (sdk / ".gitmodules").write_text(
                """
[submodule "Drivers/STM32F1xx_HAL_Driver"]
    path = Drivers/STM32F1xx_HAL_Driver
    url = ../stm32f1xx_hal_driver.git
""",
                encoding="utf-8",
            )

            results = fix_st_sdk_submodules(root / "st_sdks", runner=runner, temp_root=root / "tmp")

            self.assertTrue((sdk / "Drivers" / "STM32F1xx_HAL_Driver" / "module.c").exists())
            self.assertEqual(results[0].status, "ok")
            self.assertEqual(calls[0][0:3], ["git", "clone", "--depth"])
            self.assertEqual(calls[0][-2], "https://github.com/STMicroelectronics/stm32f1xx_hal_driver.git")


if __name__ == "__main__":
    unittest.main()
