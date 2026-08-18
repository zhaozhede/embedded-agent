from __future__ import annotations

import json
import re
import shutil
import time
from pathlib import Path
from typing import Any

from .json_tools import dumps_pretty


AGENT_OVERLAY_DIR = "agent_overlay"
AGENT_OVERLAY_MANIFEST = "agent_overlay_manifest.json"
AGENT_MAKEFILE = "embedded_agent.mk"
AGENT_CMAKE = "embedded_agent.cmake"
AGENT_COMMANDS_BEGIN = "# embedded-agent managed commands begin"
AGENT_COMMANDS_END = "# embedded-agent managed commands end"

_OPENOCD_TARGET_BY_FAMILY = {
    "C0": "target/stm32c0x.cfg",
    "F0": "target/stm32f0x.cfg",
    "F1": "target/stm32f1x.cfg",
    "F2": "target/stm32f2x.cfg",
    "F3": "target/stm32f3x.cfg",
    "F4": "target/stm32f4x.cfg",
    "F7": "target/stm32f7x.cfg",
    "G0": "target/stm32g0x.cfg",
    "G4": "target/stm32g4x.cfg",
    "H5": "target/stm32h5x.cfg",
    "H7": "target/stm32h7x.cfg",
    "L0": "target/stm32l0.cfg",
    "L1": "target/stm32l1.cfg",
    "L4": "target/stm32l4x.cfg",
    "L5": "target/stm32l5x.cfg",
    "U0": "target/stm32u0x.cfg",
    "U5": "target/stm32u5x.cfg",
    "WB": "target/stm32wbx.cfg",
    "WL": "target/stm32wlx.cfg",
}

_AGENT_EXACT_FILES = {
    AGENT_MAKEFILE,
    AGENT_CMAKE,
    "README_embedded_agent.md",
    "Inc/board_config.h",
    "Inc/debug_log.h",
    "Inc/driver_api.h",
    "Src/debug_log.c",
    "Src/driver_api.c",
    "Core/Inc/board_config.h",
    "Core/Inc/debug_log.h",
    "Core/Inc/driver_api.h",
    "Core/Src/debug_log.c",
    "Core/Src/driver_api.c",
}

_AGENT_PREFIXES = (
    "Inc/ea_bsp/",
    "Src/ea_bsp/",
    "Inc/ea_modules/",
    "Src/ea_modules/",
    "Inc/modules/",
    "Src/modules/",
    "Core/Inc/ea_bsp/",
    "Core/Src/ea_bsp/",
    "Core/Inc/ea_modules/",
    "Core/Src/ea_modules/",
    "Core/Inc/modules/",
    "Core/Src/modules/",
)

_COPY_IGNORE_DIRS = {".git", "build", "Debug", "Release", "__pycache__", ".embedded_agent_codegen"}


def agent_overlay_dir(output_dir: Path) -> Path:
    return output_dir / AGENT_OVERLAY_DIR


def agent_overlay_manifest_path(output_dir: Path) -> Path:
    return agent_overlay_dir(output_dir) / AGENT_OVERLAY_MANIFEST


def snapshot_agent_overlay(output_dir: Path, project_dir: Path, *, replace_when_empty: bool = False) -> dict[str, Any]:
    """Copy embedded-agent-owned files from stm32_project into output/agent_overlay."""

    overlay_dir = agent_overlay_dir(output_dir)
    existing_manifest = _read_overlay_manifest(overlay_dir)
    if not project_dir.exists() or not project_dir.is_dir():
        return {
            "status": "missing_project",
            "path": overlay_dir.as_posix(),
            "file_count": int(existing_manifest.get("file_count") or 0),
            "files": existing_manifest.get("files", []),
        }

    files = [
        path
        for path in sorted(project_dir.rglob("*"))
        if path.is_file() and _is_agent_owned_path(path.relative_to(project_dir))
    ]
    if not files and not replace_when_empty:
        return {
            "status": "unchanged",
            "path": overlay_dir.as_posix(),
            "file_count": int(existing_manifest.get("file_count") or 0),
            "files": existing_manifest.get("files", []),
        }

    staging = output_dir / ".agent_overlay_staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for source in files:
        rel = source.relative_to(project_dir)
        target = staging / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        copied.append(rel.as_posix())

    manifest = {
        "schema_version": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "file_count": len(copied),
        "files": copied,
        "rule": "这些文件由 embedded-agent 代码智能体维护，CubeMX 重新生成工程后会重新覆盖回 stm32_project。",
    }
    (staging / AGENT_OVERLAY_MANIFEST).write_text(dumps_pretty(manifest), encoding="utf-8")
    if overlay_dir.exists():
        shutil.rmtree(overlay_dir)
    shutil.move(str(staging), str(overlay_dir))
    return {"status": "snapshotted", "path": overlay_dir.as_posix(), **manifest}


