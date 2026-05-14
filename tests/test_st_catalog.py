import tempfile
import unittest
from pathlib import Path

from embedded_driver_pipeline.st_catalog import build_st_catalog, resolve_st_chip


class StCatalogTest(unittest.TestCase):
    def test_build_and_resolve_f1_part(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sdk = root / "st_sdks" / "STM32CubeF1"
            chip_data = root / "chip-data" / "cmsis-device-f1" / "Include"

            (sdk / "Drivers" / "STM32F1xx_HAL_Driver").mkdir(parents=True)
            cmsis = sdk / "Drivers" / "CMSIS" / "Device" / "ST" / "STM32F1xx"
            (cmsis / "Source" / "Templates" / "gcc" / "linker").mkdir(parents=True)
            (cmsis / "Source" / "Templates" / "gcc" / "startup_stm32f103xb.s").write_text("", encoding="utf-8")
            (cmsis / "Source" / "Templates" / "gcc" / "linker" / "STM32F103XB_FLASH.ld").write_text("", encoding="utf-8")
            chip_data.mkdir(parents=True)
            (chip_data / "stm32f103xb.h").write_text("", encoding="utf-8")
            (chip_data / "stm32f1xx.h").write_text(
                """
#if defined(STM32F103xB)
#endif
/* #define STM32F103xB */ /*!< STM32F103C8 and STM32F103CB */
""",
                encoding="utf-8",
            )

            catalog = build_st_catalog(root / "st_sdks", root / "chip-data")
            resolved = resolve_st_chip("STM32F103C8T6", catalog)

            self.assertEqual(len(catalog.families), 1)
            self.assertEqual(resolved.chip.chip_id, "stm32f103xb")
            self.assertEqual(resolved.chip.define_symbol, "STM32F103xB")
            self.assertIn("STM32F103C8T6", resolved.chip.orderable_part_numbers)
            self.assertTrue(resolved.chip.startup_path.endswith("startup_stm32f103xb.s"))
            self.assertTrue(resolved.chip.linker_path.endswith("STM32F103XB_FLASH.ld"))


if __name__ == "__main__":
    unittest.main()
