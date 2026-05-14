from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .json_tools import dumps_pretty


DEFAULT_ST_SDK_ROOT = Path("sdks/stm32/st_sdks")
DEFAULT_ST_CHIP_DATA_ROOT = Path("sdks/stm32/chip_data/chip-data")

CHIP_HEADER_RE = re.compile(r"^stm32[a-z0-9]+(?:x[a-z0-9]|xx|xxq|xg)?$", re.IGNORECASE)
DEFINE_RE = re.compile(r"defined\s*\(\s*(STM32[A-Z0-9x]+)\s*\)")

PART_NUMBER_LINE_RE = re.compile(
    r"/\*\s*#define\s+(STM32\w+)\s*\*/\s*/\*!<\s*(.+?)\s*\*/",
    re.IGNORECASE,
)
MEMORY_ALIASES = {
    "4": {"4"},
    "6": {"4", "6"},
    "8": {"8"},
    "b": {"8", "b"},
    "c": {"b", "c"},
    "d": {"c", "d"},
    "e": {"c", "d", "e"},
    "f": {"f"},
    "g": {"f", "g"},
}


@dataclass(frozen=True)
class StSdkFamily:
    family: str
    sdk_name: str
    sdk_path: str
    hal_driver_path: str | None
    cmsis_device_path: str | None
    startup_files: dict[str, str]
    linker_files: dict[str, str]
    available: bool = True


@dataclass(frozen=True)
class StChip:
    chip_id: str
    define_symbol: str
    family: str
    device_header_path: str
    sdk_name: str | None
    sdk_path: str | None
    hal_driver_path: str | None
    cmsis_device_path: str | None
    startup_path: str | None
    linker_path: str | None
    part_numbers: tuple[str, ...] | None = None
    orderable_part_numbers: tuple[str, ...] | None = None


@dataclass(frozen=True)
class StCatalog:
    generated_at: str
    sdk_root: str
    chip_data_root: str
    families: dict[str, StSdkFamily]
    chips: list[StChip]

    def to_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "sdk_root": self.sdk_root,
            "chip_data_root": self.chip_data_root,
            "families": {key: asdict(value) for key, value in sorted(self.families.items())},
            "chips": [asdict(chip) for chip in self.chips],
            "summary": {
                "family_count": len(self.families),
                "chip_count": len(self.chips),
                "downloaded_sdk_count": sum(1 for family in self.families.values() if family.available),
            },
        }

    def write(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dumps_pretty(self.to_dict()), encoding="utf-8")
        return path


@dataclass(frozen=True)
class ResolvedStChip:
    query: str
    chip: StChip
    confidence: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "confidence": self.confidence,
            "reason": self.reason,
            "chip": asdict(self.chip),
        }


def build_st_catalog(
    sdk_root: Path = DEFAULT_ST_SDK_ROOT,
    chip_data_root: Path = DEFAULT_ST_CHIP_DATA_ROOT,
) -> StCatalog:
    sdk_root = sdk_root.resolve()
    chip_data_root = chip_data_root.resolve()
    families = _scan_sdk_families(sdk_root)
    chip_headers = _scan_chip_headers(chip_data_root, families)
    chips = [_chip_from_header(path, families) for path in chip_headers]
    chips = sorted((chip for chip in chips if chip is not None), key=lambda item: (item.family, item.chip_id))
    return StCatalog(
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        sdk_root=str(sdk_root),
        chip_data_root=str(chip_data_root),
        families=families,
        chips=chips,
    )


def load_st_catalog(path: Path) -> StCatalog:
    data = json.loads(path.read_text(encoding="utf-8"))
    families = {
        key: StSdkFamily(**value)
        for key, value in data.get("families", {}).items()
    }
    chips = []
    for value in data.get("chips", []):
        normalized = {}
        for key, item in value.items():
            if key in {"part_numbers", "orderable_part_numbers"}:
                normalized[key] = tuple(item) if item else None
            else:
                normalized[key] = item
        if "orderable_part_numbers" not in normalized:
            normalized["orderable_part_numbers"] = _expand_orderable_part_numbers(normalized.get("part_numbers") or ())
        chips.append(StChip(**normalized))
    return StCatalog(
        generated_at=data.get("generated_at", ""),
        sdk_root=data.get("sdk_root", ""),
        chip_data_root=data.get("chip_data_root", ""),
        families=families,
        chips=chips,
    )