def apply_agent_overlay(output_dir: Path, project_dir: Path) -> tuple[list[Path], dict[str, Any]]:
    overlay_dir = agent_overlay_dir(output_dir)
    written: list[Path] = []
    if overlay_dir.exists():
        for source in sorted(overlay_dir.rglob("*")):
            if not source.is_file() or source.name == AGENT_OVERLAY_MANIFEST:
                continue
            rel = source.relative_to(overlay_dir)
            if any(part in _COPY_IGNORE_DIRS for part in rel.parts):
                continue
            target = project_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            written.append(target)

    integration_written = ensure_agent_integration(project_dir)
    written.extend(integration_written)
    manifest = _read_overlay_manifest(overlay_dir)
    manifest.setdefault("file_count", len([path for path in written if path.name != AGENT_MAKEFILE]))
    return written, {
        "status": "applied" if written else "empty",
        "path": overlay_dir.as_posix(),
        "file_count": int(manifest.get("file_count") or 0),
        "files": manifest.get("files", []),
        "integration_files": [path.relative_to(project_dir).as_posix() for path in integration_written if path.is_relative_to(project_dir)],
    }


def ensure_agent_integration(project_dir: Path) -> list[Path]:
    written: list[Path] = []
    if _project_has_agent_code(project_dir):
        written.extend(_ensure_embedded_agent_mk(project_dir))
        written.extend(_patch_makefile_include(project_dir))
        written.extend(_patch_cmake_include(project_dir))
        written.extend(_patch_main_driver_api_calls(project_dir))
    return written


def ensure_embedded_agent_make_targets(project_dir: Path) -> list[Path]:
    """Ensure generated STM32 projects keep embedded-agent verification commands."""

    target = project_dir / AGENT_MAKEFILE
    profile = _infer_make_command_profile(project_dir)
    if not target.exists():
        target.write_text(_embedded_agent_mk_text(profile), encoding="utf-8")
        return [target]
    text = target.read_text(encoding="utf-8", errors="ignore")
    if AGENT_COMMANDS_BEGIN in text and AGENT_COMMANDS_END in text:
        stripped = _strip_managed_commands(text).rstrip()
        patched = _refresh_command_defaults(stripped, profile).rstrip() + "\n\n" + _embedded_agent_commands_block()
        if patched != text:
            target.write_text(patched, encoding="utf-8")
            return [target]
        return []
    if _has_required_make_targets(text):
        return []
    stripped = _strip_managed_commands(text).rstrip()
    patched = _refresh_command_defaults(stripped, profile).rstrip() + "\n\n" + _embedded_agent_commands_block()
    if patched == text:
        return []
    target.write_text(patched, encoding="utf-8")
    return [target]


def ensure_embedded_agent_build_overlay(project_dir: Path) -> list[Path]:
    """Create and connect the embedded-agent build overlay for CubeMX projects."""

    written: list[Path] = []
    written.extend(ensure_embedded_agent_make_targets(project_dir))
    written.extend(_patch_makefile_include(project_dir))
    written.extend(_patch_cmake_include(project_dir))
    return written


