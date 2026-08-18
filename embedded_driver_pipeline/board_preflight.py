from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .json_tools import dumps_pretty
from .output_layout import board_preflight_report_path, first_existing_path
from .project_workspace import ProjectWorkspace, read_metadata, update_metadata
from .st_catalog import build_st_catalog, load_st_catalog, resolve_st_chip


BOARD_PREFLIGHT_REPORT = "board_preflight_report.json"

PROGRAMMER_TOOLS = {
    "STM32_Programmer_CLI": "STM32CubeProgrammer",
    "openocd": "OpenOCD",
    "st-info": "stlink tools",
    "pyocd": "pyOCD",
    "JLinkExe": "SEGGER J-Link",
    "lsusb": "USB 枚举",
}

STM32_DEVICE_IDS = {
    "0x410": {"name": "STM32F101/F102/F103 medium-density", "families": {"F1"}},
    "0x412": {"name": "STM32F101/F102/F103 low-density", "families": {"F1"}},
    "0x414": {"name": "STM32F101/F103 high-density", "families": {"F1"}},
    "0x418": {"name": "STM32F105/F107 connectivity line", "families": {"F1"}},
    "0x420": {"name": "STM32F100 value line medium-density", "families": {"F1"}},
    "0x428": {"name": "STM32F100 value line high-density", "families": {"F1"}},
    "0x430": {"name": "STM32F101/F103 XL-density", "families": {"F1"}},
    "0x440": {"name": "STM32F0", "families": {"F0"}},
    "0x411": {"name": "STM32F2", "families": {"F2"}},
    "0x422": {"name": "STM32F303/F302", "families": {"F3"}},
    "0x432": {"name": "STM32F373/F378", "families": {"F3"}},
    "0x413": {"name": "STM32F405/F407/F415/F417", "families": {"F4"}},
    "0x419": {"name": "STM32F42x/F43x", "families": {"F4"}},
    "0x423": {"name": "STM32F401", "families": {"F4"}},
    "0x431": {"name": "STM32F411", "families": {"F4"}},
    "0x449": {"name": "STM32F74x/F75x", "families": {"F7"}},
    "0x450": {"name": "STM32H7", "families": {"H7"}},
    "0x460": {"name": "STM32G0", "families": {"G0"}},
    "0x468": {"name": "STM32G4", "families": {"G4"}},
    "0x435": {"name": "STM32L43x/L44x", "families": {"L4"}},
    "0x461": {"name": "STM32L496/L4A6", "families": {"L4"}},
    "0x472": {"name": "STM32L5", "families": {"L5"}},
    "0x482": {"name": "STM32U5", "families": {"U5"}},
    "0x495": {"name": "STM32WB", "families": {"WB"}},
}


def run_board_preflight(
    workspace: ProjectWorkspace,
    catalog_path: Path,
    *,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
    command_timeout: float = 8.0,
) -> dict[str, Any]:
    workspace.output_dir.mkdir(parents=True, exist_ok=True)
    generated_at = _now()
    metadata = read_metadata(workspace)
    target_chip = str(metadata.get("target_chip") or "").strip()
    target_package = str(metadata.get("target_package") or "").strip()

    blockers: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []
    report: dict[str, Any] = {
        "status": "running",
        "generated_at": generated_at,
        "project": workspace.name,
        "target": {
            "selected_chip": target_chip,
            "selected_package": target_package,
            "vendor": metadata.get("target_vendor") or "STMicroelectronics",
        },
        "tools": {},
        "usb": {"devices": [], "stlink_detected": False, "dfu_detected": False},
        "probe": {"status": "not_checked", "commands": [], "detected": []},
        "serial": {"status": "not_checked", "ports": []},
        "flash_methods": [],
        "warnings": warnings,
        "blockers": blockers,
        "notes": notes,
    }
    _emit(on_event, "preflight_start", {"project": workspace.name, "chip": target_chip})

    _check_target_chip(target_chip, catalog_path, report, blockers, warnings, notes)
    tools = _detect_tools()
    report["tools"] = tools
    _emit(
        on_event,
        "preflight_tools",
        {"available": [key for key, item in tools.items() if item.get("available")]},
    )

    usb = _enumerate_usb(tools, command_timeout=3.0)
    report["usb"] = usb
    probe = _probe_debug_adapter(
        tools,
        usb,
        expected_family=str(report["target"].get("resolved_family") or ""),
        command_timeout=command_timeout,
    )
    report["probe"] = probe
    serial = _check_serial_ports()
    report["serial"] = serial
    report["flash_methods"] = _flash_methods(tools, usb, probe, serial)

    _apply_readiness_rules(report, blockers, warnings, notes)
    status = "failed" if blockers else "warning" if warnings else "passed"
    report["status"] = status
    report["summary"] = _summary_text(status, blockers, warnings, report)
    report_path = board_preflight_report_path(workspace.output_dir)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(dumps_pretty(report), encoding="utf-8")

    update_metadata(
        workspace,
        {
            "status": f"board_preflight_{status}",
            "board_preflight_status": status,
            "board_preflight_at": generated_at,
        },
    )
    payload = {
        "status": status,
        "report": str(report_path),
        "summary": report["summary"],
        "blockers": blockers,
        "warnings": warnings,
        "flash_methods": report["flash_methods"],
        "serial": serial,
        "probe": probe,
    }
    _emit(on_event, "preflight_done", payload)
    return report


