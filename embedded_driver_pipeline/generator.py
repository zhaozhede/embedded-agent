from __future__ import annotations

import json
import re
import shutil
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import ProjectConfig
from .llm import OpenAICompatibleClient


FILE_BLOCK_RE = re.compile(
    r"^```(?:file|text)?[:=]\s*([^\n]+)\n(.*?)^```",
    re.MULTILINE | re.DOTALL,
)

STM32F1_HAL_SOURCE_ENTRIES = (
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_adc.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_adc_ex.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_cortex.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_dma.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_flash.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_flash_ex.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_gpio.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_gpio_ex.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_i2c.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_pwr.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_rcc.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_rcc_ex.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_spi.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_tim.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_tim_ex.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_uart.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_usart.c",
)


@dataclass(frozen=True)
class GeneratedProject:
    project_dir: Path
    response_path: Path
    files_written: tuple[Path, ...]


def generate_driver_project(
    config: ProjectConfig,
    work_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    repair_context_path: Path | None = None,
    round_index: int = 0,
) -> GeneratedProject:
    client = OpenAICompatibleClient(
        base_url=config.models.deepseek_base_url,
        api_key_env=config.models.deepseek_api_key_env,
        model=config.models.deepseek_model,
        call_log=work_dir / "logs" / "model_calls.jsonl",
        timeout_seconds=config.models.deepseek_timeout_seconds,
    )

    print(f"[generator] editing STM32 project round {round_index} with {config.models.deepseek_model}", flush=True)
    project_dir = generated_project_dir(work_dir)
    if round_index == 0 and project_dir.exists() and not config.reuse_generated_project:
        shutil.rmtree(project_dir)
    project_dir.mkdir(parents=True, exist_ok=True)

    payload = _deepseek_payload(
        config,
        project_dir,
        hardware_knowledge_path,
        pin_map_path,
        sdk_manifest_path,
        sdk_api_index_path,
        repair_context_path,
        round_index,
    )
    input_files = [hardware_knowledge_path, pin_map_path, sdk_manifest_path, sdk_api_index_path]
    input_files.extend(config.module_docs)
    if repair_context_path:
        input_files.append(repair_context_path)
    response = client.chat_completions(payload, input_files=input_files)

    response_path = work_dir / f"deepseek_response_round_{round_index}.md"
    response_path.write_text(response.content, encoding="utf-8")

    files_written = parse_and_write_file_blocks(response.content, project_dir)
    if not files_written:
        (project_dir / "MODEL_RESPONSE.md").write_text(response.content, encoding="utf-8")
    files_written.extend(postprocess_generated_project(project_dir))
    return GeneratedProject(project_dir=project_dir, response_path=response_path, files_written=tuple(files_written))


def generated_project_dir(work_dir: Path) -> Path:
    return work_dir / "stm32_project"


def parse_and_write_file_blocks(text: str, project_dir: Path) -> list[Path]:
    written: list[Path] = []
    for match in FILE_BLOCK_RE.finditer(text):
        raw_path = match.group(1).strip()
        if raw_path.startswith("path="):
            raw_path = raw_path[5:].strip()
        relative = _safe_relative_path(raw_path)
        content = match.group(2)
        target = project_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        written.append(target)
    return written


def postprocess_generated_project(project_dir: Path) -> list[Path]:
    written: list[Path] = []
    written.extend(_ensure_hal_conf(project_dir))
    written.extend(_ensure_linker_script(project_dir))
    written.extend(_ensure_syscalls(project_dir))
    written.extend(_patch_makefile(project_dir))
    written.extend(_ensure_project_git_files(project_dir))
    return written