def _is_agent_owned_path(rel: Path) -> bool:
    rel_posix = rel.as_posix()
    if rel_posix in _AGENT_EXACT_FILES:
        return True
    if any(rel_posix.startswith(prefix) for prefix in _AGENT_PREFIXES):
        return True
    if rel.name.startswith("ea_") and rel.suffix.lower() in {".c", ".h"}:
        if rel_posix.startswith(("Inc/", "Src/", "Core/Inc/", "Core/Src/")):
            return True
    return False


def _project_has_agent_code(project_dir: Path) -> bool:
    return any((project_dir / rel).exists() for rel in _AGENT_EXACT_FILES if rel != AGENT_MAKEFILE) or any(
        (project_dir / prefix.rstrip("/")).exists() for prefix in _AGENT_PREFIXES
    )


def _ensure_embedded_agent_mk(project_dir: Path) -> list[Path]:
    target = project_dir / AGENT_MAKEFILE
    if target.exists():
        return ensure_embedded_agent_make_targets(project_dir)
    text = _embedded_agent_mk_text(_infer_make_command_profile(project_dir))
    target.write_text(text, encoding="utf-8")
    return [target]


def _infer_make_command_profile(project_dir: Path) -> dict[str, str]:
    family = _infer_stm32_family(project_dir)
    openocd_target = _OPENOCD_TARGET_BY_FAMILY.get(family, "") if family else ""
    return {"family": family, "openocd_target": openocd_target}


def _infer_stm32_family(project_dir: Path) -> str:
    text_parts: list[str] = []
    for pattern in ("*.ioc", "Makefile", "CMakeLists.txt", ".embedded_template.json"):
        for path in sorted(project_dir.glob(pattern)):
            if path.is_file():
                text_parts.append(path.read_text(encoding="utf-8", errors="ignore"))
    text = "\n".join(text_parts)
    if not text:
        return ""

    direct_patterns = (
        r"(?im)^\s*(?:Mcu\.Family|PCC\.Series)\s*=\s*STM32([A-Z0-9]+)\s*$",
        r"(?im)^\s*(?:Mcu\.CPN|Mcu\.Name|ProjectManager\.DeviceId|PCC\.PartNumber|PCC\.MCU)\s*=\s*STM32([A-Z0-9]+)",
    )
    for pattern in direct_patterns:
        match = re.search(pattern, text)
        if match:
            family = _normalize_stm32_family(match.group(1))
            if family:
                return family

    for match in re.finditer(r"STM32([A-Z]{1,2}[0-9]?)", text, flags=re.I):
        family = _normalize_stm32_family(match.group(1))
        if family:
            return family
    return ""


def _normalize_stm32_family(value: str) -> str:
    compact = re.sub(r"[^A-Za-z0-9]", "", value).upper()
    if compact.startswith("STM32"):
        compact = compact[5:]
    for family in sorted(_OPENOCD_TARGET_BY_FAMILY, key=len, reverse=True):
        if compact.startswith(family):
            return family
    return ""