def read_board_preflight_report(workspace: ProjectWorkspace) -> dict[str, Any] | None:
    path = first_existing_path(
        board_preflight_report_path(workspace.output_dir),
        workspace.output_dir / BOARD_PREFLIGHT_REPORT,
    )
    if not path:
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def read_board_live_status(*, command_timeout: float = 1.0) -> dict[str, Any]:
    tools = _detect_tools()
    usb = _enumerate_usb(tools, command_timeout=command_timeout)
    serial = _check_serial_ports()
    probe_detected = [{"tool": "lsusb", "type": "ST-Link"}] if usb.get("stlink_detected") else []
    probe = {
        "status": "detected" if probe_detected else "missing",
        "detected": probe_detected,
        "commands": [],
        "device_ids": [],
    }
    flash_methods = _flash_methods(tools, usb, probe, serial)
    available_methods = [
        item
        for item in flash_methods
        if item.get("status") in {"available", "possible", "needs_permission"}
    ]
    serial_ports = [item for item in serial.get("ports", []) if item.get("openable")]
    return {
        "generated_at": _now(),
        "tools": {key: {"available": value.get("available"), "label": value.get("label")} for key, value in tools.items()},
        "usb": {
            "stlink_detected": usb.get("stlink_detected", False),
            "dfu_detected": usb.get("dfu_detected", False),
            "device_count": len(usb.get("devices", [])),
        },
        "probe": probe,
        "serial": serial,
        "flash_methods": flash_methods,
        "summary": {
            "flash": ", ".join(item["method"] for item in available_methods) or "未检测到",
            "serial": ", ".join(item["device"] for item in serial_ports) or _serial_status_label(str(serial.get("status") or "")),
        },
    }


def read_live_board_status(*, command_timeout: float = 1.0) -> dict[str, Any]:
    return read_board_live_status(command_timeout=command_timeout)


def board_preflight_blocks_generation(report: dict[str, Any] | None) -> bool:
    return bool(report and report.get("status") == "failed" and report.get("blockers"))