def resolve_st_chip(query: str, catalog: StCatalog) -> ResolvedStChip:
    normalized = _normalize_chip(query)
    if not normalized.startswith("stm32"):
        normalized = "stm32" + normalized

    exact = [chip for chip in catalog.chips if chip.chip_id == normalized]
    if exact:
        return ResolvedStChip(query=query, chip=exact[0], confidence="high", reason="exact CMSIS device match")

    scored: list[tuple[int, str, StChip]] = []
    for chip in catalog.chips:
        score, reason = _score_chip(normalized, chip.chip_id)
        if score > 0:
            scored.append((score, reason, chip))
    if not scored:
        raise ValueError(f"no downloaded ST chip entry matches {query}")

    scored.sort(key=lambda item: (-item[0], item[2].chip_id))
    score, reason, chip = scored[0]
    confidence = "high" if score >= 90 else "medium" if score >= 60 else "low"
    return ResolvedStChip(query=query, chip=chip, confidence=confidence, reason=reason)


def search_chips(catalog: StCatalog, query: str = "", family: str = "", limit: int = 200) -> list[StChip]:
    query_norm = _normalize_chip(query)
    if query_norm and not query_norm.startswith("stm32"):
        query_norm = "stm32" + query_norm
    family_norm = family.upper()
    scored: list[tuple[int, StChip]] = []
    for chip in catalog.chips:
        if family_norm and chip.family != family_norm:
            continue
        if not query_norm:
            scored.append((0, chip))
            continue
        score, _reason = _score_chip(query_norm, chip.chip_id)
        if score == 0 and chip.part_numbers:
            for pn in chip.part_numbers:
                if _normalize_chip(pn) == query_norm:
                    score = 96
                    break
        if score == 0:
            haystack = " ".join(
                [chip.chip_id, chip.define_symbol, chip.family, chip.sdk_name or "", chip.device_header_path]
            ).lower().replace("_", "").replace("-", "").replace("x", "")
            if query_norm not in haystack:
                if chip.part_numbers:
                    haystack = " ".join(chip.part_numbers).lower().replace("_", "").replace("-", "")
                    if query_norm in haystack:
                        score = 50
                if score == 0:
                    continue
            score = score or 30
        scored.append((score, chip))
    scored.sort(key=lambda item: -item[0])
    return [chip for _score, chip in scored[:limit]]


def _scan_sdk_families(sdk_root: Path) -> dict[str, StSdkFamily]:
    families: dict[str, StSdkFamily] = {}
    for sdk_path in sorted(sdk_root.glob("STM32Cube*")):
        if not sdk_path.is_dir():
            continue
        family = sdk_path.name.removeprefix("STM32Cube").upper()
        hal_path = _first(sdk_path.glob("Drivers/STM32*xx_HAL_Driver"))
        cmsis_path = _first(sdk_path.glob("Drivers/CMSIS/Device/ST/STM32*xx"))
        startup_files = _index_artifacts(sdk_path, "startup_stm32*.s", prefix="startup_")
        linker_files = _index_artifacts(sdk_path, "*FLASH.ld", suffix="_FLASH")
        families[family] = StSdkFamily(
            family=family,
            sdk_name=sdk_path.name,
            sdk_path=str(sdk_path),
            hal_driver_path=str(hal_path) if hal_path else None,
            cmsis_device_path=str(cmsis_path) if cmsis_path else None,
            startup_files=startup_files,
            linker_files=linker_files,
        )
    return families


def _scan_chip_headers(chip_data_root: Path, families: dict[str, StSdkFamily]) -> list[Path]:
    headers: dict[str, Path] = {}
    for header in chip_data_root.glob("cmsis-device-*/Include/stm32*.h"):
        if _is_chip_header(header):
            headers[header.stem.lower()] = header
    for family in families.values():
        cmsis_path = Path(family.cmsis_device_path) if family.cmsis_device_path else None
        if not cmsis_path:
            continue
        for header in cmsis_path.glob("Include/stm32*.h"):
            if _is_chip_header(header):
                headers.setdefault(header.stem.lower(), header)
    return sorted(headers.values())