def _refresh_command_defaults(text: str, profile: dict[str, str]) -> str:
    openocd_target = profile.get("openocd_target") or ""
    if "EMBEDDED_AGENT_ELF ?=" not in text and "-include embedded_agent.local.mk" not in text:
        return text.rstrip() + "\n\n" + _embedded_agent_command_defaults_block(openocd_target)
    if "EMBEDDED_AGENT_OPENOCD_TARGET ?=" in text:
        pattern = re.compile(r"(?m)^EMBEDDED_AGENT_OPENOCD_TARGET \?=.*$")
        text = pattern.sub(f"EMBEDDED_AGENT_OPENOCD_TARGET ?= {openocd_target}", text)
    missing_lines = []
    if "EMBEDDED_AGENT_ELF ?=" not in text:
        missing_lines.append("EMBEDDED_AGENT_ELF ?= $(BUILD_DIR)/$(TARGET).elf")
    if "EMBEDDED_AGENT_BIN ?=" not in text:
        missing_lines.append("EMBEDDED_AGENT_BIN ?= $(BUILD_DIR)/$(TARGET).bin")
    if "EMBEDDED_AGENT_FLASH_ADDR ?=" not in text:
        missing_lines.append("EMBEDDED_AGENT_FLASH_ADDR ?= 0x08000000")
    if "EMBEDDED_AGENT_OPENOCD_INTERFACE ?=" not in text:
        missing_lines.append("EMBEDDED_AGENT_OPENOCD_INTERFACE ?= interface/stlink.cfg")
    if "EMBEDDED_AGENT_OPENOCD_TARGET ?=" not in text:
        missing_lines.append(f"EMBEDDED_AGENT_OPENOCD_TARGET ?= {openocd_target}")
    if "EMBEDDED_AGENT_SERIAL_PORT ?=" not in text:
        missing_lines.append("EMBEDDED_AGENT_SERIAL_PORT ?= auto")
    if "EMBEDDED_AGENT_SERIAL_BAUD ?=" not in text:
        missing_lines.append("EMBEDDED_AGENT_SERIAL_BAUD ?= 115200")
    if "EMBEDDED_AGENT_RESET_CMD ?=" not in text:
        missing_lines.append("EMBEDDED_AGENT_RESET_CMD ?=")
    if missing_lines:
        text = text.rstrip() + "\n" + "\n".join(missing_lines) + "\n"
    return text


def _embedded_agent_command_defaults_block(openocd_target: str) -> str:
    return """# 用户本地覆盖配置。需要固定烧录器、串口或验证命令时，创建 embedded_agent.local.mk。
# 例如：
#   EMBEDDED_AGENT_SERIAL_PORT := /dev/serial/by-id/usb-xxx
#   EMBEDDED_AGENT_FLASH_CMD := st-flash write $(BUILD_DIR)/$(TARGET).bin 0x08000000
-include embedded_agent.local.mk

EMBEDDED_AGENT_ELF ?= $(BUILD_DIR)/$(TARGET).elf
EMBEDDED_AGENT_BIN ?= $(BUILD_DIR)/$(TARGET).bin
EMBEDDED_AGENT_FLASH_ADDR ?= 0x08000000
EMBEDDED_AGENT_OPENOCD_INTERFACE ?= interface/stlink.cfg
EMBEDDED_AGENT_OPENOCD_TARGET ?= """ + openocd_target + """
EMBEDDED_AGENT_SERIAL_PORT ?= auto
EMBEDDED_AGENT_SERIAL_BAUD ?= 115200
EMBEDDED_AGENT_FLASH_CMD ?=
EMBEDDED_AGENT_RESET_CMD ?=
EMBEDDED_AGENT_MONITOR_CMD ?=
EMBEDDED_AGENT_VERIFY_CMD ?=
"""


def _embedded_agent_mk_text(profile: dict[str, str] | None = None) -> str:
    profile = profile or {}
    openocd_target = profile.get("openocd_target") or ""
    return """# embedded-agent overlay begin
# 本文件由 embedded-agent 维护，用于把 AI 生成的 BSP 和业务模块接入 CubeMX Makefile。
# CubeMX 重新生成工程时保留本文件，并在 Makefile 中通过 -include embedded_agent.mk 接入。

DEBUG ?= 1

AGENT_C_SOURCES := \\
$(wildcard Core/Src/driver_api.c) \\
$(wildcard Core/Src/debug_log.c) \\
$(wildcard Core/Src/ea_bsp/*.c) \\
$(wildcard Core/Src/ea_modules/*.c) \\
$(wildcard Core/Src/modules/*.c) \\
$(wildcard Src/driver_api.c) \\
$(wildcard Src/debug_log.c) \\
$(wildcard Src/ea_bsp/*.c) \\
$(wildcard Src/ea_modules/*.c) \\
$(wildcard Src/modules/*.c)

C_SOURCES += $(AGENT_C_SOURCES)
C_INCLUDES += \\
-ICore/Inc \\
-ICore/Inc/ea_bsp \\
-ICore/Inc/ea_modules \\
-ICore/Inc/modules \\
-IInc \\
-IInc/ea_bsp \\
-IInc/ea_modules \\
-IInc/modules
C_DEFS += -DBOARD_ENABLE_DEBUG_LOG=$(DEBUG) -DBOARD_ENABLE_STATE_LOG=$(DEBUG)

""" + _embedded_agent_command_defaults_block(openocd_target) + "\n" + _embedded_agent_commands_block() + """# embedded-agent overlay end
"""


