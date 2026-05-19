from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any


MCU_CAPABILITY_ROOT = Path(__file__).resolve().parent / "mcu_capabilities"
TEMPLATE_INDEX_PATH = Path(__file__).resolve().parent / "templates" / "template_index.json"


def infer_stm32_family(chip: str) -> str:
    value = str(chip or "").upper().replace("-", "").replace("_", "")
    match = re.search(r"STM32([A-Z]\d|[A-Z]{1,2}\d)", value)
    if not match:
        return ""
    family = match.group(1)
    if family.startswith("F1"):
        return "stm32f1"
    if family.startswith("F4"):
        return "stm32f4"
    if family.startswith("G0"):
        return "stm32g0"
    if family.startswith("H7"):
        return "stm32h7"
    if family.startswith("L4"):
        return "stm32l4"
    return f"stm32{family.lower()}"


def load_mcu_capability(vendor: str, chip: str) -> dict[str, Any]:
    vendor_key = str(vendor or "").lower()
    if "st" not in vendor_key and "stmicro" not in vendor_key and not str(chip or "").upper().startswith("STM32"):
        return _unknown_capability(vendor, chip)
    family = infer_stm32_family(chip)
    if not family:
        return _unknown_capability(vendor, chip)
    path = MCU_CAPABILITY_ROOT / "stm32" / f"{family}.json"
    if not path.exists():
        return {
            **_unknown_capability(vendor, chip),
            "family": family,
            "status": "missing_descriptor",
            "descriptor_path": str(path),
        }
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("family", family)
    data.setdefault("vendor", "STMicroelectronics")
    data.setdefault("chip_pattern", family.upper())
    return data


@lru_cache(maxsize=1)
def load_template_index() -> dict[str, Any]:
    if not TEMPLATE_INDEX_PATH.exists():
        return {"version": 1, "templates": []}
    data = json.loads(TEMPLATE_INDEX_PATH.read_text(encoding="utf-8"))
    if not isinstance(data.get("templates"), list):
        raise ValueError("template_index.json must contain a templates list")
    return data


def select_template_info(vendor: str, chip: str) -> dict[str, Any]:
    capability = load_mcu_capability(vendor, chip)
    family = str(capability.get("family") or "")
    templates = load_template_index().get("templates", [])
    for item in templates:
        if not isinstance(item, dict):
            continue
        families = [str(value).lower() for value in item.get("families", [])]
        if family.lower() in families:
            return dict(item)
    for item in templates:
        if not isinstance(item, dict):
            continue
        families = [str(value).lower() for value in item.get("families", [])]
        if any(value.endswith("*") and family.lower().startswith(value[:-1]) for value in families):
            return dict(item)
    return {
        "id": "",
        "status": "missing",
        "families": [family] if family else [],
        "note": "当前 MCU 系列没有匹配的本地模板；需要补充模板索引和最小工程模板。",
    }


def platform_context(vendor: str, chip: str) -> dict[str, Any]:
    capability = load_mcu_capability(vendor, chip)
    return {
        "mcu_capability": capability,
        "template": select_template_info(vendor, chip),
        "template_index_version": load_template_index().get("version", 1),
    }


def _unknown_capability(vendor: str, chip: str) -> dict[str, Any]:
    return {
        "version": 1,
        "vendor": vendor or "unknown",
        "family": "",
        "chip_pattern": chip or "unknown",
        "status": "unknown",
        "summary": "未识别 MCU 系列；代码智能体必须依赖项目资料和手册，不得套用 STM32 默认规则。",
        "required_user_checks": [
            "确认目标芯片、封装、Flash/RAM、启动文件和链接脚本。",
            "确认系统时钟源、调试接口、下载方式和日志串口。",
        ],
    }