def _deepseek_payload(
    config: ProjectConfig,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    repair_context_path: Path | None,
    round_index: int,
) -> dict[str, Any]:
    mode_text = """
Current phase:
- Round 0: create a tiny, buildable STM32 HAL foundation first.
- Bring up clock, GPIO, UART and board support in small steps.
- Leave later application modules behind clear APIs if needed, but keep the first build simple and stable.
""".strip()
    if repair_context_path:
        mode_text = f"""
Current phase:
- Round {round_index}: edit the existing local STM32 project in place.
- Read the current project snapshot and build report.
- Return only complete files that must change.
- Keep successful code, fix the exact compiler/linker errors, and avoid replacing the whole project.

Current project snapshot:
{_project_snapshot(project_dir, 70_000)}

Repair context:
{_read_limited(repair_context_path, 30_000)}
""".strip()
    user_content = f"""
Project: {config.project_name}
Target vendor: {config.target_vendor}
Target chip: {config.target_chip}
Target package: {config.target_package}
Local project directory: {project_dir}

Hardware knowledge:
{_read_limited(hardware_knowledge_path, 80_000)}

Pin map:
{_read_limited(pin_map_path, 30_000)}

SDK manifest:
{_read_limited(sdk_manifest_path, 20_000)}

Relevant SDK API subset:
{_build_relevant_sdk_context(pin_map_path, sdk_api_index_path)}

Project requirements and module notes. Treat this as the primary product requirement:
{_module_docs_context(config.module_docs)}

Flash command expected inside Makefile target 'flash':
{config.flash_recipe or "echo configure flash.command in project config"}

Verify command expected inside Makefile target 'verify':
{config.verify_recipe or "echo configure verify.command in project config"}

{mode_text}

Output a standalone STM32 project for the project requirements above. Use file blocks only:
```file: Makefile
...
```
```file: Inc/stm32f1xx_hal_conf.h
...
```
```file: Inc/driver_api.h
...
```
```file: Src/driver_api.c
...
```

The Makefile must provide help, clean, build, flash, and verify targets.
The build target must compile the generated project and finish with zero warnings.
Use the downloaded local STM32Cube HAL/CMSIS library instead of copying vendor driver code into the project.
Implement in small milestones: first a minimal buildable board foundation, then each requested module behind a clear C API.
Write code comments in Chinese.
Implement the requested application behavior first. Do not add unrelated EEPROM/SPI/LED blink smoke-test features unless the user requirement explicitly asks for them.
Use only pin assignments from pin_map/project requirements. Do not substitute common STM32F103 board defaults.
For STM32 HAL projects, include a complete Inc/stm32f1xx_hal_conf.h and avoid Makefile target-name conflicts such as using the same target name for the build command and build directory.
""".strip()
    return {
        "model": config.models.deepseek_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an embedded firmware driver engineer. Generate maintainable C/C++ driver code "
                    "from schematic knowledge and SDK evidence. Prefer official HAL, LL, or SDK APIs. "
                    "You are maintaining a local STM32 project incrementally: inspect the provided current files "
                    "and build errors, then return complete changed files in fenced file blocks only."
                ),
            },
            {"role": "user", "content": user_content},
        ],
        "thinking": {"type": "enabled"},
        "reasoning_effort": config.models.reasoning_effort,
        "max_tokens": config.models.deepseek_max_tokens,
        "stream": config.models.deepseek_stream,
        "stream_options": {"include_usage": True} if config.models.deepseek_stream else None,
    }


def _read_limited(path: Path, limit: int) -> str:
    text = path.read_text(encoding="utf-8", errors="ignore")
    if len(text) <= limit:
        return text
    return text[:limit] + "\n...[truncated]..."


def _module_docs_context(paths: tuple[Path, ...]) -> str:
    if not paths:
        return "(none)"
    sections = []
    remaining = 60_000
    for path in paths:
        if remaining <= 0:
            sections.append("...[module docs truncated]...")
            break
        text = _read_limited(path, min(20_000, remaining))
        remaining -= len(text)
        sections.append(f"## {path.name}\n{text}")
    return "\n\n".join(sections)


