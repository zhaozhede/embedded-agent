from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import ProjectConfig
from .json_tools import dumps_pretty


def validate_inputs(
    config: ProjectConfig,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    output_path: Path,
) -> dict[str, Any]:
    pin_map = json.loads(pin_map_path.read_text(encoding="utf-8"))
    sdk_manifest = json.loads(sdk_manifest_path.read_text(encoding="utf-8"))
    sdk_index = json.loads(sdk_api_index_path.read_text(encoding="utf-8"))

    errors: list[str] = []
    warnings: list[str] = []

    pins = pin_map.get("pins", [])
    seen_pins: dict[str, dict[str, Any]] = {}
    for entry in pins:
        pin = _entry_pin(entry)
        signal = _entry_signal(entry)
        if not pin:
            warnings.append(f"pin entry missing pin name: {entry}")
            continue
        previous = seen_pins.get(pin)
        if previous:
            previous_signal = _entry_signal(previous)
            if _hard_role_conflict(previous, entry):
                previous_role = _entry_role(previous) or previous_signal
                current_role = _entry_role(entry) or signal
                errors.append(f"pin conflict: {pin} is assigned to both {previous_role} and {current_role}")
            elif signal and previous_signal and _normalize_token(signal) != _normalize_token(previous_signal):
                warnings.append(
                    f"pin duplicate: {pin} has multiple labels ({previous_signal}, {signal}); "
                    "treating as alternate function or connector alias"
                )
        elif signal:
            seen_pins[pin] = entry

    chip_token = config.target_chip.lower().replace("-", "").replace("_", "")
    indexed_paths = " ".join(
        sdk_index.get("headers", [])[:2000]
        + sdk_index.get("sources", [])[:2000]
        + [sdk_manifest.get("sdk_path", ""), sdk_manifest.get("sdk_name", "")]
    ).lower().replace("-", "").replace("_", "")
    if chip_token and chip_token not in indexed_paths:
        warnings.append(
            f"target chip {config.target_chip} was not directly found in indexed SDK paths; continue with SDK API evidence"
        )

    if not sdk_index.get("functions") and not sdk_index.get("macros"):
        warnings.append("SDK API index contains no functions or macros")

    report = {
        "target": {
            "vendor": config.target_vendor,
            "chip": config.target_chip,
            "package": config.target_package,
        },
        "pin_count": len(pins),
        "errors": errors,
        "warnings": warnings,
        "status": "failed" if errors else "passed",
    }
    output_path.write_text(dumps_pretty(report), encoding="utf-8")
    if errors:
        raise RuntimeError(f"input validation failed: {errors}")
    return report


def _entry_pin(entry: dict[str, Any]) -> str:
    for key in ("pin", "mcu_pin", "pad", "name"):
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _entry_signal(entry: dict[str, Any]) -> str:
    for key in ("signal", "function", "peripheral_signal", "net"):
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _entry_role(entry: dict[str, Any]) -> str:
    for key in ("circuit_role", "role", "type", "interface"):
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _hard_role_conflict(previous: dict[str, Any], current: dict[str, Any]) -> bool:
    previous_role = _normalize_role(_entry_role(previous))
    current_role = _normalize_role(_entry_role(current))
    if not previous_role or not current_role or previous_role == current_role:
        return False
    hard_roles = {"LED", "KEY", "RESET", "BOOT", "POWER", "OSC"}
    return previous_role in hard_roles and current_role in hard_roles


def _normalize_role(value: str) -> str:
    token = _normalize_token(value)
    aliases = {
        "BUTTON": "KEY",
        "USERKEY": "KEY",
        "USERBUTTON": "KEY",
        "LEDOUTPUT": "LED",
        "POWERLED": "LED",
        "CRYSTAL": "OSC",
        "CLOCK": "OSC",
    }
    return aliases.get(token, token)


def _normalize_token(value: str) -> str:
    return "".join(ch for ch in value.upper() if ch.isalnum())
