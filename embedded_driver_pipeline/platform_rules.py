from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any


PACKAGE_ROOT = Path(__file__).resolve().parent
COMMON_CONTRACTS_DIR = PACKAGE_ROOT / "contracts"
COMMON_CODEGEN_SKILLS_DIR = PACKAGE_ROOT / "codegen_skills"
PLATFORMS_DIR = PACKAGE_ROOT / "platforms"
GENERIC_PLATFORM = "generic"

COMMON_CONTEXT_CONTRACT_FILES = (
    "power_contract.json",
    "resource_contract.json",
    "rtos_contract.json",
    "validation_contract.json",
)
PLATFORM_CONTEXT_CONTRACT_FILES = (
    "generation_contract.json",
    "requirements_contract.json",
    "cubemx_overlay_contract.json",
)


def platform_key(vendor: str | None = None, chip: str | None = None) -> str:
    value = f"{vendor or ''} {chip or ''}".lower()
    if "stm32" in value or "stmicro" in value or re.search(r"\bst\b", value):
        return "stm32"
    return GENERIC_PLATFORM


def platform_root(vendor: str | None = None, chip: str | None = None) -> Path:
    key = platform_key(vendor, chip)
    root = PLATFORMS_DIR / key
    if root.exists():
        return root
    return PLATFORMS_DIR / GENERIC_PLATFORM


def platform_contract_path(filename: str, vendor: str | None = None, chip: str | None = None) -> Path:
    root = platform_root(vendor, chip)
    candidate = root / "contracts" / filename
    if candidate.exists():
        return candidate
    generic = PLATFORMS_DIR / GENERIC_PLATFORM / "contracts" / filename
    if generic.exists():
        return generic
    if filename == "cubemx_overlay_contract.json":
        return root / "contracts" / filename
    return COMMON_CONTRACTS_DIR / filename


def iter_context_contract_paths(vendor: str | None = None, chip: str | None = None) -> list[tuple[str, Path]]:
    selected: dict[str, Path] = {}
    for name in COMMON_CONTEXT_CONTRACT_FILES:
        path = COMMON_CONTRACTS_DIR / name
        if path.exists():
            selected[name] = path
    for name in PLATFORM_CONTEXT_CONTRACT_FILES:
        root = platform_root(vendor, chip)
        candidate = root / "contracts" / name
        generic = PLATFORMS_DIR / GENERIC_PLATFORM / "contracts" / name
        legacy = COMMON_CONTRACTS_DIR / name
        if candidate.exists():
            selected[name] = candidate
        elif generic.exists():
            selected[name] = generic
        elif name != "cubemx_overlay_contract.json" and legacy.exists():
            selected[name] = legacy
    return [(name, selected[name]) for name in [*COMMON_CONTEXT_CONTRACT_FILES, *PLATFORM_CONTEXT_CONTRACT_FILES] if name in selected]


def platform_development_guide_path(vendor: str | None = None, chip: str | None = None) -> Path:
    candidate = platform_root(vendor, chip) / "knowledge" / "development_guide.md"
    if candidate.exists():
        return candidate
    return PLATFORMS_DIR / GENERIC_PLATFORM / "knowledge" / "development_guide.md"


def platform_display_name(vendor: str | None = None, chip: str | None = None) -> str:
    key = platform_key(vendor, chip)
    if key == "stm32":
        return "STM32"
    return "通用嵌入式平台"


@lru_cache(maxsize=8)
def load_codegen_skill_layers(platform: str) -> list[dict[str, Any]]:
    layers: list[dict[str, Any]] = []
    layers.extend(_load_skill_manifest(COMMON_CODEGEN_SKILLS_DIR / "manifest.json", COMMON_CODEGEN_SKILLS_DIR))
    platform_dir = PLATFORMS_DIR / platform / "codegen_skills"
    layers.extend(_load_skill_manifest(platform_dir / "manifest.json", platform_dir))
    return layers


def selected_codegen_skill_layers(vendor: str | None = None, chip: str | None = None) -> list[dict[str, Any]]:
    key = platform_key(vendor, chip)
    selected_ids = {"embedded_c"}
    target = f"{vendor or ''} {chip or ''}".lower()
    if key == "stm32" or "arm" in target or "cortex" in target:
        selected_ids.add("arm_cortex_m_cmsis")
    if key == "stm32":
        selected_ids.update({"stm32_hal_ll_cube", "stm32_resource_budget", "stm32_low_power", "stm32_rtos"})
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for layer in load_codegen_skill_layers(key):
        layer_id = str(layer.get("id") or "")
        if layer_id not in selected_ids or layer_id in seen:
            continue
        source_path = layer.get("source_path")
        if not isinstance(source_path, Path) or not source_path.exists():
            continue
        result.append(layer)
        seen.add(layer_id)
    return result


def _load_skill_manifest(manifest_path: Path, base_dir: Path) -> list[dict[str, Any]]:
    if not manifest_path.exists():
        return []
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    raw_layers = data.get("layers", [])
    if not isinstance(raw_layers, list):
        raise ValueError(f"codegen skills manifest must contain a layers list: {manifest_path}")
    layers: list[dict[str, Any]] = []
    for item in raw_layers:
        if not isinstance(item, dict):
            continue
        rel_path = item.get("path")
        if not isinstance(rel_path, str):
            continue
        source_path = base_dir / rel_path
        if not source_path.exists() or not source_path.is_file():
            continue
        entry = dict(item)
        entry["source_path"] = source_path
        layers.append(entry)
    return layers