def _project_snapshot(project_dir: Path, limit: int) -> str:
    if not project_dir.exists():
        return "(empty project)"
    allowed_names = {"Makefile"}
    allowed_suffixes = {".c", ".h", ".s", ".S", ".ld", ".mk", ".md", ".sh"}
    sections: list[str] = []
    remaining = limit
    for path in sorted(project_dir.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(project_dir)
        if relative.parts and relative.parts[0] in {".git", "build"}:
            continue
        if path.name not in allowed_names and path.suffix not in allowed_suffixes:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        header = f"\n```file: {relative}\n"
        footer = "\n```\n"
        budget = remaining - len(header) - len(footer)
        if budget <= 0:
            sections.append("...[project snapshot truncated]...")
            break
        if len(text) > budget:
            text = text[:budget] + "\n...[truncated]..."
        sections.append(f"{header}{text}{footer}")
        remaining -= len(header) + len(text) + len(footer)
        if remaining <= 0:
            sections.append("...[project snapshot truncated]...")
            break
    return "\n".join(sections) if sections else "(empty project)"


def _ensure_hal_conf(project_dir: Path) -> list[Path]:
    inc_dir = project_dir / "Inc"
    source_paths = list(project_dir.rglob("*.c")) + list(project_dir.rglob("*.h")) + list(project_dir.rglob("Makefile"))
    uses_stm32f1_hal = any("stm32f1xx_hal" in path.read_text(encoding="utf-8", errors="ignore") for path in source_paths)
    if not uses_stm32f1_hal:
        return []
    target = inc_dir / "stm32f1xx_hal_conf.h"
    if target.exists() and _hal_conf_is_complete(target):
        return []
    inc_dir.mkdir(parents=True, exist_ok=True)
    target.write_text(_stm32f1_hal_conf(), encoding="utf-8")
    return [target]


def _hal_conf_is_complete(path: Path) -> bool:
    text = path.read_text(encoding="utf-8", errors="ignore")
    required_tokens = (
        "stm32f1xx_hal_def.h",
        "stm32f1xx_hal_rcc.h",
        "stm32f1xx_hal_gpio.h",
        "stm32f1xx_hal_uart.h",
        "HAL_RCC_MODULE_ENABLED",
        "HAL_GPIO_MODULE_ENABLED",
        "HAL_UART_MODULE_ENABLED",
        "USE_HAL_UART_REGISTER_CALLBACKS",
    )
    return all(token in text for token in required_tokens)


def _patch_makefile(project_dir: Path) -> list[Path]:
    makefile = project_dir / "Makefile"
    if not makefile.exists():
        return []
    text = makefile.read_text(encoding="utf-8", errors="ignore")
    patched = text
    patched = re.sub(r"\|\s*\$\(BUILD_DIR\)(?=\s|$)", "| $(BUILD_DIR)/.dir", patched)
    patched = patched.replace("$(BUILD_DIR):\n\tmkdir -p $@", "$(BUILD_DIR)/.dir:\n\tmkdir -p $(BUILD_DIR)\n\ttouch $@")
    patched = patched.replace("$(BUILD_DIR):\n\t@mkdir -p $@", "$(BUILD_DIR)/.dir:\n\t@mkdir -p $(BUILD_DIR)\n\t@touch $@")
    patched = _patch_link_libraries_after_objects(patched)
    patched = _patch_stm32f1_makefile_sources(project_dir, patched)
    patched = _patch_warning_flags(patched)
    if patched == text:
        return []
    makefile.write_text(patched, encoding="utf-8")
    return [makefile]


def _ensure_linker_script(project_dir: Path) -> list[Path]:
    makefile = project_dir / "Makefile"
    if not makefile.exists():
        return []
    text = makefile.read_text(encoding="utf-8", errors="ignore")
    if "STM32F103" not in text.upper() and "STM32F103" not in _read_project_text(project_dir).upper():
        return []
    linker_dir = project_dir / "Linker"
    linker = linker_dir / "stm32f103c8.ld"
    linker_dir.mkdir(parents=True, exist_ok=True)
    if not linker.exists():
        linker.write_text(_stm32f103c8_linker_script(), encoding="utf-8")

    patched = re.sub(r"^LD_SCRIPT\s*=.*$", "LD_SCRIPT = Linker/stm32f103c8.ld", text, flags=re.MULTILINE)
    if patched != text:
        makefile.write_text(patched, encoding="utf-8")
        return [linker, makefile]
    return [linker]


def _ensure_syscalls(project_dir: Path) -> list[Path]:
    source_paths = list(project_dir.rglob("*.c")) + list(project_dir.rglob("Makefile"))
    text = "\n".join(path.read_text(encoding="utf-8", errors="ignore")[:8000] for path in source_paths)
    if "arm-none-eabi" not in text and "stm32f1xx_hal" not in text:
        return []
    target = project_dir / "Src" / "syscalls.c"
    if target.exists():
        return []
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_syscalls_c(), encoding="utf-8")
    return [target]


