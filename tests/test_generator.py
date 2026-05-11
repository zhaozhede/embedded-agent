import tempfile
import unittest
from pathlib import Path

from embedded_driver_pipeline.generator import generated_project_dir, parse_and_write_file_blocks, postprocess_generated_project


class GeneratorTest(unittest.TestCase):
    def test_parse_file_blocks(self):
        text = """```file: Makefile
build:
\t@echo ok
```
```file: Src/main.c
int main(void) { return 0; }
```"""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            written = parse_and_write_file_blocks(text, root)
            self.assertEqual(len(written), 2)
            self.assertTrue((root / "Makefile").exists())
            self.assertTrue((root / "Src" / "main.c").exists())

    def test_reject_unsafe_path(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                parse_and_write_file_blocks("```file: ../bad\nx\n```", Path(temp))

    def test_postprocess_adds_hal_conf_and_patches_build_dir_target(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Src").mkdir()
            (root / "Inc").mkdir()
            (root / "Src" / "main.c").write_text('// Target STM32F103C8T6\n#include "stm32f1xx_hal.h"\nint main(void){return 0;}\n', encoding="utf-8")
            (root / "Makefile").write_text(
                ".PHONY: build\nBUILD_DIR = build\nLD_SCRIPT = $(BUILD_DIR)/bad.ld\nLDFLAGS = -mcpu=cortex-m3 --specs=nosys.specs -Wl,--start-group -lc -lm -Wl,--end-group\nbuild: $(BUILD_DIR)/firmware.elf\n$(BUILD_DIR):\n\tmkdir -p $@\n$(BUILD_DIR)/firmware.elf: $(OBJS) | $(BUILD_DIR)\n\t$(CC) $(LDFLAGS) -T$(LD_SCRIPT) -o $@ $(OBJS)\n",
                encoding="utf-8",
            )

            written = postprocess_generated_project(root)

            self.assertIn(root / "Inc" / "stm32f1xx_hal_conf.h", written)
            self.assertIn(root / "Src" / "syscalls.c", written)
            makefile = (root / "Makefile").read_text(encoding="utf-8")
            self.assertIn(root / "Linker" / "stm32f103c8.ld", written)
            self.assertTrue((root / "Linker" / "stm32f103c8.ld").exists())
            self.assertTrue((root / "Src" / "syscalls.c").exists())
            self.assertIn("LD_SCRIPT = Linker/stm32f103c8.ld", makefile)
            self.assertIn("$(BUILD_DIR)/.dir:", makefile)
            self.assertIn("| $(BUILD_DIR)/.dir", makefile)
            self.assertIn("LDLIBS", makefile)
            self.assertIn("$(OBJS) $(LDLIBS)", makefile)

    def test_postprocess_replaces_incomplete_hal_conf(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Src").mkdir()
            (root / "Inc").mkdir()
            (root / "Src" / "main.c").write_text('#include "stm32f1xx_hal.h"\n', encoding="utf-8")
            (root / "Inc" / "stm32f1xx_hal_conf.h").write_text(
                "#ifndef __STM32F1xx_HAL_CONF_H\n#define __STM32F1xx_HAL_CONF_H\n#define HAL_MODULE_ENABLED\n#endif\n",
                encoding="utf-8",
            )

            written = postprocess_generated_project(root)

            self.assertIn(root / "Inc" / "stm32f1xx_hal_conf.h", written)
            hal_conf = (root / "Inc" / "stm32f1xx_hal_conf.h").read_text(encoding="utf-8")
            self.assertIn('#include "stm32f1xx_hal_def.h"', hal_conf)
            self.assertIn('#include "stm32f1xx_hal_gpio.h"', hal_conf)
            self.assertIn('#include "stm32f1xx_hal_uart.h"', hal_conf)

    def test_postprocess_adds_required_stm32f1_sources_and_flags(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Src").mkdir()
            (root / "Inc").mkdir()
            (root / "Src" / "main.c").write_text('#include "stm32f1xx_hal.h"\n', encoding="utf-8")
            (root / "Makefile").write_text(
                "SDK_BASE = /opt/STM32CubeF1\nHAL_SRC = \\\n"
                "    $(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal.c\n"
                "PROJECT_SRC = \\\n"
                "    Src/main.c\n"
                "SRC = $(PROJECT_SRC) $(HAL_SRC)\n"
                "CFLAGS = -Wall -Wextra -Wundef -Wno-pointer-sign\n",
                encoding="utf-8",
            )

            postprocess_generated_project(root)

            makefile = (root / "Makefile").read_text(encoding="utf-8")
            self.assertIn("Src/syscalls.c", makefile)
            self.assertIn("stm32f1xx_hal_dma.c", makefile)
            self.assertIn("stm32f1xx_hal_rcc_ex.c", makefile)
            self.assertIn("-Wno-undef", makefile)
            self.assertIn("-Wno-discarded-qualifiers", makefile)

    def test_postprocess_adds_local_git_script(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)

            written = postprocess_generated_project(root)

            script = root / "scripts" / "project_git.sh"
            self.assertIn(root / ".gitignore", written)
            self.assertIn(script, written)
            self.assertTrue(script.exists())
            self.assertIn("工程里程碑", script.read_text(encoding="utf-8"))

    def test_generated_project_dir_is_stable(self):
        self.assertEqual(generated_project_dir(Path("/tmp/work")).name, "stm32_project")


if __name__ == "__main__":
    unittest.main()
