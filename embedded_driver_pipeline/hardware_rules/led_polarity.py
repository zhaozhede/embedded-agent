from __future__ import annotations

from copy import deepcopy
from typing import Any


UNKNOWN_VALUES = {"", "unknown", "unk", "不确定", "未知", "none", "null", "-"}
SUPPLY_NETS = {
    "VCC",
    "VDD",
    "VDDA",
    "VDDD",
    "VDDIO",
    "3V3",
    "3.3V",
    "3V",
    "+3V3",
    "+3.3V",
    "5V",
    "5V0",
    "+5V",
    "VBUS",
    "VBAT",
}
GROUND_NETS = {"GND", "DGND", "AGND", "PGND", "0V"}


def apply_hardware_topology_rules(pin_map: dict[str, Any]) -> dict[str, Any]:
    """Apply board-independent electrical topology rules to parsed hardware facts."""
    result = deepcopy(pin_map)
    led_circuits = [item for item in result.get("led_circuits", []) if isinstance(item, dict)]
    if not led_circuits:
        return result

    corrections: dict[str, dict[str, str]] = {}
    for led in led_circuits:
        correction = _infer_led_polarity(led)
        if not correction:
            continue
        _apply_led_correction(led, correction)
        gpio_pin = _clean(led.get("gpio_pin"))
        if gpio_pin:
            corrections[gpio_pin.upper()] = correction

    if corrections:
        _apply_pin_active_levels(result.get("pins", []), corrections)
        _apply_circuit_active_levels(result.get("circuits", []), corrections)
    return result


def _infer_led_polarity(led: dict[str, Any]) -> dict[str, str] | None:
    gpio_pin = _clean(led.get("gpio_pin"))
    gpio_net = _clean(led.get("gpio_net"))
    anode_net = _clean(led.get("anode_net"))
    cathode_net = _clean(led.get("cathode_net"))
    refdes = _clean(led.get("refdes")) or "LED"
    resistor = _clean(led.get("series_resistor"))
    if not gpio_pin:
        return None

    if _is_supply_net(anode_net) and _same_or_unknown(cathode_net, gpio_net):
        path = _format_path([anode_net, refdes, resistor, f"GPIO {gpio_pin}"])
        return {
            "drive_polarity": "active_low",
            "on_level": "GPIO_LOW",
            "active_level": "low",
            "rule": "led_supply_to_gpio_sink",
            "reason": f"{path}，GPIO 低电平灌电流点亮",
        }

    if _same_or_unknown(anode_net, gpio_net) and _is_ground_net(cathode_net):
        path = _format_path([f"GPIO {gpio_pin}", resistor, refdes, cathode_net])
        return {
            "drive_polarity": "active_high",
            "on_level": "GPIO_HIGH",
            "active_level": "high",
            "rule": "led_gpio_source_to_ground",
            "reason": f"{path}，GPIO 高电平供电点亮",
        }

    return None


def _apply_led_correction(led: dict[str, Any], correction: dict[str, str]) -> None:
    previous = {
        "drive_polarity": str(led.get("drive_polarity", "")),
        "on_level": str(led.get("on_level", "")),
    }
    for key in ("drive_polarity", "on_level"):
        if _is_unknown(led.get(key)) or str(led.get(key)) == correction[key]:
            led[key] = correction[key]
    conflicts = {
        key: previous[key]
        for key in ("drive_polarity", "on_level")
        if previous[key] and previous[key] != correction[key] and not _is_unknown(previous[key])
    }
    led["topology_rule"] = {
        "rule": correction["rule"],
        "reason": correction["reason"],
        "previous": previous,
    }
    if conflicts:
        led["topology_rule"]["conflicts"] = conflicts
    evidence = _clean(led.get("evidence"))
    rule_evidence = f"硬件拓扑规则：{correction['reason']}。"
    led["evidence"] = f"{rule_evidence} 原始证据：{evidence}" if evidence else rule_evidence


def _apply_pin_active_levels(pins: Any, corrections: dict[str, dict[str, str]]) -> None:
    if not isinstance(pins, list):
        return
    for pin in pins:
        if not isinstance(pin, dict):
            continue
        pin_name = _clean(pin.get("pin")).upper()
        correction = corrections.get(pin_name)
        if not correction:
            continue
        if _looks_like_led_record(pin) and (_is_unknown(pin.get("active_level")) or pin.get("active_level") == correction["active_level"]):
            pin["active_level"] = correction["active_level"]
            pin["topology_rule"] = {
                "rule": correction["rule"],
                "reason": correction["reason"],
            }


def _apply_circuit_active_levels(circuits: Any, corrections: dict[str, dict[str, str]]) -> None:
    if not isinstance(circuits, list):
        return
    for circuit in circuits:
        if not isinstance(circuit, dict):
            continue
        pin_name = _clean(circuit.get("gpio_pin")).upper()
        correction = corrections.get(pin_name)
        if not correction:
            continue
        if _looks_like_led_record(circuit) and (
            _is_unknown(circuit.get("active_level")) or circuit.get("active_level") == correction["active_level"]
        ):
            circuit["active_level"] = correction["active_level"]
            circuit["topology_rule"] = {
                "rule": correction["rule"],
                "reason": correction["reason"],
            }


def _looks_like_led_record(item: dict[str, Any]) -> bool:
    haystack = " ".join(
        _clean(item.get(key))
        for key in ("type", "name", "signal", "net", "circuit_role", "connection", "evidence")
    ).upper()
    return "LED" in haystack or "发光二极管" in haystack or "指示灯" in haystack


def _same_or_unknown(left: str, right: str) -> bool:
    if not left or not right:
        return True
    return _normalize_net(left) == _normalize_net(right)


def _format_path(parts: list[str]) -> str:
    return " -> ".join(part for part in parts if part)


def _is_unknown(value: Any) -> bool:
    return _clean(value).lower() in UNKNOWN_VALUES


def _is_supply_net(value: str) -> bool:
    normalized = _normalize_net(value)
    return normalized in {_normalize_net(item) for item in SUPPLY_NETS}


def _is_ground_net(value: str) -> bool:
    normalized = _normalize_net(value)
    return normalized in {_normalize_net(item) for item in GROUND_NETS}


def _normalize_net(value: str) -> str:
    return _clean(value).upper().replace("_", "").replace("-", "").replace("+", "")


def _clean(value: Any) -> str:
    return str(value or "").strip()