def _patch_link_libraries_after_objects(text: str) -> str:
    if "LDLIBS" not in text and "-lc" in text:
        text = re.sub(
            r"^(LDFLAGS\s*=.*?)(\s+-Wl,--start-group\s+-lc\s+-lm(?:\s+-lnosys)?\s+-Wl,--end-group)(.*)$",
            r"\1\3\nLDLIBS   = -Wl,--start-group -lc -lm -lnosys -Wl,--end-group",
            text,
            flags=re.MULTILINE,
        )
    text = re.sub(
        r"^(\s*\$\(CC\)\s+\$\(LDFLAGS\)\s+-T\$\(LD_SCRIPT\)\s+-o\s+\$@\s+\$\(OBJS\))(?!\s+\$\(LDLIBS\))\s*$",
        r"\1 $(LDLIBS)",
        text,
        flags=re.MULTILINE,
    )
    return text


def _patch_stm32f1_makefile_sources(project_dir: Path, text: str) -> str:
    uses_stm32f1 = "stm32f1xx_hal" in text or "STM32CubeF1" in text or "stm32f1xx_hal" in _read_project_text(project_dir)
    if not uses_stm32f1:
        return text
    patched = text
    if (project_dir / "Src" / "syscalls.c").exists():
        patched = _append_make_variable_entries(patched, ("PROJECT_SRC", "SRC", "SRCS", "SOURCES", "C_SOURCES"), ("Src/syscalls.c",))
    if "SDK_BASE" in patched and ("STM32CubeF1" in patched or "STM32F1xx_HAL_Driver" in patched):
        patched = _append_make_variable_entries(patched, ("HAL_SRC", "SRC", "SRCS", "SOURCES", "C_SOURCES"), STM32F1_HAL_SOURCE_ENTRIES)
    return patched


def _append_make_variable_entries(text: str, variable_names: tuple[str, ...], entries: tuple[str, ...]) -> str:
    missing = [entry for entry in entries if entry not in text]
    if not missing:
        return text
    for variable in variable_names:
        patched = _append_make_variable_block(text, variable, tuple(missing))
        if patched != text:
            return patched
    return text


def _append_make_variable_block(text: str, variable: str, entries: tuple[str, ...]) -> str:
    lines = text.splitlines()
    assign_re = re.compile(rf"^{re.escape(variable)}\s*(?:[:+?]?=)")
    for index, line in enumerate(lines):
        if not assign_re.match(line):
            continue
        end = index
        while end + 1 < len(lines) and lines[end].rstrip().endswith("\\"):
            end += 1
        if not lines[end].rstrip().endswith("\\"):
            lines[end] = lines[end].rstrip() + " \\"
        insert_lines = []
        for entry_index, entry in enumerate(entries):
            suffix = " \\" if entry_index < len(entries) - 1 else ""
            insert_lines.append(f"    {entry}{suffix}")
        lines[end + 1 : end + 1] = insert_lines
        suffix = "\n" if text.endswith("\n") else ""
        return "\n".join(lines) + suffix
    return text