def _embedded_agent_commands_block() -> str:
    return """# embedded-agent managed commands begin
# 下面的目标由 embedded-agent 托管。代码智能体可以维护源文件清单，但不要删除本命令块。
.DEFAULT_GOAL := all
.PHONY: help ea-help flash reset monitor serial verify doctor size

help: ea-help

ea-help:
	@echo "embedded-agent 常用命令："
	@echo "  make all      编译 CubeMX 工程，生成 elf/bin/hex 等固件产物。"
	@echo "  make size     显示当前固件的段大小和总大小。"
	@echo "  make flash    先编译，再自动使用 OpenOCD 或 st-flash 烧录；也可用 EMBEDDED_AGENT_FLASH_CMD 覆盖。"
	@echo "  make reset    使用 OpenOCD 复位目标板；也可用 EMBEDDED_AGENT_RESET_CMD 覆盖。"
	@echo "  make monitor  自动打开串口日志；也可用 EMBEDDED_AGENT_MONITOR_CMD 覆盖。"
	@echo "  make serial   monitor 的别名。"
	@echo "  make verify   按 EMBEDDED_AGENT_VERIFY_CMD 执行板上验证；未配置时给出提示。"
	@echo "  make doctor   检查常见编译、烧录和调试工具是否在 PATH 中。"

size: $(BUILD_DIR)/$(TARGET).elf
	$(SZ) $<

flash: all
	@cmd="$(EMBEDDED_AGENT_FLASH_CMD)"; \\
	if [ -n "$$cmd" ]; then \\
		eval "$$cmd"; \\
	elif command -v openocd >/dev/null 2>&1 && [ -n "$(EMBEDDED_AGENT_OPENOCD_TARGET)" ]; then \\
		openocd -f "$(EMBEDDED_AGENT_OPENOCD_INTERFACE)" -f "$(EMBEDDED_AGENT_OPENOCD_TARGET)" -c "program $(EMBEDDED_AGENT_ELF) verify reset exit"; \\
	elif command -v st-flash >/dev/null 2>&1; then \\
		st-flash write "$(EMBEDDED_AGENT_BIN)" "$(EMBEDDED_AGENT_FLASH_ADDR)"; \\
	else \\
		echo "未找到可用烧录命令。请安装 openocd/st-flash，或在 embedded_agent.local.mk 配置 EMBEDDED_AGENT_FLASH_CMD。"; \\
		echo "示例：EMBEDDED_AGENT_FLASH_CMD := st-flash write $(BUILD_DIR)/$(TARGET).bin 0x08000000"; \\
		exit 2; \\
	fi

reset:
	@cmd="$(EMBEDDED_AGENT_RESET_CMD)"; \\
	if [ -n "$$cmd" ]; then \\
		eval "$$cmd"; \\
	elif command -v openocd >/dev/null 2>&1 && [ -n "$(EMBEDDED_AGENT_OPENOCD_TARGET)" ]; then \\
		openocd -f "$(EMBEDDED_AGENT_OPENOCD_INTERFACE)" -f "$(EMBEDDED_AGENT_OPENOCD_TARGET)" -c "init; reset run; shutdown"; \\
	else \\
		echo "未找到可用复位命令。请安装 openocd，或在 embedded_agent.local.mk 配置 EMBEDDED_AGENT_RESET_CMD。"; \\
		exit 2; \\
	fi

monitor serial:
	@cmd="$(EMBEDDED_AGENT_MONITOR_CMD)"; \\
	if [ -n "$$cmd" ]; then \\
		eval "$$cmd"; \\
	else \\
		port="$(EMBEDDED_AGENT_SERIAL_PORT)"; \\
		if [ "$$port" = "auto" ]; then \\
			for candidate in /dev/serial/by-id/* /dev/ttyACM* /dev/ttyUSB* /dev/cu.usb* /dev/tty.usb*; do \\
				if [ -e "$$candidate" ]; then port="$$candidate"; break; fi; \\
			done; \\
		fi; \\
		if [ -z "$$port" ] || [ "$$port" = "auto" ]; then \\
			echo "未检测到串口。请在 embedded_agent.local.mk 配置 EMBEDDED_AGENT_SERIAL_PORT。"; \\
			exit 2; \\
		elif python3 -c "import serial" >/dev/null 2>&1; then \\
			python3 -m serial.tools.miniterm "$$port" "$(EMBEDDED_AGENT_SERIAL_BAUD)"; \\
		elif command -v picocom >/dev/null 2>&1; then \\
			picocom -b "$(EMBEDDED_AGENT_SERIAL_BAUD)" "$$port"; \\
		elif command -v screen >/dev/null 2>&1; then \\
			screen "$$port" "$(EMBEDDED_AGENT_SERIAL_BAUD)"; \\
		else \\
			echo "找到串口 $$port，但缺少 pyserial/picocom/screen。"; \\
			echo "建议安装项目依赖或配置 EMBEDDED_AGENT_MONITOR_CMD。"; \\
			exit 2; \\
		fi; \\
	fi

verify:
	@cmd="$(EMBEDDED_AGENT_VERIFY_CMD)"; \\
	if [ -n "$$cmd" ]; then \\
		eval "$$cmd"; \\
	else \\
		echo "未配置 EMBEDDED_AGENT_VERIFY_CMD，无法执行板上验证。"; \\
		echo "可以先运行 make all，再按实际烧录器执行 make flash。"; \\
		exit 2; \\
	fi

doctor:
	@echo "工具检查："
	@command -v $(CC) >/dev/null 2>&1 && echo "  编译器: $(CC) 可用" || echo "  编译器: $(CC) 未找到"
	@command -v openocd >/dev/null 2>&1 && echo "  OpenOCD: 可用" || echo "  OpenOCD: 未找到"
	@command -v st-flash >/dev/null 2>&1 && echo "  st-flash: 可用" || echo "  st-flash: 未找到"
	@command -v pyocd >/dev/null 2>&1 && echo "  pyOCD: 可用" || echo "  pyOCD: 未找到"
# embedded-agent managed commands end
"""