def _check_target_chip(
    target_chip: str,
    catalog_path: Path,
    report: dict[str, Any],
    blockers: list[str],
    warnings: list[str],
    notes: list[str],
) -> None:
    if not target_chip or target_chip.upper() == "UNKNOWN":
        blockers.append("未选择具体目标芯片，必须先从系统芯片库选择订货号后再生成工程。")
        return
    catalog = load_st_catalog(catalog_path) if catalog_path.exists() else build_st_catalog()
    if not catalog_path.exists():
        catalog.write(catalog_path)
    try:
        resolved = resolve_st_chip(target_chip, catalog)
    except Exception as exc:
        blockers.append(f"目标芯片无法在 ST 芯片库中解析：{exc}")
        return

    chip = resolved.chip
    target = report["target"]
    target.update(
        {
            "resolved_chip_id": chip.chip_id,
            "resolved_define": chip.define_symbol,
            "resolved_family": chip.family,
            "resolve_confidence": resolved.confidence,
            "resolve_reason": resolved.reason,
            "sdk_path": chip.sdk_path,
            "startup_path": chip.startup_path,
            "linker_path": chip.linker_path,
            "known_orderable_part": _is_known_orderable(target_chip, chip.orderable_part_numbers),
            "orderable_candidates": list(chip.orderable_part_numbers or ())[:24],
        }
    )
    if chip.orderable_part_numbers and not target["known_orderable_part"]:
        blockers.append(
            f"目标芯片 {target_chip} 不是芯片库中的具体订货号；请从系统候选列表选择，例如 "
            f"{', '.join(list(chip.orderable_part_numbers)[:6])}。"
        )
    elif not chip.orderable_part_numbers:
        warnings.append("芯片库没有该器件的具体订货号列表，只能按 CMSIS 型号做保守校验。")
    if not chip.sdk_path:
        warnings.append(
            f"{chip.chip_id} 未关联到已下载的独立 ST SDK；使用 CubeMX 工程基座时自带 HAL/SDK，可直接生成。"
            "若使用内置模板兜底，则需要先下载 SDK（make download-st-sdk）。"
        )
    if not chip.startup_path:
        warnings.append(f"{chip.chip_id} 未找到启动文件，生成工程可能需要模型补齐或手动配置。")
    if not chip.linker_path:
        warnings.append(f"{chip.chip_id} 未找到链接脚本，生成工程可能需要模型补齐或手动配置。")
    notes.append(f"芯片库解析：{target_chip} -> {chip.chip_id} / {chip.define_symbol}。")


def _detect_tools() -> dict[str, dict[str, Any]]:
    tools: dict[str, dict[str, Any]] = {}
    for command, label in PROGRAMMER_TOOLS.items():
        path = shutil.which(command)
        tools[command] = {
            "label": label,
            "available": bool(path),
            "path": path or "",
        }
    return tools


def _enumerate_usb(tools: dict[str, dict[str, Any]], command_timeout: float) -> dict[str, Any]:
    usb = {"devices": [], "stlink_detected": False, "dfu_detected": False, "command": ""}
    lsusb_path = str(tools.get("lsusb", {}).get("path") or "")
    if not lsusb_path:
        return usb
    result = _run_command([lsusb_path], timeout=command_timeout)
    usb["command"] = result["command"]
    lines = (result["stdout"] + "\n" + result["stderr"]).splitlines()
    devices = [line.strip() for line in lines if line.strip()]
    usb["devices"] = devices
    haystack = "\n".join(devices).lower()
    usb["stlink_detected"] = "st-link" in haystack or "stlink" in haystack or "0483:374" in haystack
    usb["dfu_detected"] = "stm32 bootloader" in haystack or "0483:df11" in haystack
    usb["returncode"] = result["returncode"]
    usb["ok"] = result["ok"]
    return usb