def _chip_from_header(path: Path, families: dict[str, StSdkFamily]) -> StChip | None:
    chip_id = path.stem.lower()
    family = _family_from_chip_id(chip_id)
    if not family:
        return None
    define_symbol = _define_symbol(path, chip_id)
    sdk_family = families.get(family)
    startup_path = _artifact_for_chip(chip_id, sdk_family.startup_files if sdk_family else {})
    linker_path = _artifact_for_chip(chip_id, sdk_family.linker_files if sdk_family else {})
    part_numbers = _extract_part_numbers_for(chip_id, define_symbol, path)
    orderable_part_numbers = _expand_orderable_part_numbers(part_numbers)
    return StChip(
        chip_id=chip_id,
        define_symbol=define_symbol,
        family=family,
        device_header_path=str(path),
        sdk_name=sdk_family.sdk_name if sdk_family else None,
        sdk_path=sdk_family.sdk_path if sdk_family else None,
        hal_driver_path=sdk_family.hal_driver_path if sdk_family else None,
        cmsis_device_path=sdk_family.cmsis_device_path if sdk_family else None,
        startup_path=startup_path,
        linker_path=linker_path,
        part_numbers=part_numbers,
        orderable_part_numbers=orderable_part_numbers,
    )


def _is_chip_header(path: Path) -> bool:
    stem = path.stem.lower()
    if stem.startswith("system_"):
        return False
    if not CHIP_HEADER_RE.match(stem):
        return False
    family = _family_from_chip_id(stem).lower()
    return stem != f"stm32{family}xx"


def _define_symbol(path: Path, chip_id: str) -> str:
    aggregate = path.parent / f"stm32{_family_from_chip_id(chip_id).lower()}xx.h"
    if aggregate.exists():
        text = aggregate.read_text(encoding="utf-8", errors="ignore")
        for symbol in DEFINE_RE.findall(text):
            if symbol.lower() == chip_id:
                return symbol
    return _fallback_define_symbol(chip_id)


def _extract_part_numbers_for(chip_id: str, define_symbol: str, header_path: Path) -> tuple[str, ...]:
    family = _family_from_chip_id(chip_id)
    if not family:
        return ()
    aggregate = header_path.parent / f"stm32{family.lower()}xx.h"
    if not aggregate.exists():
        return ()
    text = aggregate.read_text(encoding="utf-8", errors="ignore")
    for match in PART_NUMBER_LINE_RE.finditer(text):
        define = match.group(1)
        parts_str = match.group(2)
        if define.upper() != define_symbol.upper():
            continue
        parts = [p.strip() for p in parts_str.replace(" and ", ",").split(",") if p.strip()]
        parts = [p for p in parts if re.match(r"^STM32\w{4,}$", p)]
        return tuple(sorted(set(parts)))
    return ()