def _patch_warning_flags(text: str) -> str:
    patched = re.sub(r"(?<!no-)-Wundef\b", "-Wno-undef", text)
    if "-Wno-discarded-qualifiers" not in patched:
        patched = patched.replace("-Wno-pointer-sign", "-Wno-pointer-sign -Wno-discarded-qualifiers")
    return patched


def _ensure_project_git_files(project_dir: Path) -> list[Path]:
    written: list[Path] = []
    gitignore = project_dir / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("build/\n*.elf\n*.bin\n*.hex\n*.map\n*.lst\n*.o\n", encoding="utf-8")
        written.append(gitignore)

    script = project_dir / "scripts" / "project_git.sh"
    script.parent.mkdir(parents=True, exist_ok=True)
    content = _project_git_script()
    if not script.exists() or script.read_text(encoding="utf-8", errors="ignore") != content:
        script.write_text(content, encoding="utf-8")
        script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        written.append(script)
    return written


def _project_git_script() -> str:
    return """#!/usr/bin/env sh
set -eu

# 这个脚本只管理当前生成的 STM32 工程仓库。
# 流水线会在构建、烧录、验证等里程碑调用同样的 git 操作。
cd "$(dirname "$0")/.."

cmd="${1:-status}"

ensure_repo() {
    if [ ! -d .git ]; then
        git init
    fi
    git config user.name "embedded-agent"
    git config user.email "embedded-agent@local"
}

case "$cmd" in
    init)
        ensure_repo
        ;;
    commit)
        ensure_repo
        msg="${2:-工程里程碑}"
        git add .
        if git diff --cached --quiet; then
            echo "没有需要提交的改动"
        else
            git commit -m "$msg"
        fi
        ;;
    branch)
        ensure_repo
        branch="${2:?需要分支名}"
        git checkout -B "$branch"
        ;;
    status)
        ensure_repo
        git status --short --branch
        ;;
    log)
        ensure_repo
        git log --oneline --decorate -12
        ;;
    *)
        echo "用法: $0 init|commit <消息>|branch <分支>|status|log" >&2
        exit 2
        ;;
esac
"""


def _read_project_text(project_dir: Path) -> str:
    parts = []
    for path in list(project_dir.glob("*.md")) + list((project_dir / "Inc").glob("*.h")) + list((project_dir / "Src").glob("*.c")):
        parts.append(path.read_text(encoding="utf-8", errors="ignore")[:4000])
    return "\n".join(parts)