def _strip_managed_commands(text: str) -> str:
    pattern = re.compile(re.escape(AGENT_COMMANDS_BEGIN) + r".*?" + re.escape(AGENT_COMMANDS_END), re.S)
    return pattern.sub("", text)


def _has_required_make_targets(text: str) -> bool:
    required = ("help", "ea-help", "flash", "reset", "monitor", "serial", "verify", "doctor", "size")
    targets: set[str] = set()
    for match in re.finditer(r"(?m)^([A-Za-z0-9_.-]+(?:\s+[A-Za-z0-9_.-]+)*)\s*:", text):
        targets.update(match.group(1).split())
    return all(target in targets for target in required)


def _patch_makefile_include(project_dir: Path) -> list[Path]:
    makefile = project_dir / "Makefile"
    if not makefile.exists():
        return []
    text = makefile.read_text(encoding="utf-8", errors="ignore")
    if "embedded_agent.mk" in text:
        return []
    snippet = "# embedded-agent overlay begin\n-include embedded_agent.mk\n# embedded-agent overlay end\n\n"
    lines = text.splitlines(keepends=True)
    insert_at = None
    for index, line in enumerate(lines):
        if re.match(r"\s*OBJECTS\s*[:+?]?=", line):
            insert_at = index
            break
    if insert_at is None:
        for index, line in enumerate(lines):
            if re.match(r"\s*all\s*:", line):
                insert_at = index
                break
    if insert_at is None:
        patched = text.rstrip() + "\n\n" + snippet
    else:
        lines.insert(insert_at, snippet)
        patched = "".join(lines)
    makefile.write_text(patched, encoding="utf-8")
    return [makefile]