def _expand_orderable_part_numbers(part_numbers: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    orderable: set[str] = set()
    for part in part_numbers:
        normalized = re.sub(r"[^A-Za-z0-9]", "", str(part)).upper()
        if not normalized.startswith("STM32"):
            continue
        if _looks_like_orderable_part(normalized):
            orderable.add(normalized)
            continue
        for suffix in _default_order_suffixes(normalized):
            orderable.add(normalized + suffix)
    return tuple(sorted(orderable))


def _looks_like_orderable_part(part: str) -> bool:
    return bool(re.match(r"^STM32[A-Z][0-9A-Z]{3,}[A-Z][0-9A-Z][A-Z][0-9X]$", part))


def _default_order_suffixes(part: str) -> tuple[str, ...]:
    match = re.match(r"^STM32[A-Z][0-9A-Z]{3,}([A-Z])([0-9A-Z])$", part)
    if not match:
        return ()
    pin_code = match.group(1)
    package_codes = _default_package_codes(pin_code)
    temperature_codes = ("6", "7")
    return tuple(f"{package}{temperature}" for package in package_codes for temperature in temperature_codes)


def _default_package_codes(pin_code: str) -> tuple[str, ...]:
    # Conservative STM32 package candidates used to present concrete selectable part numbers.
    # The CMSIS device headers only expose density buckets such as STM32F103xB, so the UI
    # offers common order-code suffixes while still mapping back to the correct CMSIS bucket.
    by_pin = {
        "F": ("P",),
        "G": ("U",),
        "K": ("U", "T"),
        "T": ("T",),
        "C": ("T", "U"),
        "R": ("T",),
        "V": ("T",),
        "Z": ("T",),
        "I": ("B",),
        "B": ("B",),
        "N": ("B",),
    }
    return by_pin.get(pin_code.upper(), ("T",))


def _fallback_define_symbol(chip_id: str) -> str:
    match = re.match(r"^(stm32[a-z0-9]+)x([a-z0-9]+)$", chip_id, re.IGNORECASE)
    if match:
        return f"{match.group(1).upper()}x{match.group(2).upper()}"
    if chip_id.endswith("xx"):
        return chip_id[:-2].upper() + "xx"
    return chip_id.upper()


def _family_from_chip_id(chip_id: str) -> str:
    match = re.match(r"^stm32([a-z]+[0-9]?)", chip_id, re.IGNORECASE)
    return match.group(1).upper() if match else ""


def _index_artifacts(root: Path, pattern: str, prefix: str = "", suffix: str = "") -> dict[str, str]:
    artifacts: dict[str, str] = {}
    for path in root.rglob(pattern):
        key = path.stem.lower()
        if prefix and key.startswith(prefix):
            key = key[len(prefix) :]
        if suffix and key.upper().endswith(suffix.upper()):
            key = key[: -len(suffix)]
        key = key.lower()
        previous = artifacts.get(key)
        if previous is None or _artifact_path_priority(path) < _artifact_path_priority(Path(previous)):
            artifacts[key] = str(path)
    return artifacts


def _artifact_for_chip(chip_id: str, artifacts: dict[str, str]) -> str | None:
    if not artifacts:
        return None
    if chip_id in artifacts:
        return artifacts[chip_id]
    base = _chip_base(chip_id)
    candidates = [(key, value) for key, value in artifacts.items() if _chip_base(key) == base]
    if not candidates:
        return None
    candidates.sort(key=lambda item: _artifact_rank(chip_id, item[0]))
    return candidates[0][1]


def _score_chip(query: str, chip_id: str) -> tuple[int, str]:
    if query == chip_id:
        return 100, "exact match"
    if chip_id.endswith("xx") and query.startswith(chip_id[:-2]):
        return 92, "generic xx family match"
    base = _chip_base(chip_id)
    if base and query.startswith(base):
        target_memory = _target_memory_code(query, base)
        chip_memory = _chip_memory_code(chip_id)
        if chip_memory and target_memory in MEMORY_ALIASES.get(chip_memory, {chip_memory}):
            return 95, f"part number memory code maps to {chip_id}"
        return 62, "same device line fallback"
    return 0, ""


def _artifact_rank(chip_id: str, artifact_key: str) -> tuple[int, str]:
    score, _reason = _score_chip(chip_id, artifact_key)
    return (-score, artifact_key)


def _chip_base(chip_id: str) -> str:
    match = re.match(r"^(stm32[a-z0-9]+?)(?:x[a-z0-9]+|xx|xxq|xg)$", chip_id, re.IGNORECASE)
    return match.group(1) if match else chip_id


def _chip_memory_code(chip_id: str) -> str:
    match = re.search(r"x([a-z0-9])(?:x|q)?$", chip_id, re.IGNORECASE)
    return match.group(1).lower() if match else ""


def _target_memory_code(query: str, base: str) -> str:
    if not query.startswith(base):
        return ""
    tail = query[len(base) :]
    if len(tail) >= 2:
        return tail[1].lower()
    return ""


def _normalize_chip(value: str) -> str:
    """Normalize a chip query, stripping package/temp suffixes like T6, H7."""
    v = re.sub(r"[^a-zA-Z0-9]", "", value).lower()
    # Strip known STM32 ordering suffixes: <package><temp> e.g. T6, H7, Y6, etc.
    return re.sub(r"[thuyvibnp][0-9x]$", "", v, flags=re.IGNORECASE)


def _first(paths: Any) -> Path | None:
    return next(iter(paths), None)


def _artifact_path_priority(path: Path) -> tuple[int, int, str]:
    normalized = path.as_posix().lower()
    toolchain = 0 if "/gcc/" in normalized else 1 if "/arm/" in normalized else 2 if "/iar/" in normalized else 3
    source = 0 if "/drivers/cmsis/device/" in normalized else 1 if "/source/templates/" in normalized else 2 if "/projects/" in normalized else 3
    return (toolchain, source, normalized)