def _stm32f1_hal_conf() -> str:
    return """#ifndef __STM32F1xx_HAL_CONF_H
#define __STM32F1xx_HAL_CONF_H

#define HAL_MODULE_ENABLED
#define HAL_ADC_MODULE_ENABLED
#define HAL_CORTEX_MODULE_ENABLED
#define HAL_DMA_MODULE_ENABLED
#define HAL_FLASH_MODULE_ENABLED
#define HAL_GPIO_MODULE_ENABLED
#define HAL_I2C_MODULE_ENABLED
#define HAL_PWR_MODULE_ENABLED
#define HAL_RCC_MODULE_ENABLED
#define HAL_SPI_MODULE_ENABLED
#define HAL_TIM_MODULE_ENABLED
#define HAL_UART_MODULE_ENABLED

#define HSE_VALUE               8000000U
#define HSE_STARTUP_TIMEOUT     100U
#define HSI_VALUE               8000000U
#define LSE_VALUE               32768U
#define LSE_STARTUP_TIMEOUT     5000U
#define LSI_VALUE               40000U
#define VDD_VALUE               3300U
#define TICK_INT_PRIORITY       0U
#define USE_RTOS                0U
#define PREFETCH_ENABLE         1U
#define USE_HAL_ADC_REGISTER_CALLBACKS    0U
#define USE_HAL_I2C_REGISTER_CALLBACKS    0U
#define USE_HAL_SPI_REGISTER_CALLBACKS    0U
#define USE_HAL_TIM_REGISTER_CALLBACKS    0U
#define USE_HAL_UART_REGISTER_CALLBACKS   0U
#define USE_HAL_USART_REGISTER_CALLBACKS  0U
#define USE_SPI_CRC                       1U

#include "stm32f1xx_hal_def.h"

#ifdef HAL_RCC_MODULE_ENABLED
#include "stm32f1xx_hal_rcc.h"
#endif
#ifdef HAL_GPIO_MODULE_ENABLED
#include "stm32f1xx_hal_gpio.h"
#endif
#ifdef HAL_DMA_MODULE_ENABLED
#include "stm32f1xx_hal_dma.h"
#endif
#ifdef HAL_CORTEX_MODULE_ENABLED
#include "stm32f1xx_hal_cortex.h"
#endif
#ifdef HAL_ADC_MODULE_ENABLED
#include "stm32f1xx_hal_adc.h"
#endif
#ifdef HAL_FLASH_MODULE_ENABLED
#include "stm32f1xx_hal_flash.h"
#endif
#ifdef HAL_I2C_MODULE_ENABLED
#include "stm32f1xx_hal_i2c.h"
#endif
#ifdef HAL_PWR_MODULE_ENABLED
#include "stm32f1xx_hal_pwr.h"
#endif
#ifdef HAL_SPI_MODULE_ENABLED
#include "stm32f1xx_hal_spi.h"
#endif
#ifdef HAL_TIM_MODULE_ENABLED
#include "stm32f1xx_hal_tim.h"
#endif
#ifdef HAL_UART_MODULE_ENABLED
#include "stm32f1xx_hal_uart.h"
#endif

#define assert_param(expr) ((void)0U)

#endif
"""


def _stm32f103c8_linker_script() -> str:
    return """ENTRY(Reset_Handler)

_estack = ORIGIN(RAM) + LENGTH(RAM);
_Min_Heap_Size = 0x200;
_Min_Stack_Size = 0x400;

MEMORY
{
  RAM (xrw)  : ORIGIN = 0x20000000, LENGTH = 20K
  FLASH (rx) : ORIGIN = 0x08000000, LENGTH = 64K
}

SECTIONS
{
  .isr_vector :
  {
    . = ALIGN(4);
    KEEP(*(.isr_vector))
    . = ALIGN(4);
  } >FLASH

  .text :
  {
    . = ALIGN(4);
    *(.text)
    *(.text*)
    *(.glue_7)
    *(.glue_7t)
    *(.eh_frame)
    KEEP(*(.init))
    KEEP(*(.fini))
    . = ALIGN(4);
    _etext = .;
  } >FLASH

  .rodata :
  {
    . = ALIGN(4);
    *(.rodata)
    *(.rodata*)
    . = ALIGN(4);
  } >FLASH

  .ARM.extab : { *(.ARM.extab* .gnu.linkonce.armextab.*) } >FLASH
  .ARM : {
    __exidx_start = .;
    *(.ARM.exidx*)
    __exidx_end = .;
  } >FLASH

  _sidata = LOADADDR(.data);

  .data :
  {
    . = ALIGN(4);
    _sdata = .;
    *(.data)
    *(.data*)
    . = ALIGN(4);
    _edata = .;
  } >RAM AT> FLASH

  .bss :
  {
    . = ALIGN(4);
    _sbss = .;
    __bss_start__ = _sbss;
    *(.bss)
    *(.bss*)
    *(COMMON)
    . = ALIGN(4);
    _ebss = .;
    __bss_end__ = _ebss;
  } >RAM

  ._user_heap_stack :
  {
    . = ALIGN(8);
    PROVIDE(end = .);
    PROVIDE(_end = .);
    . = . + _Min_Heap_Size;
    . = . + _Min_Stack_Size;
    . = ALIGN(8);
  } >RAM

  /DISCARD/ :
  {
    libc.a ( * )
    libm.a ( * )
    libgcc.a ( * )
  }
}
"""


