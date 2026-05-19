from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .json_tools import dumps_pretty
from .mcu_capability import infer_stm32_family, platform_context
from .output_layout import board_profile_path, hardware_knowledge_path, pin_map_path


def ensure_board_profile(
    *,
    project_name: str,
    workspace_root: Path,
    output_dir: Path,
    metadata: dict[str, Any],
) -> Path | None:
    pin_path = _first_existing(pin_map_path(output_dir), output_dir / "pin_map.json")
    hardware_path = _first_existing(hardware_knowledge_path(output_dir), output_dir / "hardware_knowledge.md")
    if not pin_path and not hardware_path and not metadata.get("target_chip"):
        return None

    pin_map = _read_json(pin_path) if pin_path else {}
    source_digest = _source_digest(metadata, pin_path, hardware_path, pin_map)
    target = board_profile_path(output_dir)
    existing = _read_json(target) if target.exists() else {}
    if existing.get("source_digest") == source_digest:
        return target

    payload = build_board_profile(
        project_name=project_name,
        workspace_root=workspace_root,
        output_dir=output_dir,
        metadata=metadata,
        pin_map=pin_map,
        pin_map_source=pin_path,
        hardware_source=hardware_path,
        source_digest=source_digest,
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(dumps_pretty(payload), encoding="utf-8")
    return target


def build_board_profile(
    *,
    project_name: str,
    workspace_root: Path,
    output_dir: Path,
    metadata: dict[str, Any],
    pin_map: dict[str, Any],
    pin_map_source: Path | None,
    hardware_source: Path | None,
    source_digest: str,
) -> dict[str, Any]:
    vendor = str(metadata.get("target_vendor") or pin_map.get("target", {}).get("vendor") or "STMicroelectronics")
    chip = str(metadata.get("target_chip") or pin_map.get("target", {}).get("chip") or "UNKNOWN")
    package = str(metadata.get("target_package") or pin_map.get("target", {}).get("package") or "UNKNOWN")
    family = infer_stm32_family(chip)
    peripherals = _compact_records(pin_map.get("peripherals"), 120)
    pins = _compact_records(pin_map.get("pins"), 220)
    modules = _compact_records(pin_map.get("modules"), 100)
    led_circuits = _compact_records(pin_map.get("led_circuits"), 80)
    circuits = _compact_records(pin_map.get("circuits"), 120)
    serial_candidates = _serial_candidates(peripherals, pins)
    debug_serial = _preferred_debug_serial(serial_candidates)
    open_questions = _open_questions(chip, package, serial_candidates, debug_serial)
    platform = platform_context(vendor, chip)

    return {
        "version": 1,
        "source_digest": source_digest,
        "project": {
            "name": project_name,
            "root": str(workspace_root),
        },
        "target": {
            "vendor": vendor,
            "chip": chip,
            "package": package,
            "family": family,
            "mcu_capability_status": platform.get("mcu_capability", {}).get("status", "unknown"),
            "template_status": platform.get("template", {}).get("status", "missing"),
            "template_id": platform.get("template", {}).get("id", ""),
        },
        "sources": {
            "pin_map": _rel(pin_map_source, workspace_root),
            "hardware_knowledge": _rel(hardware_source, workspace_root),
            "output_dir": _rel(output_dir, workspace_root),
        },
        "clock": {
            "source": "unknown",
            "hse_hz": None,
            "lse_hz": None,
            "evidence": [],
            "must_confirm": True,
        },
        "debug": {
            "swd_or_jtag": "unknown",
            "serial_log": debug_serial or {
                "status": "unknown",
                "note": "未从 pin_map 中确定日志串口；需求对话或人工核查需要明确。",
            },
            "serial_candidates": serial_candidates,
        },
        "boot_download": {
            "preferred": "unknown",
            "options": [],
            "must_confirm": True,
        },
        "peripherals": peripherals,
        "pins": pins,
        "modules": modules,
        "circuits": circuits,
        "led_circuits": led_circuits,
        "platform": platform,
        "open_questions": open_questions,
        "usage_contract": [
            "board_profile.json 是板级事实摘要；具体证据仍以 pin_map.json、hardware_knowledge.md、原理图和手册为准。",
            "代码智能体不得把 board_profile 中的 unknown 字段当作默认值使用。",
            "时钟源、下载方式、调试接口和日志串口必须经过人工核查或需求文档确认。",
        ],
    }


def _source_digest(metadata: dict[str, Any], pin_path: Path | None, hardware_path: Path | None, pin_map: dict[str, Any]) -> str:
    payload = {
        "target_vendor": metadata.get("target_vendor") or "",
        "target_chip": metadata.get("target_chip") or "",
        "target_package": metadata.get("target_package") or "",
        "pin_map_sha256": _sha256_file(pin_path) if pin_path else "",
        "hardware_sha256": _sha256_file(hardware_path) if hardware_path else "",
        "pin_map_target": pin_map.get("target", {}) if isinstance(pin_map, dict) else {},
    }
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _serial_candidates(peripherals: list[dict[str, Any]], pins: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for peripheral in peripherals:
        text = json.dumps(peripheral, ensure_ascii=False).upper()
        if "UART" in text or "USART" in text or "串口" in text:
            candidates.append(
                {
                    "source": "peripherals",
                    "name": peripheral.get("name") or peripheral.get("instance") or peripheral.get("type") or "UART/USART",
                    "pins": peripheral.get("pins") or [],
                    "role": _serial_role(text),
                    "evidence": peripheral.get("evidence") or "",
                }
            )
    grouped: dict[str, dict[str, Any]] = {}
    for pin in pins:
        text = json.dumps(pin, ensure_ascii=False).upper()
        signal = str(pin.get("signal") or pin.get("net") or pin.get("connected_to") or "")
        match = re.search(r"(USART\d+|UART\d+)", text)
        if not match:
            continue
        name = match.group(1)
        item = grouped.setdefault(name, {"source": "pins", "name": name, "pins": [], "role": _serial_role(text), "evidence": ""})
        item["pins"].append({"pin": pin.get("pin") or "", "signal": signal, "net": pin.get("net") or ""})
        if pin.get("evidence"):
            item["evidence"] = str(pin.get("evidence"))
    candidates.extend(grouped.values())
    return candidates[:12]


def _preferred_debug_serial(candidates: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not candidates:
        return None
    for item in candidates:
        text = json.dumps(item, ensure_ascii=False).upper()
        if any(key in text for key in ("DEBUG", "LOG", "PRINTF", "调试", "日志")):
            return {**item, "status": "candidate"}
    return {**candidates[0], "status": "candidate", "note": "未发现明确 debug/log 标记，暂列为候选；需要人工确认。"}


def _serial_role(text: str) -> str:
    if any(key in text for key in ("DEBUG", "LOG", "PRINTF", "调试", "日志")):
        return "debug_log"
    if any(key in text for key in ("AT", "ESP", "MODEM", "WIFI")):
        return "module_protocol"
    return "unknown"


def _open_questions(chip: str, package: str, serial_candidates: list[dict[str, Any]], debug_serial: dict[str, Any] | None) -> list[str]:
    questions = []
    if not chip or chip == "UNKNOWN":
        questions.append("确认目标 MCU 具体型号。")
    if not package or package == "UNKNOWN":
        questions.append("确认目标 MCU 封装。")
    questions.append("确认系统时钟源：HSE/HSI/LSE、晶振频率、PLL 目标频率。")
    questions.append("确认下载和复位方式：ST-Link/SWD、DFU、UART Bootloader 或其他。")
    if not serial_candidates:
        questions.append("确认是否存在可用日志串口，以及实例、TX/RX 引脚和波特率。")
    elif not debug_serial or debug_serial.get("role") != "debug_log":
        questions.append("确认哪个串口用于调试日志，避免与业务模块串口冲突。")
    return questions


def _compact_records(value: Any, limit: int) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    rows = [item for item in value if isinstance(item, dict)]
    return rows[:limit]


def _read_json(path: Path | None) -> dict[str, Any]:
    if not path or not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _first_existing(*paths: Path) -> Path | None:
    for path in paths:
        if path.exists() and path.is_file():
            return path
    return None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _rel(path: Path | None, root: Path) -> str:
    if not path:
        return ""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)