def _probe_debug_adapter(
    tools: dict[str, dict[str, Any]],
    usb: dict[str, Any],
    *,
    expected_family: str,
    command_timeout: float,
) -> dict[str, Any]:
    probe: dict[str, Any] = {"status": "missing", "commands": [], "detected": [], "device_ids": []}
    commands: list[dict[str, Any]] = probe["commands"]

    stm32_cli = str(tools.get("STM32_Programmer_CLI", {}).get("path") or "")
    if stm32_cli:
        listing = _run_command([stm32_cli, "-l"], timeout=command_timeout)
        commands.append(_command_report("STM32_Programmer_CLI -l", listing))
        if _looks_like_probe(listing["stdout"] + listing["stderr"], ("st-link", "stlink")):
            probe["detected"].append({"tool": "STM32_Programmer_CLI", "type": "ST-Link"})
            read = _run_command([stm32_cli, "-c", "port=SWD", "mode=UR", "-r32", "0xE0042000", "1"], timeout=command_timeout)
            commands.append(_command_report("STM32_Programmer_CLI SWD read DBGMCU_IDCODE", read))
            _collect_device_ids(read["stdout"] + read["stderr"], probe["device_ids"])

    st_info = str(tools.get("st-info", {}).get("path") or "")
    if st_info:
        listing = _run_command([st_info, "--probe"], timeout=command_timeout)
        commands.append(_command_report("st-info --probe", listing))
        if listing["ok"] and _looks_like_probe(listing["stdout"] + listing["stderr"], ("st-link", "serial", "hla")):
            probe["detected"].append({"tool": "st-info", "type": "ST-Link"})
        chipid = _run_command([st_info, "--chipid"], timeout=command_timeout)
        commands.append(_command_report("st-info --chipid", chipid))
        _collect_device_ids(chipid["stdout"] + chipid["stderr"], probe["device_ids"])

    pyocd = str(tools.get("pyocd", {}).get("path") or "")
    if pyocd:
        listing = _run_command([pyocd, "list", "--probes"], timeout=command_timeout)
        commands.append(_command_report("pyocd list --probes", listing))
        if listing["ok"] and _looks_like_probe(listing["stdout"] + listing["stderr"], ("cmsis-dap", "j-link", "stlink", "st-link")):
            probe["detected"].append({"tool": "pyocd", "type": "CMSIS-DAP/J-Link/ST-Link"})

    openocd = str(tools.get("openocd", {}).get("path") or "")
    if openocd and (usb.get("stlink_detected") or probe["detected"]):
        target_cfg = _openocd_target_cfg(expected_family)
        if target_cfg:
            read = _run_command(
                [
                    openocd,
                    "-f",
                    "interface/stlink.cfg",
                    "-f",
                    target_cfg,
                    "-c",
                    "init",
                    "-c",
                    "mdw 0xE0042000 1",
                    "-c",
                    "shutdown",
                ],
                timeout=command_timeout,
            )
            commands.append(_command_report(f"openocd read DBGMCU_IDCODE ({target_cfg})", read))
            if read["ok"]:
                probe["detected"].append({"tool": "openocd", "type": "ST-Link/SWD"})
            _collect_device_ids(read["stdout"] + read["stderr"], probe["device_ids"])

    if not probe["detected"] and usb.get("stlink_detected"):
        probe["detected"].append({"tool": "lsusb", "type": "ST-Link"})

    probe["device_ids"] = _describe_device_ids(probe["device_ids"], expected_family)
    if probe["detected"]:
        probe["status"] = "detected"
    if any(item.get("mismatch") for item in probe["device_ids"]):
        probe["status"] = "mismatch"
    return probe


def _check_serial_ports() -> dict[str, Any]:
    ports = _serial_port_candidates()
    result_ports = []
    for port in ports:
        item = {"device": port, "openable": False, "error": ""}
        try:
            fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
            os.close(fd)
            item["openable"] = True
        except OSError as exc:
            item["error"] = str(exc)
        result_ports.append(item)
    openable = [item for item in result_ports if item.get("openable")]
    status = "usable" if openable else "present_but_unusable" if result_ports else "missing"
    return {"status": status, "ports": result_ports}


def _serial_port_candidates() -> list[str]:
    devices: dict[str, str] = {}

    def remember(path: str) -> None:
        key = _serial_port_identity(path)
        existing = devices.get(key)
        if not existing or _prefer_serial_alias(path, existing):
            devices[key] = path

    try:
        from serial.tools import list_ports  # type: ignore

        for port in list_ports.comports():
            if port.device and _looks_like_external_serial(port.device):
                remember(port.device)
    except Exception:
        pass
    for pattern in ("/dev/serial/by-id/*", "/dev/ttyACM*", "/dev/ttyUSB*", "/dev/cu.usb*", "/dev/tty.usb*"):
        for path in glob.glob(pattern):
            remember(path)
    return sorted(devices.values())[:24]


def _serial_port_identity(path: str) -> str:
    try:
        return str(Path(path).resolve())
    except OSError:
        return path


def _prefer_serial_alias(candidate: str, existing: str) -> bool:
    return candidate.startswith("/dev/serial/by-id/") and not existing.startswith("/dev/serial/by-id/")


def _looks_like_external_serial(path: str) -> bool:
    return path.startswith(
        (
            "/dev/serial/by-id/",
            "/dev/ttyACM",
            "/dev/ttyUSB",
            "/dev/cu.usb",
            "/dev/tty.usb",
        )
    )


