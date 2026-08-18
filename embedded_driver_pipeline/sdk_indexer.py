from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .json_tools import dumps_pretty
from .output_layout import sdk_api_index_path, sdk_manifest_path


SOURCE_EXTENSIONS = {".h", ".hpp", ".c", ".cpp", ".s", ".S"}
FUNCTION_RE = re.compile(
    r"^\s*(?:[A-Za-z_][\w\s\*]*?\s+)?([A-Za-z_]\w*)\s*\(([^;{}]*)\)\s*;",
    re.MULTILINE,
)
DEFINE_RE = re.compile(r"^\s*#define\s+([A-Za-z_]\w*)", re.MULTILINE)
FUNCTION_SKIP_NAMES = {
    "return",
    "SET_BIT",
    "CLEAR_BIT",
    "READ_BIT",
    "CLEAR_REG",
    "WRITE_REG",
    "READ_REG",
    "MODIFY_REG",
    "POSITION_VAL",
}


@dataclass(frozen=True)
class SdkArtifacts:
    manifest_path: Path
    api_index_path: Path


def index_sdk(sdk_path: Path, output_dir: Path, max_files: int, max_api_entries: int) -> SdkArtifacts:
    if not sdk_path.exists():
        raise FileNotFoundError(sdk_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    files = _walk_sdk(sdk_path, max_files)
    manifest = _build_manifest(sdk_path, files)
    api_index = _build_api_index(sdk_path, files, max_api_entries)

    manifest_path = sdk_manifest_path(output_dir)
    api_index_path = sdk_api_index_path(output_dir)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(dumps_pretty(manifest), encoding="utf-8")
    api_index_path.write_text(dumps_pretty(api_index), encoding="utf-8")
    return SdkArtifacts(manifest_path=manifest_path, api_index_path=api_index_path)


def sdk_stub_artifacts(output_dir: Path) -> SdkArtifacts:
    """本地未安装独立 ST SDK 时写入占位产物。

    CubeMX 工程基座自带 HAL/SDK（Drivers/ 目录），代码智能体直接读取工程内文件，
    不需要独立的 ST SDK 索引；此处生成空占位文件，保证下游上下文构造不受影响。
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = sdk_manifest_path(output_dir)
    api_index_path = sdk_api_index_path(output_dir)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        dumps_pretty(
            {
                "sdk_path": "",
                "sdk_name": "NONE",
                "components": [],
                "file_count_indexed": 0,
                "license_files": [],
                "package_files": [],
                "note": "本地未安装独立 ST SDK；CubeMX 工程基座自带 HAL/SDK，直接读取工程内 Drivers 目录。",
            }
        ),
        encoding="utf-8",
    )
    api_index_path.write_text(
        dumps_pretty(
            {
                "api_entries": [],
                "headers": [],
                "sources": [],
                "functions": [],
                "macros": [],
                "note": "本地未安装独立 ST SDK，未生成 API 索引。",
            }
        ),
        encoding="utf-8",
    )
    return SdkArtifacts(manifest_path=manifest_path, api_index_path=api_index_path)


def _walk_sdk(sdk_path: Path, max_files: int) -> list[Path]:
    ignored = {".git", ".github", "__pycache__", "build", "cmake-build-debug"}
    result: list[Path] = []
    for path in sdk_path.rglob("*"):
        if len(result) >= max_files:
            break
        if any(part in ignored for part in path.parts):
            continue
        if path.is_file():
            result.append(path)
    return result


def _build_manifest(sdk_path: Path, files: list[Path]) -> dict[str, Any]:
    relative = [path.relative_to(sdk_path).as_posix() for path in files]
    license_files = [p for p in relative if "license" in p.lower() or "copying" in p.lower()]
    package_files = [p for p in relative if Path(p).name.lower() in {"package.xml", "README.md".lower(), "release_notes.html"}]
    components = sorted({Path(p).parts[0] for p in relative if len(Path(p).parts) > 1})[:100]
    return {
        "sdk_path": str(sdk_path),
        "sdk_name": sdk_path.name,
        "components": components,
        "file_count_indexed": len(files),
        "license_files": license_files[:50],
        "package_files": package_files[:50],
    }


def _build_api_index(sdk_path: Path, files: list[Path], max_api_entries: int) -> dict[str, Any]:
    headers: list[str] = []
    sources: list[str] = []
    examples: list[dict[str, str]] = []
    build_files: list[str] = []
    functions: list[dict[str, str]] = []
    macros: list[dict[str, str]] = []

    for path in files:
        rel = path.relative_to(sdk_path).as_posix()
        suffix = path.suffix
        lowered = rel.lower()
        if suffix in {".h", ".hpp"}:
            headers.append(rel)
        if suffix in {".c", ".cpp", ".s", ".S"}:
            sources.append(rel)
        if "example" in lowered and path.name.lower() in {"main.c", "readme.txt", "readme.md"}:
            examples.append({"path": rel, "kind": path.name})
        if path.name in {"Makefile", "CMakeLists.txt"} or suffix in {".mk", ".cmake"}:
            build_files.append(rel)
        if suffix in SOURCE_EXTENSIONS and len(functions) < max_api_entries:
            text = _safe_read(path)
            for name, _args in FUNCTION_RE.findall(text):
                if name in FUNCTION_SKIP_NAMES:
                    continue
                if len(functions) >= max_api_entries:
                    break
                functions.append({"name": name, "path": rel})
            for macro in DEFINE_RE.findall(text):
                if len(macros) >= max_api_entries:
                    break
                macros.append({"name": macro, "path": rel})

    return {
        "headers": headers[:1000],
        "sources": sources[:1000],
        "examples": examples[:500],
        "build_files": build_files[:500],
        "functions": _dedupe(functions)[:max_api_entries],
        "macros": _dedupe(macros)[:max_api_entries],
    }


def _safe_read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")[:200_000]
    except OSError:
        return ""


def _dedupe(items: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[tuple[str, str]] = set()
    output: list[dict[str, str]] = []
    for item in items:
        key = (item["name"], item["path"])
        if key not in seen:
            seen.add(key)
            output.append(item)
    return output