def _patch_cmake_include(project_dir: Path) -> list[Path]:
    cmake = project_dir / "CMakeLists.txt"
    if not cmake.exists():
        return []
    text = cmake.read_text(encoding="utf-8", errors="ignore")
    if "embedded_agent.cmake" in text:
        return []
    agent_cmake = project_dir / AGENT_CMAKE
    if not agent_cmake.exists():
        agent_cmake.write_text(_embedded_agent_cmake_text(), encoding="utf-8")
    patched = text.rstrip() + "\n\n# embedded-agent overlay begin\ninclude(${CMAKE_CURRENT_LIST_DIR}/embedded_agent.cmake OPTIONAL)\n# embedded-agent overlay end\n"
    cmake.write_text(patched, encoding="utf-8")
    return [agent_cmake, cmake]


def _embedded_agent_cmake_text() -> str:
    return """# embedded-agent overlay begin
# 工程目标名由 CubeMX/CMake 工程决定。若使用 CMake，请在需要时把 EA_SOURCES 接入目标。
file(GLOB_RECURSE EA_SOURCES CONFIGURE_DEPENDS
    "${CMAKE_CURRENT_LIST_DIR}/Core/Src/driver_api.c"
    "${CMAKE_CURRENT_LIST_DIR}/Core/Src/debug_log.c"
    "${CMAKE_CURRENT_LIST_DIR}/Core/Src/ea_bsp/*.c"
    "${CMAKE_CURRENT_LIST_DIR}/Core/Src/ea_modules/*.c"
    "${CMAKE_CURRENT_LIST_DIR}/Core/Src/modules/*.c"
    "${CMAKE_CURRENT_LIST_DIR}/Src/driver_api.c"
    "${CMAKE_CURRENT_LIST_DIR}/Src/debug_log.c"
    "${CMAKE_CURRENT_LIST_DIR}/Src/ea_bsp/*.c"
    "${CMAKE_CURRENT_LIST_DIR}/Src/ea_modules/*.c"
    "${CMAKE_CURRENT_LIST_DIR}/Src/modules/*.c"
)
# embedded-agent overlay end
"""


def _patch_main_driver_api_calls(project_dir: Path) -> list[Path]:
    if not _driver_api_header_exists(project_dir):
        return []
    main = _first_existing(project_dir / "Core" / "Src" / "main.c", project_dir / "Src" / "main.c")
    if main is None:
        return []
    text = main.read_text(encoding="utf-8", errors="ignore")
    patched = text
    if "driver_api.h" not in patched:
        patched = _insert_after_marker(patched, "/* USER CODE BEGIN Includes */", '#include "driver_api.h"\n')
    if "Driver_Init(" not in patched:
        patched = _insert_after_marker(patched, "/* USER CODE BEGIN 2 */", "  Driver_Init();\n")
    if "Driver_Tick(" not in patched:
        patched = _insert_after_marker(patched, "/* USER CODE BEGIN 3 */", "    Driver_Tick();\n")
    if patched == text:
        return []
    main.write_text(patched, encoding="utf-8")
    return [main]


def _driver_api_header_exists(project_dir: Path) -> bool:
    return any((project_dir / rel).exists() for rel in ("Core/Inc/driver_api.h", "Inc/driver_api.h"))


def _insert_after_marker(text: str, marker: str, line: str) -> str:
    index = text.find(marker)
    if index < 0:
        return text
    insert_at = text.find("\n", index)
    if insert_at < 0:
        insert_at = index + len(marker)
        return text[:insert_at] + "\n" + line + text[insert_at:]
    return text[: insert_at + 1] + line + text[insert_at + 1 :]


def _first_existing(*paths: Path) -> Path | None:
    for path in paths:
        if path.exists():
            return path
    return None


def _read_overlay_manifest(overlay_dir: Path) -> dict[str, Any]:
    path = overlay_dir / AGENT_OVERLAY_MANIFEST
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}