def _flash_methods(
    tools: dict[str, dict[str, Any]],
    usb: dict[str, Any],
    probe: dict[str, Any],
    serial: dict[str, Any],
) -> list[dict[str, Any]]:
    methods: list[dict[str, Any]] = []
    stlink_tools = [
        key
        for key in ("STM32_Programmer_CLI", "openocd", "st-info")
        if tools.get(key, {}).get("available")
    ]
    if stlink_tools:
        methods.append(
            {
                "method": "SWD/ST-Link",
                "status": "available" if probe.get("detected") else "tool_ready",
                "tools": stlink_tools,
                "note": "用于常规 SWD 下载、读芯片 ID、复位和调试。",
            }
        )
    if tools.get("pyocd", {}).get("available"):
        methods.append(
            {
                "method": "SWD/CMSIS-DAP",
                "status": "available" if any("pyocd" == item.get("tool") for item in probe.get("detected", [])) else "tool_ready",
                "tools": ["pyocd"],
                "note": "需要 CMSIS-DAP 或 pyOCD 支持的调试器。",
            }
        )
    if tools.get("JLinkExe", {}).get("available"):
        methods.append(
            {
                "method": "SWD/J-Link",
                "status": "tool_ready",
                "tools": ["JLinkExe"],
                "note": "需要 J-Link 探针；当前预检只确认工具存在。",
            }
        )
    if usb.get("dfu_detected"):
        methods.append(
            {
                "method": "USB DFU",
                "status": "available",
                "tools": ["STM32_Programmer_CLI"] if tools.get("STM32_Programmer_CLI", {}).get("available") else [],
                "note": "检测到 STM32 Bootloader/DFU 设备。",
            }
        )
    if serial.get("ports"):
        methods.append(
            {
                "method": "UART Bootloader",
                "status": "possible" if serial.get("status") == "usable" else "needs_permission",
                "tools": ["STM32_Programmer_CLI"] if tools.get("STM32_Programmer_CLI", {}).get("available") else [],
                "note": "需要 BOOT0/复位进入系统 Bootloader；这里只确认串口可见。",
            }
        )
    return methods


def _apply_readiness_rules(
    report: dict[str, Any],
    blockers: list[str],
    warnings: list[str],
    notes: list[str],
) -> None:
    probe = report.get("probe", {})
    serial = report.get("serial", {})
    tools = report.get("tools", {})
    flash_methods = report.get("flash_methods", [])

    if probe.get("status") == "mismatch":
        mismatches = [item for item in probe.get("device_ids", []) if item.get("mismatch")]
        blockers.append(f"实测芯片 ID 与目标芯片家族不匹配：{mismatches}")
    if not any(item.get("available") for item in tools.values()):
        warnings.append("未检测到烧录/调试工具；可以离线生成工程，但无法确认板子可烧录。")
    elif not probe.get("detected"):
        if serial.get("status") == "usable":
            warnings.append(
                "未检测到已连接的 SWD/ST-Link 调试器；当前只确认 USB 串口可见，"
                "UART Bootloader 需要 BOOT0/复位进入系统 Bootloader 后才能烧录。"
            )
        else:
            warnings.append("未检测到已连接调试器或无法读取目标；可以离线生成工程，但烧录前需要重新预检。")
    if not flash_methods:
        warnings.append("当前没有可用或可能可用的烧录方式。")
    if serial.get("status") == "missing":
        warnings.append("未发现调试串口设备；运行验证阶段可能无法自动确认串口输出。")
    elif serial.get("status") == "present_but_unusable":
        warnings.append("发现串口设备但当前进程无法打开，可能需要检查权限或端口占用。")
    if not blockers and not warnings:
        notes.append("目标芯片、烧录探针和调试串口预检均通过。")


def _summary_text(status: str, blockers: list[str], warnings: list[str], report: dict[str, Any]) -> str:
    if status == "failed":
        return f"预检失败：{blockers[0] if blockers else '存在阻止生成的问题'}"
    if status == "warning":
        return f"预检有警告：{warnings[0] if warnings else '需要人工确认'}"
    methods = ", ".join(item["method"] for item in report.get("flash_methods", []) if item.get("status") in {"available", "possible"})
    return f"预检通过：可用烧录方式 {methods or '-'}"


def _serial_status_label(status: str) -> str:
    return {
        "usable": "已接入",
        "present_but_unusable": "已接入但不可打开",
        "missing": "未接入",
        "not_checked": "未检测",
    }.get(status, status or "未知")