def _syscalls_c() -> str:
    return """#include <errno.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

int _close(int file)
{
    (void)file;
    return -1;
}

int _fstat(int file, struct stat *st)
{
    (void)file;
    st->st_mode = S_IFCHR;
    return 0;
}

int _getpid(void)
{
    return 1;
}

int _isatty(int file)
{
    (void)file;
    return 1;
}

int _kill(int pid, int sig)
{
    (void)pid;
    (void)sig;
    errno = EINVAL;
    return -1;
}

off_t _lseek(int file, off_t ptr, int dir)
{
    (void)file;
    (void)ptr;
    (void)dir;
    return 0;
}

ssize_t _read(int file, void *ptr, size_t len)
{
    (void)file;
    (void)ptr;
    (void)len;
    return 0;
}

ssize_t _write(int file, const void *ptr, size_t len)
{
    (void)file;
    (void)ptr;
    return (ssize_t)len;
}
"""


def _build_relevant_sdk_context(pin_map_path: Path, sdk_api_index_path: Path) -> str:
    pin_map = json.loads(pin_map_path.read_text(encoding="utf-8"))
    sdk_index = json.loads(sdk_api_index_path.read_text(encoding="utf-8"))
    keywords = _keywords_from_pin_map(pin_map)

    selected: dict[str, list[dict[str, str] | str]] = {
        "headers": [],
        "sources": [],
        "functions": [],
        "macros": [],
        "examples": [],
        "build_files": [],
    }
    for key in ("headers", "sources", "build_files"):
        for value in sdk_index.get(key, []):
            if _matches_keywords(str(value), keywords):
                selected[key].append(value)
            if len(selected[key]) >= 120:
                break
    for key in ("functions", "macros"):
        for item in sdk_index.get(key, []):
            haystack = f"{item.get('name', '')} {item.get('path', '')}"
            if _matches_keywords(haystack, keywords):
                selected[key].append(item)
            if len(selected[key]) >= 240:
                break
    for item in sdk_index.get("examples", []):
        haystack = f"{item.get('kind', '')} {item.get('path', '')}"
        if _matches_keywords(haystack, keywords):
            selected["examples"].append(item)
        if len(selected["examples"]) >= 50:
            break

    return json.dumps(selected, ensure_ascii=False, indent=2, sort_keys=True)


def _keywords_from_pin_map(pin_map: dict[str, object]) -> set[str]:
    keywords = {"gpio", "rcc", "cortex", "flash", "dma", "pwr"}
    for peripheral in pin_map.get("peripherals", []):
        if not isinstance(peripheral, dict):
            continue
        for field in ("name", "type"):
            value = str(peripheral.get(field, "")).lower()
            if "uart" in value or "usart" in value:
                keywords.update({"uart", "usart"})
            if "spi" in value:
                keywords.add("spi")
            if "i2c" in value:
                keywords.add("i2c")
            if "tim" in value or "timer" in value:
                keywords.add("tim")
            if "usb" in value:
                keywords.update({"usb", "pcd"})
            if "rtc" in value:
                keywords.add("rtc")
    return keywords


def _matches_keywords(value: str, keywords: set[str]) -> bool:
    lowered = value.lower()
    return any(keyword in lowered for keyword in keywords)


def _safe_relative_path(value: str) -> Path:
    cleaned = value.strip().strip("`").strip()
    # Drop optional language hints such as "c path=Src/main.c".
    if " path=" in cleaned:
        cleaned = cleaned.split(" path=", 1)[1]
    path = Path(cleaned)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"unsafe generated file path: {value}")
    if not path.parts:
        raise ValueError("empty generated file path")
    return path
