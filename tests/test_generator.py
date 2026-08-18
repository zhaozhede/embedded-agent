import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from embedded_driver_pipeline.config import CodeAgentConfig, ProjectConfig
from embedded_driver_pipeline.generator import (
    GenerationBatch,
    _deepseek_payload,
    _generation_contract,
    _module_milestones_for_project,
    _opencode_module_task,
    _opencode_repair_or_single_task,
    _opencode_use_module_milestones,
    _prepare_opencode_context,
    _tool_apply_patch,
    _tool_read_file,
    _tool_search_code,
    apply_project_base,
    apply_project_template,
    generate_driver_project,
    generated_project_dir,
    is_template_only_project,
    mark_project_template_modified,
    materialize_stm32_sdk,
    parse_and_write_file_blocks,
    postprocess_generated_project,
    project_template_name,
    read_project_template_marker,
)
from embedded_driver_pipeline.llm import ChatResponse
from embedded_driver_pipeline.output_layout import model_output_path, model_write_events_path
from embedded_driver_pipeline.st_catalog import build_st_catalog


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

    def test_apply_patch_tool_changes_files_under_ignored_project_dir(self):
        project_parent = Path.cwd() / "user_file"
        project_parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=project_parent) as temp:
            project = Path(temp)
            (project / "Inc").mkdir()
            target = project / "Inc" / "board_config.h"
            target.write_text("#define BOARD_HAS_STATUS_LED 0\n", encoding="utf-8")
            patch_text = """diff --git a/Inc/board_config.h b/Inc/board_config.h
--- a/Inc/board_config.h
+++ b/Inc/board_config.h
@@ -1 +1 @@
-#define BOARD_HAS_STATUS_LED 0
+#define BOARD_HAS_STATUS_LED 1
"""

            result = _tool_apply_patch(project, patch_text)

            self.assertIn("#define BOARD_HAS_STATUS_LED 1", target.read_text(encoding="utf-8"))
            self.assertIn('"ok": true', result.content)
            self.assertEqual([path.relative_to(project).as_posix() for path in result.written], ["Inc/board_config.h"])

    def test_tools_allow_read_only_vendor_sdk_access_when_targeted(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            vendor = project / "ThirdParty" / "STM32Cube" / "Drivers" / "STM32F1xx_HAL_Driver" / "Inc"
            vendor.mkdir(parents=True)
            header = vendor / "stm32f1xx_hal_gpio.h"
            header.write_text("#define GPIO_MODE_OUTPUT_PP 0x00000001U\n", encoding="utf-8")
            (project / "Inc").mkdir()
            (project / "Inc" / "board_config.h").write_text("#define BOARD_LED_PIN 1\n", encoding="utf-8")

            default_search = _tool_search_code(project, "GPIO_MODE_OUTPUT_PP", "**/*", 20)
            sdk_search = _tool_search_code(
                project,
                "GPIO_MODE_OUTPUT_PP",
                "ThirdParty/**/*.h",
                20,
                include_vendor=True,
            )
            sdk_read = _tool_read_file(
                project,
                Path("ThirdParty/STM32Cube/Drivers/STM32F1xx_HAL_Driver/Inc/stm32f1xx_hal_gpio.h"),
                4000,
            )

            self.assertEqual(default_search["matches"], [])
            self.assertEqual(sdk_search["matches"][0]["path"], "ThirdParty/STM32Cube/Drivers/STM32F1xx_HAL_Driver/Inc/stm32f1xx_hal_gpio.h")
            self.assertIn("GPIO_MODE_OUTPUT_PP", sdk_read["content"])

    def test_apply_patch_tool_rejects_vendor_sdk_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            vendor = project / "ThirdParty" / "STM32Cube"
            vendor.mkdir(parents=True)
            (vendor / "vendor.c").write_text("int vendor;\n", encoding="utf-8")
            patch_text = """diff --git a/ThirdParty/STM32Cube/vendor.c b/ThirdParty/STM32Cube/vendor.c
--- a/ThirdParty/STM32Cube/vendor.c
+++ b/ThirdParty/STM32Cube/vendor.c
@@ -1 +1 @@
-int vendor;
+int vendor_changed;
"""

            with self.assertRaisesRegex(ValueError, "禁止修改 ThirdParty"):
                _tool_apply_patch(project, patch_text)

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

    def test_opencode_context_includes_profile_contracts_and_skills(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "stm32_project"
            project.mkdir()
            requirements = root / "requirements.md"
            requirements.write_text("# 需求\n生成 UART 工程\n", encoding="utf-8")
            hardware = root / "hardware_knowledge.md"
            hardware.write_text("USART1 PA9 PA10\n", encoding="utf-8")
            pin_map = root / "pin_map.json"
            pin_map.write_text('{"peripherals":[{"name":"USART1","type":"uart"}],"pins":[]}', encoding="utf-8")
            sdk_manifest = root / "sdk_manifest.json"
            sdk_manifest.write_text('{"files":[]}', encoding="utf-8")
            sdk_index = root / "sdk_api_index.json"
            sdk_index.write_text('{"headers":[],"sources":[],"functions":[],"macros":[],"examples":[],"build_files":[]}', encoding="utf-8")
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=root / "sdk",
                output_dir=root / "out",
                module_docs=(requirements,),
            )

            written = _prepare_opencode_context(config, project, hardware, pin_map, sdk_manifest, sdk_index, None)

            context = project / ".embedded_agent_codegen" / "context"
            manifest = json.loads((context / "manifest.json").read_text(encoding="utf-8"))
            self.assertIn(".embedded_agent_codegen/context/power_profile.json", manifest["primary_inputs"]["power_profile"])
            self.assertTrue((context / "resource_budget.json").exists())
            self.assertTrue((context / "rtos_profile.json").exists())
            self.assertTrue((context / "project_base.json").exists())
            self.assertTrue((context / "cubemx_project_manifest.json").exists())
            self.assertTrue((context / "cubemx_ioc_summary.json").exists())
            self.assertTrue((context / "contracts" / "validation_contract.json").exists())
            skill_ids = {entry["id"] for entry in manifest["codegen_skills"]}
            self.assertIn("stm32_low_power", skill_ids)
            self.assertIn("stm32_resource_budget", skill_ids)
            self.assertIn("stm32_rtos", skill_ids)
            self.assertIn(".embedded_agent_codegen/context/contracts/power_contract.json", written)

    def test_apply_stm32f1_template_uses_concrete_memory_size(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sdk, catalog_path = _fake_f103_sdk_and_catalog(root)
            project = root / "project"
            project.mkdir()
            config = ProjectConfig(
                project_name="demo board",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=sdk,
                output_dir=root / "out",
                st_catalog_path=catalog_path,
            )

            written = apply_project_template(config, project)

            self.assertTrue(written)
            makefile = (project / "Makefile").read_text(encoding="utf-8")
            memory = (project / "Linker" / "memory.ld").read_text(encoding="utf-8")
            self.assertIn("DEVICE_DEFINE = STM32F103xB", makefile)
            self.assertIn("LD_SCRIPT    = Linker/memory.ld", makefile)
            self.assertIn("startup_stm32f103xb.s", makefile)
            self.assertIn("-IInc/modules", makefile)
            self.assertIn("$(wildcard Src/modules/*.c)", makefile)
            self.assertIn("FLASH (rx) : ORIGIN = 0x08000000, LENGTH = 64K", memory)
            self.assertIn("RAM (xrw)  : ORIGIN = 0x20000000, LENGTH = 20K", memory)
            self.assertTrue((project / "Inc" / "main.h").exists())
            self.assertTrue((project / "scripts" / "smoke_verify.sh").exists())
            self.assertTrue(is_template_only_project(project))
            marker = read_project_template_marker(project)
            self.assertEqual(marker["template"], "f1_gcc_make")
            self.assertFalse(marker["model_modified"])

    def test_apply_cubemx_project_base_copies_uploaded_project(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            base = root / "base_project" / "cubemx"
            (base / "Core" / "Inc").mkdir(parents=True)
            (base / "Core" / "Src").mkdir(parents=True)
            (base / "Makefile").write_text("build:\n\t@echo cubemx\n", encoding="utf-8")
            (base / "Core" / "Inc" / "main.h").write_text("#pragma once\n", encoding="utf-8")
            (base / "Core" / "Src" / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
            project = root / "stm32_project"
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=root / "sdk",
                output_dir=root,
                project_base={
                    "type": "cubemx_project",
                    "project_root": str(base),
                    "path": str(base),
                    "toolchain": "makefile",
                },
            )

            written = apply_project_base(config, project)

            self.assertTrue(written)
            self.assertTrue((project / "Makefile").exists())
            self.assertTrue((project / "Core" / "Src" / "main.c").exists())
            marker = read_project_template_marker(project)
            self.assertEqual(marker["source"], "cubemx_project")
            self.assertTrue(is_template_only_project(project))

    def test_stm32_template_selection_covers_supported_families(self):
        cases = (
            ("STM32F103C8T6", "f1_gcc_make", "STM32F103xB", "-mcpu=cortex-m3 -mthumb", "Inc/stm32f1xx_hal_conf.h"),
            ("STM32F072RBT6", "generic_gcc_make", "STM32F072xB", "-mcpu=cortex-m0 -mthumb", "Inc/stm32f0xx_hal_conf.h"),
            ("STM32F401CCU6", "f4_gcc_make", "STM32F401xC", "-mcpu=cortex-m4 -mthumb", "Inc/stm32f4xx_hal_conf.h"),
            ("STM32G071RBT6", "g0_gcc_make", "STM32G071xx", "-mcpu=cortex-m0plus -mthumb", "Inc/stm32g0xx_hal_conf.h"),
            ("STM32H743ZIT6", "h7_gcc_make", "STM32H743xx", "-mcpu=cortex-m7 -mthumb", "Inc/stm32h7xx_hal_conf.h"),
            ("STM32L476RGT6", "l4_gcc_make", "STM32L476xx", "-mcpu=cortex-m4 -mthumb", "Inc/stm32l4xx_hal_conf.h"),
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            empty_sdk_root = root / "empty_sdks"
            empty_chip_root = root / "empty_chip_data"
            empty_sdk_root.mkdir()
            empty_chip_root.mkdir()
            catalog_path = root / "empty_catalog.json"
            build_st_catalog(empty_sdk_root, empty_chip_root).write(catalog_path)
            for chip, template_name, define_symbol, cpu_flags, hal_conf in cases:
                project = root / chip
                project.mkdir()
                config = ProjectConfig(
                    project_name=f"demo {chip}",
                    schematic_files=(),
                    target_vendor="STMicroelectronics",
                    target_chip=chip,
                    target_package="LQFP",
                    sdk_path=root / "missing_sdk",
                    output_dir=root / "out",
                    st_catalog_path=catalog_path,
                )

                self.assertEqual(project_template_name(config), template_name)
                written = apply_project_template(config, project)

                self.assertTrue(written)
                makefile = (project / "Makefile").read_text(encoding="utf-8")
                main_c = (project / "Src" / "main.c").read_text(encoding="utf-8")
                main_h = (project / "Inc" / "main.h").read_text(encoding="utf-8")
                hal_conf_text = (project / hal_conf).read_text(encoding="utf-8")
                memory = (project / "Linker" / "memory.ld").read_text(encoding="utf-8")
                self.assertIn(f"DEVICE_DEFINE = {define_symbol}", makefile)
                self.assertIn(f"CPU_FLAGS = {cpu_flags}", makefile)
                self.assertIn("DEBUG ?= 1", makefile)
                self.assertIn("-DBOARD_ENABLE_DEBUG_LOG=$(DEBUG)", makefile)
                self.assertIn("Src/debug_log.c", makefile)
                self.assertIn("HAL_SRC = $(wildcard $(SDK_BASE)/Drivers/", makefile)
                self.assertIn("make all     编译工程，生成 build/firmware.elf 和 build/firmware.bin", makefile)
                self.assertIn("make flash   先确保固件已编译，再执行 FLASH_COMMAND", makefile)
                self.assertIn("make verify  执行 VERIFY_COMMAND", makefile)
                self.assertIn("HAL_GetTick", main_c)
                self.assertIn("BOARD_DRIVER_TICK_PERIOD_MS", main_c)
                self.assertIn("不使用 HAL_Delay 阻塞主循环", main_c)
                self.assertNotIn("HAL_Delay(100U)", main_c)
                self.assertIn(hal_conf.split("/")[-1].replace("_conf.h", ".h"), main_h)
                self.assertTrue((project / hal_conf).exists())
                self.assertTrue((project / "Inc" / "debug_log.h").exists())
                self.assertTrue((project / "Src" / "debug_log.c").exists())
                board_config = (project / "Inc" / "board_config.h").read_text(encoding="utf-8")
                self.assertIn("BOARD_ENABLE_DEBUG_LOG DEBUG", board_config)
                self.assertIn("BOARD_DRIVER_TICK_PERIOD_MS", board_config)
                self.assertIn(hal_conf.split("/")[-1].replace("_conf.h", "_def.h"), hal_conf_text)
                self.assertIn("FLASH (rx) : ORIGIN = 0x08000000", memory)
                self.assertNotIn("{{", makefile + main_h + hal_conf_text + memory)
                self.assertTrue(is_template_only_project(project))

    def test_template_marker_tracks_model_modification(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sdk, catalog_path = _fake_f103_sdk_and_catalog(root)
            project = root / "project"
            project.mkdir()
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=sdk,
                output_dir=root / "out",
                st_catalog_path=catalog_path,
            )
            apply_project_template(config, project)
            changed = project / "Src" / "driver_api.c"

            mark_project_template_modified(project, round_index=0, files=[changed])

            self.assertFalse(is_template_only_project(project))
            marker = read_project_template_marker(project)
            self.assertTrue(marker["model_modified"])
            self.assertIn("Src/driver_api.c", marker["modified_files"])

    def test_pipeline_does_not_reuse_template_only_project(self):
        from embedded_driver_pipeline.pipeline import _generated_project

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sdk, catalog_path = _fake_f103_sdk_and_catalog(root)
            output_dir = root / "out"
            project = output_dir / "stm32_project"
            project.mkdir(parents=True)
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=sdk,
                output_dir=output_dir,
                st_catalog_path=catalog_path,
            )
            apply_project_template(config, project)

            self.assertIsNone(_generated_project(config, output_dir))

            mark_project_template_modified(project, round_index=0, files=[project / "Src" / "driver_api.c"])
            self.assertIsNotNone(_generated_project(config, output_dir))

    def test_postprocess_keeps_template_memory_linker(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Linker").mkdir()
            (root / "Linker" / "memory.ld").write_text("MEMORY {}\n", encoding="utf-8")
            (root / "Linker" / "STM32F103XB_FLASH.ld").write_text("vendor linker\n", encoding="utf-8")
            (root / "Makefile").write_text(
                "SDK_BASE = ThirdParty/STM32Cube\nLD_SCRIPT = Linker/memory.ld\nSRC = Src/main.c\n",
                encoding="utf-8",
            )

            postprocess_generated_project(root)

            makefile = (root / "Makefile").read_text(encoding="utf-8")
            self.assertIn("LD_SCRIPT = Linker/memory.ld", makefile)

    def test_materialize_stm32_sdk_copies_local_hal_subset(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sdk = root / "STM32CubeF1"
            (sdk / "Drivers" / "CMSIS" / "Include").mkdir(parents=True)
            (sdk / "Drivers" / "CMSIS" / "Include" / "core_cm3.h").write_text("cmsis", encoding="utf-8")
            device = sdk / "Drivers" / "CMSIS" / "Device" / "ST" / "STM32F1xx"
            (device / "Include").mkdir(parents=True)
            (device / "Include" / "stm32f1xx.h").write_text("device", encoding="utf-8")
            (device / "Source" / "Templates" / "gcc").mkdir(parents=True)
            (device / "Source" / "Templates" / "system_stm32f1xx.c").write_text("system", encoding="utf-8")
            (device / "Source" / "Templates" / "gcc" / "startup_stm32f103xb.s").write_text("startup", encoding="utf-8")
            (device / "Source" / "Templates" / "gcc" / "STM32F103XB_FLASH.ld").write_text("linker", encoding="utf-8")
            hal = sdk / "Drivers" / "STM32F1xx_HAL_Driver"
            (hal / "Inc").mkdir(parents=True)
            (hal / "Inc" / "stm32f1xx_hal.h").write_text("hal header", encoding="utf-8")
            (hal / "Src").mkdir(parents=True)
            (hal / "Src" / "stm32f1xx_hal_gpio.c").write_text("hal gpio", encoding="utf-8")
            project = root / "project"
            project.mkdir()
            (project / "Makefile").write_text(
                "SDK_BASE = /old/STM32CubeF1\nLD_SCRIPT = old.ld\nSRC = Src/main.c\n",
                encoding="utf-8",
            )

            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=sdk,
                output_dir=root / "out",
            )
            written = materialize_stm32_sdk(config, project)
            postprocess_generated_project(project)

            makefile = (project / "Makefile").read_text(encoding="utf-8")
            self.assertTrue((project / "ThirdParty" / "STM32Cube" / "Drivers" / "CMSIS" / "Include" / "core_cm3.h").exists())
            self.assertTrue((project / "ThirdParty" / "STM32Cube" / "Drivers" / "STM32F1xx_HAL_Driver" / "Src" / "stm32f1xx_hal_gpio.c").exists())
            self.assertTrue((project / "SDK_COPY_MANIFEST.json").exists())
            self.assertTrue(written)
            self.assertIn("SDK_BASE = ThirdParty/STM32Cube", makefile)

    def test_initial_generation_uses_plan_and_file_batches(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sdk, catalog_path = _fake_f103_sdk_and_catalog(root)
            hardware = root / "hardware.md"
            pin_map = root / "pin_map.json"
            sdk_manifest = root / "sdk_manifest.json"
            sdk_api_index = root / "sdk_api_index.json"
            hardware.write_text("LED 在 PA1，低电平点亮。", encoding="utf-8")
            pin_map.write_text('{"pin_roles":{"PA1":[{"signal":"LED"}]}}', encoding="utf-8")
            sdk_manifest.write_text("{}", encoding="utf-8")
            sdk_api_index.write_text("{}", encoding="utf-8")
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=sdk,
                output_dir=root / "out",
                st_catalog_path=catalog_path,
                module_docs=(root / "requirements.md",),
                code_agent=CodeAgentConfig(backend="deepseek"),
            )
            config.module_docs[0].write_text("按键控制 LED。", encoding="utf-8")
            payloads = []
            responses = [
                "计划：先配置板级引脚，再实现 Driver API。",
                "审查：未发现阻塞问题。后续必须遵守 PA1 低电平点亮。",
                "```file: Inc/board_config.h\n#define BOARD_HAS_STATUS_LED 1\n```",
                "```file: Inc/driver_api.h\nvoid Driver_Init(void);\nvoid Driver_Tick(void);\n```",
                "```file: Src/driver_api.c\n#include \"driver_api.h\"\nvoid Driver_Init(void){}\nvoid Driver_Tick(void){}\n```",
                "```file: Src/main.c\nint main(void){while(1){}}\n```",
                "```file: README.md\n# demo\n\n模块里程碑生成。\n```",
            ]

            class FakeClient:
                def __init__(self, *args, **kwargs):
                    pass

                def chat_completions(self, payload, input_files=None, on_stream_delta=None):
                    payloads.append(payload)
                    content = responses.pop(0)
                    return ChatResponse(
                        model=payload["model"],
                        content=content,
                        raw={"choices": [{"message": {"content": content}, "finish_reason": "stop"}], "usage": {}},
                        elapsed_seconds=0.1,
                    )

            with patch("embedded_driver_pipeline.generator.OpenAICompatibleClient", FakeClient):
                result = generate_driver_project(
                    config,
                    root / "out",
                    hardware,
                    pin_map,
                    sdk_manifest,
                    sdk_api_index,
                )

            self.assertEqual(len(payloads), 5)
            self.assertIn("本轮只做计划", payloads[0]["messages"][1]["content"])
            self.assertEqual(payloads[0]["thinking"], {"type": "disabled"})
            self.assertIsNone(payloads[0]["reasoning_effort"])
            self.assertIn("待审查的工程生成计划", payloads[1]["messages"][1]["content"])
            self.assertEqual(payloads[1]["thinking"], {"type": "enabled"})
            self.assertEqual(payloads[0]["max_tokens"], 32000)
            self.assertEqual(payloads[1]["max_tokens"], 32000)
            self.assertIn("第 1/3 个模块", payloads[2]["messages"][2]["content"])
            self.assertIn("第 3/3 个模块", payloads[-1]["messages"][2]["content"])
            self.assertIn("本模块串口验收日志", payloads[2]["messages"][2]["content"])
            self.assertIn("计划审查结论", payloads[2]["messages"][1]["content"])
            self.assertIn("串口调试代码契约", payloads[0]["messages"][1]["content"])
            self.assertIn("Inc/debug_log.h", payloads[2]["messages"][1]["content"])
            self.assertIn("Src/debug_log.c", payloads[2]["messages"][1]["content"])
            self.assertIn("具体业务代码由需求文档和用户对话决定", payloads[2]["messages"][0]["content"])
            self.assertTrue((result.project_dir / "Inc" / "board_config.h").exists())
            self.assertTrue(model_output_path(root / "out", "deepseek_plan_round_0.md").exists())
            self.assertTrue(model_output_path(root / "out", "deepseek_plan_review_round_0.md").exists())
            self.assertIn("DeepSeek 模块里程碑生成记录", result.response_path.read_text(encoding="utf-8"))
            self.assertTrue((root / "out" / "module_debug" / "board_support" / "events.jsonl").exists())

    def test_deepseek_payload_requires_chinese_visible_reasoning(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project_dir = root / "stm32_project"
            project_dir.mkdir()
            hardware = root / "hardware.md"
            pin_map = root / "pin_map.json"
            sdk_manifest = root / "sdk_manifest.json"
            sdk_api_index = root / "sdk_api_index.json"
            for path in (hardware, pin_map, sdk_manifest, sdk_api_index):
                path.write_text("{}", encoding="utf-8")
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=root / "sdk",
                output_dir=root / "out",
            )

            payload = _deepseek_payload(
                config,
                project_dir,
                hardware,
                pin_map,
                sdk_manifest,
                sdk_api_index,
                None,
                0,
            )

        prompt = "\n".join(message["content"] for message in payload["messages"])
        self.assertIn("reasoning_content", prompt)
        self.assertIn("避免输出", prompt)
        self.assertIn("The user wants", prompt)

    def test_repair_payload_uses_focused_small_fix_context(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project_dir = root / "stm32_project"
            (project_dir / "Src").mkdir(parents=True)
            (project_dir / "Inc").mkdir()
            (project_dir / "Makefile").write_text("SRC = Src/app_controller.c\n", encoding="utf-8")
            (project_dir / "Src" / "app_controller.c").write_text("static void EspEventCallback(void){}\n", encoding="utf-8")
            (project_dir / "Inc" / "app_controller.h").write_text("#pragma once\n", encoding="utf-8")
            (project_dir / "Src" / "unrelated.c").write_text("int unrelated(void){return 0;}\n", encoding="utf-8")
            hardware = root / "hardware.md"
            pin_map = root / "pin_map.json"
            sdk_manifest = root / "sdk_manifest.json"
            sdk_api_index = root / "sdk_api_index.json"
            for path in (hardware, pin_map, sdk_manifest, sdk_api_index):
                path.write_text("{}", encoding="utf-8")
            repair_context = root / "repair_context.json"
            repair_context.write_text(
                '{"reports":[{"stderr":"Src/app_controller.c:45:13: error: EspEventCallback redeclared"}]}',
                encoding="utf-8",
            )
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=root / "sdk",
                output_dir=root / "out",
            )

            payload = _deepseek_payload(
                config,
                project_dir,
                hardware,
                pin_map,
                sdk_manifest,
                sdk_api_index,
                repair_context,
                1,
            )
            content = payload["messages"][1]["content"]

            self.assertIn("只做小范围编译/链接/串口运行修复", content)
            self.assertIn("reports/focus_files/read_strategy", content)
            self.assertIn("如果仍不确定或准备修改，再用 read_file/search_code", content)
            self.assertIn("apply_patch 做最小修复", content)
            self.assertIn("Src/app_controller.c", content)
            self.assertNotIn("Src/unrelated.c", content)
            self.assertIn("apply_patch 做最小修改", payload["messages"][0]["content"])
            self.assertIn("严禁重新生成整个工程", payload["messages"][0]["content"])

    def test_generation_tool_loop_applies_patch(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sdk, catalog_path = _fake_f103_sdk_and_catalog(root)
            hardware = root / "hardware.md"
            pin_map = root / "pin_map.json"
            sdk_manifest = root / "sdk_manifest.json"
            sdk_api_index = root / "sdk_api_index.json"
            hardware.write_text("LED 在 PA1，低电平点亮。", encoding="utf-8")
            pin_map.write_text('{"pin_roles":{"PA1":[{"signal":"LED"}]}}', encoding="utf-8")
            sdk_manifest.write_text("{}", encoding="utf-8")
            sdk_api_index.write_text("{}", encoding="utf-8")
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=sdk,
                output_dir=root / "out",
                st_catalog_path=catalog_path,
                code_agent=CodeAgentConfig(backend="deepseek"),
            )
            patch_text = """diff --git a/Inc/board_config.h b/Inc/board_config.h
--- a/Inc/board_config.h
+++ b/Inc/board_config.h
@@ -7,7 +7,7 @@
 #define BOARD_TARGET_PACKAGE "LQFP48"

 /* 默认模板不假设任何板载 LED；原理图确认后再把该开关置为 1。 */
-#define BOARD_HAS_STATUS_LED 0
+#define BOARD_HAS_STATUS_LED 1
 #define BOARD_STATUS_LED_GPIO_PORT GPIOC
 #define BOARD_STATUS_LED_PIN GPIO_PIN_13
 #define BOARD_STATUS_LED_ACTIVE_LOW 1
"""

            def raw_response(content, *, tool_call=False):
                message = {"role": "assistant", "content": content}
                finish_reason = "stop"
                if tool_call:
                    finish_reason = "tool_calls"
                    message["tool_calls"] = [
                        {
                            "id": "call-1",
                            "type": "function",
                            "function": {
                                "name": "apply_patch",
                                "arguments": __import__("json").dumps({"patch": patch_text}),
                            },
                        }
                    ]
                return {"choices": [{"message": message, "finish_reason": finish_reason}], "usage": {}}

            responses = [
                ("计划：用工具小步修改。", False),
                ("审查：可以执行。", False),
                ("需要开启 LED 宏。", True),
                ("本批已用 patch 开启 LED。", False),
                ("本批无需修改。", False),
                ("本批无需修改。", False),
                ("本批无需修改。", False),
                ("本批无需修改。", False),
            ]

            class FakeClient:
                def __init__(self, *args, **kwargs):
                    pass

                def chat_completions(self, payload, input_files=None, on_stream_delta=None):
                    content, tool_call = responses.pop(0)
                    return ChatResponse(
                        model=payload["model"],
                        content=content,
                        raw=raw_response(content, tool_call=tool_call),
                        elapsed_seconds=0.1,
                    )

            events = []
            with patch("embedded_driver_pipeline.generator.OpenAICompatibleClient", FakeClient):
                result = generate_driver_project(
                    config,
                    root / "out",
                    hardware,
                    pin_map,
                    sdk_manifest,
                    sdk_api_index,
                    on_event=lambda event, payload: events.append((event, payload)),
                )

            self.assertIn("#define BOARD_HAS_STATUS_LED 1", (result.project_dir / "Inc" / "board_config.h").read_text(encoding="utf-8"))
            self.assertTrue(any(event == "local_tool_done" and payload.get("tool") == "apply_patch" for event, payload in events))
            write_events = model_write_events_path(root / "out").read_text(encoding="utf-8")
            self.assertIn("patch_apply", write_events)

    def test_opencode_backend_uses_stable_prompt_and_context_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sdk, catalog_path = _fake_f103_sdk_and_catalog(root)
            hardware = root / "hardware.md"
            pin_map = root / "pin_map.json"
            sdk_manifest = root / "sdk_manifest.json"
            sdk_api_index = root / "sdk_api_index.json"
            hardware.write_text("CH340 调试串口连接 USART1 PA9 PA10。", encoding="utf-8")
            pin_map.write_text('{"pin_roles":{"PA9":[{"signal":"USART1_TX"}]}}', encoding="utf-8")
            sdk_manifest.write_text("{}", encoding="utf-8")
            sdk_api_index.write_text("{}", encoding="utf-8")
            fake = root / "fake_opencode.sh"
            fake.write_text(
                """#!/usr/bin/env bash
set -euo pipefail
cat > .prompt_seen
printf 'int main(void){return 0;}\\n' > Src/main.c
echo '{"type":"text","part":{"text":"OpenCode 完成当前模块"}}'
""",
                encoding="utf-8",
            )
            fake.chmod(fake.stat().st_mode | 0o111)
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=sdk,
                output_dir=root / "out",
                st_catalog_path=catalog_path,
                code_agent=CodeAgentConfig(
                    backend="opencode",
                    command=str(fake),
                    variant="single",
                    timeout_seconds=5,
                    dangerously_skip_permissions=False,
                ),
            )

            result = generate_driver_project(config, root / "out", hardware, pin_map, sdk_manifest, sdk_api_index)

            prompt = (result.project_dir / ".prompt_seen").read_text(encoding="utf-8")
            self.assertIn(".embedded_agent_codegen/context/task.md", prompt)
            self.assertNotIn("CH340", prompt)
            self.assertIn(
                "CH340",
                (result.project_dir / ".embedded_agent_codegen" / "context" / "hardware_knowledge.md").read_text(
                    encoding="utf-8"
                ),
            )
            self.assertTrue((result.project_dir / "AGENTS.md").exists())
            self.assertTrue((result.project_dir / "opencode.json").exists())
            guide_path = result.project_dir / ".embedded_agent_codegen" / "context" / "stm32_development_guide.md"
            self.assertTrue(guide_path.exists())
            self.assertIn("STM32 通用开发指南", guide_path.read_text(encoding="utf-8"))
            skill_dir = result.project_dir / ".embedded_agent_codegen" / "context" / "codegen_skills"
            self.assertTrue((skill_dir / "index.md").exists())
            self.assertTrue((skill_dir / "embedded_c.md").exists())
            self.assertTrue((skill_dir / "arm_cortex_m_cmsis.md").exists())
            self.assertTrue((skill_dir / "stm32_hal_ll_cube.md").exists())
            self.assertIn("代码生成安全技能索引", (skill_dir / "index.md").read_text(encoding="utf-8"))
            self.assertTrue((root / "out" / "agent_context" / "agent_context_contract.md").exists())
            self.assertTrue((root / "out" / "agent_context" / "README.md").exists())
            self.assertTrue((root / "out" / "agent_context" / "codegen_skills" / "embedded_c.md").exists())
            manifest = (result.project_dir / ".embedded_agent_codegen" / "context" / "manifest.json").read_text(encoding="utf-8")
            self.assertIn("stm32_development_guide", manifest)
            self.assertIn("agent_context_contract", manifest)
            self.assertIn("codegen_skills", manifest)
            self.assertTrue(model_output_path(root / "out", "opencode_response_round_0.md").exists())
            self.assertIn("OpenCode 开源智能体工程生成记录", result.response_path.read_text(encoding="utf-8"))

    def test_opencode_uses_single_agent_by_default_and_milestones_only_when_requested(self):
        config = ProjectConfig(
            project_name="demo",
            schematic_files=(),
            target_vendor="STMicroelectronics",
            target_chip="STM32F103C8T6",
            target_package="LQFP48",
            sdk_path=Path("/tmp/sdk"),
            output_dir=Path("/tmp/out"),
            code_agent=CodeAgentConfig(backend="opencode"),
        )

        self.assertFalse(_opencode_use_module_milestones(config))
        self.assertFalse(
            _opencode_use_module_milestones(
                ProjectConfig(
                    project_name="demo",
                    schematic_files=(),
                    target_vendor="STMicroelectronics",
                    target_chip="STM32F103C8T6",
                    target_package="LQFP48",
                    sdk_path=Path("/tmp/sdk"),
                    output_dir=Path("/tmp/out"),
                    code_agent=CodeAgentConfig(backend="opencode", variant="single"),
                )
            )
        )
        self.assertTrue(
            _opencode_use_module_milestones(
                ProjectConfig(
                    project_name="demo",
                    schematic_files=(),
                    target_vendor="STMicroelectronics",
                    target_chip="STM32F103C8T6",
                    target_package="LQFP48",
                    sdk_path=Path("/tmp/sdk"),
                    output_dir=Path("/tmp/out"),
                    code_agent=CodeAgentConfig(backend="opencode", variant="milestone"),
                )
            )
        )

    def test_opencode_module_task_uses_state_and_generic_structure(self):
        config = ProjectConfig(
            project_name="demo",
            schematic_files=(),
            target_vendor="STMicroelectronics",
            target_chip="STM32F103C8T6",
            target_package="LQFP48",
            sdk_path=Path("/tmp/sdk"),
            output_dir=Path("/tmp/out"),
            code_agent=CodeAgentConfig(backend="opencode"),
        )
        batch = GenerationBatch(
            name="led_gpio",
            title="LED GPIO 模块",
            file_targets=("Inc/board_config.h", "Src/main.c"),
            instruction="只实现 LED GPIO。",
        )

        task = _opencode_module_task(config, Path("/tmp/project"), batch, 2, 4)

        self.assertIn(".embedded_agent_codegen/state/project_state.json", task)
        self.assertIn(".embedded_agent_codegen/context/project_metadata.json", task)
        self.assertIn(".embedded_agent_codegen/context/requirements.md", task)
        self.assertIn(".embedded_agent_codegen/context/platform_development_guide.md", task)
        self.assertIn("不得覆盖 `requirements.md`", task)
        self.assertIn("流水线会在所有模块结束后统一运行构建命令", task)
        self.assertIn("Inc/modules/<module>.h", task)
        self.assertIn("Src/modules/<module>.c", task)
        self.assertIn("Inc/main.h", task)
        self.assertIn("生成文件树", task)
        self.assertIn("具体生成哪些业务模块、文件名和接口，必须来自", task)
        self.assertIn("需求相关 `[STATE]`", task)
        self.assertIn("中文注释", task)
        self.assertIn("HAL_Delay", task)
        self.assertNotIn("必须运行构建命令", task)
        self.assertNotIn("STM32F103C8T6", task)

    def test_opencode_repair_task_is_focused_and_actionable(self):
        config = ProjectConfig(
            project_name="demo",
            schematic_files=(),
            target_vendor="STMicroelectronics",
            target_chip="STM32F103C8T6",
            target_package="LQFP48",
            sdk_path=Path("/tmp/sdk"),
            output_dir=Path("/tmp/out"),
            code_agent=CodeAgentConfig(backend="opencode"),
        )

        task = _opencode_repair_or_single_task(
            config,
            Path("/tmp/project"),
            Path("/tmp/hardware.md"),
            Path("/tmp/pin_map.json"),
            Path("/tmp/sdk_manifest.json"),
            Path("/tmp/sdk_api_index.json"),
            Path("/tmp/repair_context.json"),
            3,
        )

        self.assertIn(".embedded_agent_codegen/context/repair_context.json", task)
        self.assertIn(".embedded_agent_codegen/state/project_state.json", task)
        self.assertIn("本轮最多读取 8 个项目文件", task)
        self.assertIn("必须调用 edit/patch 做最小修改", task)
        self.assertIn("字节流状态机", task)
        self.assertIn("按声明长度提取 payload", task)
        self.assertNotIn("模块资料目录", task)

    def test_module_milestones_are_generic_and_requirements_driven(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            hardware = root / "hardware.md"
            pin_map = root / "pin_map.json"
            hardware.write_text("ESP8266 连接 USART2。", encoding="utf-8")
            pin_map.write_text("{}", encoding="utf-8")
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=Path("/tmp/sdk"),
                output_dir=Path("/tmp/out"),
                code_agent=CodeAgentConfig(backend="opencode"),
            )

            milestones = _module_milestones_for_project(config, hardware, pin_map)

        names = [batch.name for batch in milestones]
        self.assertEqual(names, ["board_support", "requirements_modules", "project_docs"])
        self.assertEqual([item["name"] for item in _generation_contract()["milestones"]], names)
        self.assertIn("[STATE]", milestones[0].required_logs)
        requirements = next(batch for batch in milestones if batch.name == "requirements_modules")
        self.assertIn("requirements.md", requirements.instruction)
        self.assertIn("业务状态机", requirements.instruction)
        self.assertIn("Inc/modules/<module>.h", requirements.file_targets)
        self.assertIn("Src/modules/<module>.c", requirements.file_targets)
        self.assertNotIn("esp8266", "\n".join(batch.instruction.lower() for batch in milestones))

    def test_module_milestone_repairs_same_module_before_continuing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sdk, catalog_path = _fake_f103_sdk_and_catalog(root)
            hardware = root / "hardware.md"
            pin_map = root / "pin_map.json"
            sdk_manifest = root / "sdk_manifest.json"
            sdk_api_index = root / "sdk_api_index.json"
            hardware.write_text("CH340 调试串口连接 USART1 PA9 PA10。", encoding="utf-8")
            pin_map.write_text("{}", encoding="utf-8")
            sdk_manifest.write_text("{}", encoding="utf-8")
            sdk_api_index.write_text("{}", encoding="utf-8")
            config = ProjectConfig(
                project_name="demo",
                schematic_files=(),
                target_vendor="STMicroelectronics",
                target_chip="STM32F103C8T6",
                target_package="LQFP48",
                sdk_path=sdk,
                output_dir=root / "out",
                st_catalog_path=catalog_path,
                code_agent=CodeAgentConfig(backend="deepseek"),
                module_milestone_debug=True,
            )
            responses = [
                "计划：先做板级支撑。",
                "审查：可以执行。",
                "本模块未完成，建议下一轮继续。",
                "已补齐板级支撑代码并通过 build_project。",
                "需求模块完成。",
                "业务集成完成。",
                "文档完成。",
            ]
            payloads = []

            class FakeClient:
                def __init__(self, *args, **kwargs):
                    pass

                def chat_completions(self, payload, input_files=None, on_stream_delta=None):
                    payloads.append(payload)
                    content = responses.pop(0)
                    return ChatResponse(
                        model=payload["model"],
                        content=content,
                        raw={"choices": [{"message": {"content": content}, "finish_reason": "stop"}], "usage": {}},
                        elapsed_seconds=0.1,
                    )

            verifications = [
                SimpleNamespace(passed=False, failed_step="static_quality", reports=(), details={}),
                SimpleNamespace(passed=True, failed_step="", reports=(), details={}),
                SimpleNamespace(passed=True, failed_step="", reports=(), details={}),
                SimpleNamespace(passed=True, failed_step="", reports=(), details={}),
                SimpleNamespace(passed=True, failed_step="", reports=(), details={}),
                SimpleNamespace(passed=True, failed_step="", reports=(), details={}),
                SimpleNamespace(passed=True, failed_step="", reports=(), details={}),
            ]
            events = []
            with patch("embedded_driver_pipeline.generator.OpenAICompatibleClient", FakeClient), patch(
                "embedded_driver_pipeline.generator._verify_module_milestone",
                side_effect=verifications,
            ):
                result = generate_driver_project(
                    config,
                    root / "out",
                    hardware,
                    pin_map,
                    sdk_manifest,
                    sdk_api_index,
                    on_event=lambda event, payload: events.append((event, payload)),
                )

            self.assertIn("当前处于模块里程碑修复", payloads[3]["messages"][1]["content"])
            self.assertIn("不能进入后续模块", payloads[3]["messages"][1]["content"])
            self.assertTrue((root / "out" / "module_debug" / "board_support" / "repair_context_attempt_1.json").exists())
            self.assertTrue(model_output_path(root / "out", "deepseek_response_round_0_batch_01_board_support_repair_01.md").exists())
            self.assertTrue((root / "out" / "experience" / "experience_log.jsonl").exists())
            self.assertTrue(any(event == "module_milestone_repair_needed" for event, _payload in events))
            self.assertTrue(any(event == "experience_recorded" for event, _payload in events))
            self.assertIn("板级支撑与日志骨架 修复 1", result.response_path.read_text(encoding="utf-8"))


def _fake_f103_sdk_and_catalog(root: Path) -> tuple[Path, Path]:
    sdk = root / "STM32CubeF1"
    (sdk / "Drivers" / "CMSIS" / "Include").mkdir(parents=True)
    (sdk / "Drivers" / "CMSIS" / "Include" / "core_cm3.h").write_text("cmsis", encoding="utf-8")
    device = sdk / "Drivers" / "CMSIS" / "Device" / "ST" / "STM32F1xx"
    (device / "Include").mkdir(parents=True)
    (device / "Include" / "stm32f103xb.h").write_text("", encoding="utf-8")
    (device / "Include" / "stm32f1xx.h").write_text(
        """
#if defined(STM32F103xB)
#endif
/* #define STM32F103xB */ /*!< STM32F103C8 and STM32F103CB */
""",
        encoding="utf-8",
    )
    (device / "Source" / "Templates" / "gcc" / "linker").mkdir(parents=True)
    (device / "Source" / "Templates" / "gcc" / "startup_stm32f103xb.s").write_text("startup", encoding="utf-8")
    (device / "Source" / "Templates" / "gcc" / "linker" / "STM32F103XB_FLASH.ld").write_text("linker", encoding="utf-8")
    hal = sdk / "Drivers" / "STM32F1xx_HAL_Driver"
    (hal / "Inc").mkdir(parents=True)
    (hal / "Inc" / "stm32f1xx_hal.h").write_text("hal header", encoding="utf-8")
    (hal / "Src").mkdir(parents=True)
    (hal / "Src" / "stm32f1xx_hal.c").write_text("hal", encoding="utf-8")

    chip_data = root / "chip-data" / "cmsis-device-f1" / "Include"
    chip_data.mkdir(parents=True)
    (chip_data / "stm32f103xb.h").write_text("", encoding="utf-8")
    (chip_data / "stm32f1xx.h").write_text((device / "Include" / "stm32f1xx.h").read_text(encoding="utf-8"), encoding="utf-8")
    catalog = build_st_catalog(root, root / "chip-data")
    catalog_path = root / "stm32_catalog.json"
    catalog.write(catalog_path)
    return sdk, catalog_path


if __name__ == "__main__":
    unittest.main()