def _run_command(argv: list[str], timeout: float) -> dict[str, Any]:
    started = time.time()
    try:
        completed = subprocess.run(
            argv,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            shell=False,
        )
        stdout = completed.stdout
        stderr = completed.stderr
        returncode = completed.returncode
    except subprocess.TimeoutExpired as exc:
        stdout = _as_text(exc.stdout)
        stderr = _as_text(exc.stderr) + f"\ncommand timed out after {timeout}s"
        returncode = 124
    except OSError as exc:
        stdout = ""
        stderr = str(exc)
        returncode = 127
    return {
        "command": " ".join(argv),
        "returncode": returncode,
        "ok": returncode == 0,
        "elapsed_seconds": round(time.time() - started, 3),
        "stdout": stdout,
        "stderr": stderr,
    }


def _command_report(label: str, result: dict[str, Any], limit: int = 4000) -> dict[str, Any]:
    return {
        "label": label,
        "command": result["command"],
        "returncode": result["returncode"],
        "ok": result["ok"],
        "elapsed_seconds": result["elapsed_seconds"],
        "stdout_excerpt": result["stdout"][-limit:],
        "stderr_excerpt": result["stderr"][-limit:],
    }


def _looks_like_probe(text: str, needles: tuple[str, ...]) -> bool:
    lower = text.lower()
    negative_markers = (
        "not found",
        "no device",
        "no debug probe",
        "no probe",
        "found 0",
        "0 stlink",
        "0 st-link",
        "unable to connect",
    )
    if any(marker in lower for marker in negative_markers):
        return False
    return any(needle in lower for needle in needles)


def _collect_device_ids(text: str, output: list[str]) -> None:
    for match in re.finditer(r"(?:device\s+id|chipid|idcode|0xE0042000)[^\n\r]*(0x[0-9a-fA-F]{3,8})", text, re.IGNORECASE):
        output.append(_normalize_device_id(match.group(1)))
    for match in re.finditer(r"\b0x([0-9a-fA-F]{3})\b", text):
        output.append(_normalize_device_id("0x" + match.group(1)))


def _describe_device_ids(device_ids: list[str], expected_family: str) -> list[dict[str, Any]]:
    unique = sorted(set(device_ids))
    described = []
    for device_id in unique:
        info = STM32_DEVICE_IDS.get(device_id)
        families = sorted(info["families"]) if info else []
        mismatch = bool(info and expected_family and expected_family not in info["families"])
        described.append(
            {
                "id": device_id,
                "name": info["name"] if info else "未知 STM32 device ID",
                "families": families,
                "mismatch": mismatch,
            }
        )
    return described


def _normalize_device_id(value: str) -> str:
    try:
        number = int(value, 16)
    except ValueError:
        return value.lower()
    return f"0x{number & 0xFFF:03x}"


def _openocd_target_cfg(family: str) -> str:
    mapping = {
        "F0": "target/stm32f0x.cfg",
        "F1": "target/stm32f1x.cfg",
        "F2": "target/stm32f2x.cfg",
        "F3": "target/stm32f3x.cfg",
        "F4": "target/stm32f4x.cfg",
        "F7": "target/stm32f7x.cfg",
        "G0": "target/stm32g0x.cfg",
        "G4": "target/stm32g4x.cfg",
        "H7": "target/stm32h7x.cfg",
        "L0": "target/stm32l0.cfg",
        "L1": "target/stm32l1.cfg",
        "L4": "target/stm32l4x.cfg",
        "L5": "target/stm32l5x.cfg",
        "U5": "target/stm32u5x.cfg",
        "WB": "target/stm32wbx.cfg",
    }
    return mapping.get(family.upper(), "")


def _is_known_orderable(target_chip: str, orderables: tuple[str, ...] | None) -> bool:
    if not orderables:
        return False
    normalized = _normalize_orderable(target_chip)
    return normalized in {_normalize_orderable(item) for item in orderables}


def _normalize_orderable(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", value).upper()


def _emit(on_event: Callable[[str, dict[str, Any]], None] | None, event: str, payload: dict[str, Any]) -> None:
    if on_event:
        on_event(event, payload)


def _as_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
