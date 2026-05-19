from __future__ import annotations

import json
import os
import re
import shutil
import tarfile
import time
import zipfile
from pathlib import Path
from typing import Any

from .json_tools import dumps_pretty


CUBEMX_BASE_DIR = "base_project/cubemx"
CUBEMX_RAW_UPLOAD_DIR = "uploads/cubemx_project"
CUBEMX_MANIFEST_NAME = "cubemx_project_manifest.json"
CUBEMX_IOC_SUMMARY_NAME = "cubemx_ioc_summary.json"
CUBEMX_PROJECT_BASE_NAME = "project_base.json"
CUBEMX_IOC_SUMMARY_SCHEMA_VERSION = 2


def cubemx_base_dir(output_dir: Path) -> Path:
    return output_dir / CUBEMX_BASE_DIR


def cubemx_project_manifest_path(output_dir: Path) -> Path:
    return output_dir / "base_project" / CUBEMX_MANIFEST_NAME


def cubemx_ioc_summary_path(output_dir: Path) -> Path:
    return output_dir / "base_project" / CUBEMX_IOC_SUMMARY_NAME


def project_base_path(output_dir: Path) -> Path:
    return output_dir / "base_project" / CUBEMX_PROJECT_BASE_NAME


def has_cubemx_base_project(output_dir: Path) -> bool:
    base = cubemx_base_dir(output_dir)
    manifest = cubemx_project_manifest_path(output_dir)
    return base.exists() and manifest.exists()


def project_base_for_output(output_dir: Path) -> dict[str, Any]:
    path = project_base_path(output_dir)
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    return {
        "schema_version": 1,
        "type": "template",
        "source": "embedded-agent",
        "path": "",
        "project_root": "",
        "toolchain": "template",
        "manifest_path": "",
        "ioc_summary_path": "",
        "note": "默认推荐上传 CubeMX Makefile/CMake 工程作为基座；当前未上传可用工程，使用 embedded-agent 内置模板兜底。",
    }


def save_cubemx_project_files(workspace_root: Path, output_dir: Path, files: list[tuple[str, bytes]]) -> dict[str, Any]:
    if not files:
        raise ValueError("missing CubeMX project files")
    raw_dir = workspace_root / CUBEMX_RAW_UPLOAD_DIR
    base_dir = cubemx_base_dir(output_dir)
    staging_dir = output_dir / "base_project" / ".cubemx_staging"
    raw_staging_dir = output_dir / "base_project" / ".cubemx_raw_staging"
    for path in (staging_dir, raw_staging_dir):
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True, exist_ok=True)

    saved: list[str] = []
    extracted_archives: list[str] = []
    try:
        for filename, data in files:
            safe_rel = _safe_relative_upload_path(filename)
            raw_target = raw_staging_dir / safe_rel
            raw_target.parent.mkdir(parents=True, exist_ok=True)
            raw_target.write_bytes(data)
            saved.append((Path(CUBEMX_RAW_UPLOAD_DIR) / safe_rel).as_posix())
            if _is_supported_archive(raw_target):
                _extract_archive(raw_target, staging_dir)
                extracted_archives.append((Path(CUBEMX_RAW_UPLOAD_DIR) / safe_rel).as_posix())
            else:
                target = staging_dir / safe_rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)

        project_root = _select_project_root(staging_dir)
        if project_root is None:
            return _rejected_cubemx_upload_result(
                output_dir,
                saved=saved,
                extracted_archives=extracted_archives,
                blockers=["未在上传内容中找到 CubeMX 工程文件。请上传 CubeMX 生成的 Makefile/CMake 工程压缩包。"],
            )

        manifest = build_cubemx_project_manifest(project_root)
        ioc_summary = build_ioc_summary(project_root)
        if not manifest["usable_as_base"]:
            return _rejected_cubemx_upload_result(
                output_dir,
                saved=saved,
                extracted_archives=extracted_archives,
                blockers=manifest["blockers"],
                warnings=manifest["warnings"],
                manifest=manifest,
                ioc_summary=ioc_summary,
            )

        if raw_dir.exists():
            shutil.rmtree(raw_dir)
        raw_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(raw_staging_dir, raw_dir)
        if base_dir.exists():
            shutil.rmtree(base_dir)
        shutil.copytree(project_root, base_dir, ignore=_copy_ignore)

        manifest = build_cubemx_project_manifest(base_dir)
        ioc_summary = build_ioc_summary(base_dir)
        project_base = build_project_base(output_dir, manifest, ioc_summary)
        manifest_path = cubemx_project_manifest_path(output_dir)
        ioc_path = cubemx_ioc_summary_path(output_dir)
        project_base_file = project_base_path(output_dir)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(dumps_pretty(manifest), encoding="utf-8")
        ioc_path.write_text(dumps_pretty(ioc_summary), encoding="utf-8")
        project_base_file.write_text(dumps_pretty(project_base), encoding="utf-8")
        return {
            "status": "ready",
            "saved": saved,
            "extracted_archives": extracted_archives,
            "project_base": project_base,
            "manifest": manifest,
            "ioc_summary": ioc_summary,
            "warnings": manifest["warnings"],
            "blockers": manifest["blockers"],
            "replaced_existing_base": True,
        }
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)
        shutil.rmtree(raw_staging_dir, ignore_errors=True)


def _rejected_cubemx_upload_result(
    output_dir: Path,
    *,
    saved: list[str],
    extracted_archives: list[str],
    blockers: list[str],
    warnings: list[str] | None = None,
    manifest: dict[str, Any] | None = None,
    ioc_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    warnings = warnings or []
    return {
        "status": "incomplete",
        "saved": saved,
        "extracted_archives": extracted_archives,
        "project_base": project_base_for_output(output_dir),
        "manifest": manifest
        or {
            "schema_version": 1,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "usable_as_base": False,
            "toolchain": "unknown",
            "file_count": 0,
            "files": [],
            "blockers": blockers,
            "warnings": warnings,
        },
        "ioc_summary": ioc_summary or {"schema_version": 1, "available": False, "ioc_files": []},
        "warnings": warnings,
        "blockers": blockers,
        "replaced_existing_base": False,
    }


def build_project_base(output_dir: Path, manifest: dict[str, Any], ioc_summary: dict[str, Any]) -> dict[str, Any]:
    usable = bool(manifest.get("usable_as_base"))
    return {
        "schema_version": 1,
        "type": "cubemx_project" if usable else "template",
        "source": "cubemx",
        "path": cubemx_base_dir(output_dir).as_posix() if usable else "",
        "project_root": cubemx_base_dir(output_dir).as_posix() if usable else "",
        "toolchain": manifest.get("toolchain", "unknown") if usable else "template",
        "ioc_path": manifest.get("ioc_files", [""])[0] if manifest.get("ioc_files") else "",
        "manifest_path": cubemx_project_manifest_path(output_dir).as_posix(),
        "ioc_summary_path": cubemx_ioc_summary_path(output_dir).as_posix(),
        "usable_as_base": usable,
        "blockers": manifest.get("blockers", []),
        "warnings": manifest.get("warnings", []),
        "note": (
            "已上传可用 CubeMX Makefile/CMake 工程，工程生成阶段优先复制该工程作为 stm32_project 基座。"
            if usable
            else "已上传 CubeMX 资料，但未检测到可用 Makefile/CMake 工程；本次不会替代内置模板。"
        ),
    }


def build_cubemx_project_manifest(project_root: Path) -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    for path in sorted(project_root.rglob("*")):
        if not path.is_file() or any(part in {".git", "build", "Debug", "Release", "__pycache__"} for part in path.relative_to(project_root).parts):
            continue
        rel = path.relative_to(project_root).as_posix()
        files.append({"path": rel, "bytes": path.stat().st_size, "kind": _kind(path)})
    paths = [item["path"] for item in files]
    makefiles = [path for path in paths if Path(path).name == "Makefile"]
    cmake_files = [path for path in paths if Path(path).name == "CMakeLists.txt"]
    ioc_files = [path for path in paths if path.lower().endswith(".ioc")]
    linker_files = [path for path in paths if path.lower().endswith(".ld")]
    startup_files = [path for path in paths if re.search(r"startup_.*\.(s|S)$", path)]
    hal_conf_files = [path for path in paths if re.search(r"stm32.*_hal_conf\.h$", Path(path).name, re.IGNORECASE)]
    source_roots = [root for root in ("Core/Src", "Src") if (project_root / root).exists()]
    include_roots = [root for root in ("Core/Inc", "Inc") if (project_root / root).exists()]
    toolchain = "makefile" if makefiles else "cmake" if cmake_files else "unknown"
    blockers: list[str] = []
    warnings: list[str] = []
    if toolchain == "unknown":
        blockers.append("未检测到 Makefile 或 CMakeLists.txt。请在 CubeMX 中选择 Makefile/CMake 生成工程后再上传。")
    if not ioc_files:
        warnings.append("未检测到 .ioc 文件；可以继续使用工程文件，但 CubeMX 配置摘要不可用。")
    if not source_roots:
        blockers.append("未检测到 Core/Src 或 Src 源码目录。")
    if not include_roots:
        blockers.append("未检测到 Core/Inc 或 Inc 头文件目录。")
    if not linker_files:
        warnings.append("未检测到 GCC 链接脚本 .ld；请确认工程能用本机工具链构建。")
    if not startup_files:
        warnings.append("未检测到 startup 汇编文件；请确认工程包完整。")
    if not hal_conf_files:
        warnings.append("未检测到 stm32*_hal_conf.h；请确认 CubeMX 工程包完整。")
    return {
        "schema_version": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "project_root": str(project_root),
        "toolchain": toolchain,
        "usable_as_base": not blockers and toolchain in {"makefile", "cmake"},
        "file_count": len(files),
        "files": files[:2000],
        "makefiles": makefiles,
        "cmake_files": cmake_files,
        "ioc_files": ioc_files,
        "source_roots": source_roots,
        "include_roots": include_roots,
        "linker_files": linker_files,
        "startup_files": startup_files,
        "hal_conf_files": hal_conf_files,
        "blockers": blockers,
        "warnings": warnings,
        "rule": "CubeMX 工程必须是 Makefile 或 CMake 工程。CubeIDE/Keil/IAR 工程若没有 Makefile/CMake，暂不作为代码生成基座。",
    }


def build_ioc_summary(project_root: Path) -> dict[str, Any]:
    ioc_files = sorted(project_root.rglob("*.ioc"))
    if not ioc_files:
        return {"schema_version": CUBEMX_IOC_SUMMARY_SCHEMA_VERSION, "available": False, "ioc_files": []}
    ioc = ioc_files[0]
    values: dict[str, str] = {}
    try:
        for line in ioc.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" not in line or line.strip().startswith("#"):
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
            if key and len(values) < 1200:
                values[key] = value
    except OSError:
        values = {}
    interesting_prefixes = (
        "Mcu.",
        "ProjectManager.",
        "RCC.",
        "SYS.",
        "USART",
        "UART",
        "SPI",
        "I2C",
        "TIM",
        "ADC",
        "DMA",
        "NVIC.",
    )
    interesting = {
        key: value
        for key, value in values.items()
        if key.startswith(interesting_prefixes) or re.match(r"P[A-K]\d+", key)
    }
    pins = _ioc_pins(values)
    dma = _ioc_dma(values)
    nvic = _ioc_nvic(values)
    generated_init = _generated_init_config(project_root)
    peripherals = _ioc_peripherals(values, pins, dma, nvic, generated_init)
    summary_lines = _ioc_summary_lines(peripherals, pins, dma, nvic)
    return {
        "schema_version": CUBEMX_IOC_SUMMARY_SCHEMA_VERSION,
        "available": True,
        "path": ioc.relative_to(project_root).as_posix(),
        "mcu": {
            "name": values.get("Mcu.Name") or values.get("Mcu.IP0") or "",
            "family": values.get("Mcu.Family") or "",
            "package": values.get("Mcu.Package") or "",
        },
        "project_manager": {
            key.removeprefix("ProjectManager."): value
            for key, value in values.items()
            if key.startswith("ProjectManager.")
        },
        "peripherals": peripherals,
        "pins": pins,
        "dma": dma,
        "nvic": nvic,
        "generated_init": generated_init,
        "summary_lines": summary_lines,
        "interesting": interesting,
    }


def compact_ioc_summary(summary: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(summary, dict) or not summary.get("available"):
        return {"available": False}
    return {
        "available": True,
        "path": summary.get("path", ""),
        "mcu": summary.get("mcu", {}),
        "peripherals": summary.get("peripherals", []),
        "pins": summary.get("pins", []),
        "dma": summary.get("dma", []),
        "nvic": summary.get("nvic", []),
        "generated_init": summary.get("generated_init", []),
        "summary_lines": summary.get("summary_lines", []),
    }


def _ioc_pins(values: dict[str, str]) -> list[dict[str, str]]:
    pins: list[dict[str, str]] = []
    for key, signal in sorted(values.items()):
        match = re.match(r"^(P[A-K]\d{1,2})\.Signal$", key)
        if not match:
            continue
        pin = match.group(1)
        record = {
            "pin": pin,
            "signal": signal,
            "mode": values.get(f"{pin}.Mode", ""),
            "label": values.get(f"{pin}.GPIO_Label", ""),
            "pull": values.get(f"{pin}.GPIO_PuPd", ""),
            "speed": values.get(f"{pin}.GPIO_Speed", ""),
        }
        pins.append({k: v for k, v in record.items() if v})
    return pins


def _ioc_dma(values: dict[str, str]) -> list[dict[str, str]]:
    request_names: dict[str, str] = {}
    for key, value in values.items():
        match = re.match(r"^Dma\.Request(\d+)$", key)
        if match:
            request_names[match.group(1)] = value

    records: dict[tuple[str, str], dict[str, str]] = {}
    for key, value in values.items():
        match = re.match(r"^Dma\.([A-Za-z0-9_]+)\.(\d+)\.([A-Za-z0-9_]+)$", key)
        if not match:
            continue
        request, index, field = match.groups()
        record = records.setdefault((request, index), {"request": request, "index": index})
        record[field[0].lower() + field[1:]] = value

    result: list[dict[str, str]] = []
    for (request, index), record in sorted(records.items()):
        if request_names.get(index):
            record["request"] = request_names[index]
        result.append(record)
    return result


def _ioc_nvic(values: dict[str, str]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for key, value in sorted(values.items()):
        match = re.match(r"^NVIC\.([A-Za-z0-9_]+_IRQn)$", key)
        if not match:
            continue
        enabled = str(value).split("\\:", 1)[0].lower() == "true"
        result.append({"irq": match.group(1), "enabled": enabled, "raw": value})
    return result


def _ioc_peripherals(
    values: dict[str, str],
    pins: list[dict[str, str]],
    dma: list[dict[str, str]],
    nvic: list[dict[str, Any]],
    generated_init: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    names = sorted(
        {
            value
            for key, value in values.items()
            if re.match(r"^Mcu\.IP\d+$", key) and value not in {"DMA", "NVIC", "RCC", "SYS"}
        }
    )
    pin_by_peripheral: dict[str, list[dict[str, str]]] = {}
    for pin in pins:
        signal = str(pin.get("signal") or "")
        peripheral = signal.split("_", 1)[0]
        if peripheral:
            pin_by_peripheral.setdefault(peripheral, []).append(pin)

    dma_by_peripheral: dict[str, list[dict[str, str]]] = {}
    for record in dma:
        peripheral = str(record.get("request") or "").split("_", 1)[0]
        if peripheral:
            dma_by_peripheral.setdefault(peripheral, []).append(record)

    nvic_enabled = {str(item.get("irq") or "").removesuffix("_IRQn"): bool(item.get("enabled")) for item in nvic}
    generated_by_peripheral: dict[str, dict[str, str]] = {}
    for item in generated_init or []:
        peripheral = str(item.get("peripheral") or "")
        config = item.get("config") if isinstance(item.get("config"), dict) else {}
        if peripheral and config:
            generated_by_peripheral.setdefault(peripheral, {}).update({str(key): str(value) for key, value in config.items()})

    peripherals: list[dict[str, Any]] = []
    for name in names:
        params = values.get(f"{name}.IPParameters", "")
        param_names = [part for part in params.split(",") if part]
        config = {param: values.get(f"{name}.{param}", "") for param in param_names if values.get(f"{name}.{param}", "")}
        for key, value in sorted(generated_by_peripheral.get(name, {}).items()):
            config.setdefault(key, value)
        peripherals.append(
            {
                "name": name,
                "config": config,
                "pins": pin_by_peripheral.get(name, []),
                "dma": dma_by_peripheral.get(name, []),
                "nvic_enabled": nvic_enabled.get(name, False),
            }
        )
    return peripherals


def _generated_init_config(project_root: Path) -> list[dict[str, Any]]:
    candidates: list[Path] = []
    for relative in ("Core/Src/usart.c", "Src/usart.c", "Core/Src/uart.c", "Src/uart.c", "Core/Src/i2c.c", "Src/i2c.c"):
        path = project_root / relative
        if path.exists():
            candidates.append(path)
    for pattern in ("*usart*.c", "*uart*.c", "*i2c*.c"):
        for path in sorted(project_root.rglob(pattern)):
            if path.is_file() and path not in candidates and not any(part in {"Drivers", "Middlewares", "build", "Debug", "Release"} for part in path.relative_to(project_root).parts):
                candidates.append(path)

    records: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for path in candidates:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for match in re.finditer(r"\b(h(?:uart|usart|lpuart|i2c)\w*)\.Instance\s*=\s*([A-Z0-9_]+)\s*;", text):
            handle, peripheral = match.groups()
            next_match = re.search(r"\bh(?:uart|usart|lpuart|i2c)\w*\.Instance\s*=", text[match.end() :])
            block_end = match.end() + next_match.start() if next_match else min(len(text), match.end() + 2500)
            block = text[match.start() : block_end]
            config: dict[str, str] = {}
            for field_match in re.finditer(rf"\b{re.escape(handle)}\.Init\.([A-Za-z0-9_]+)\s*=\s*([^;]+);", block):
                field, value = field_match.groups()
                if field not in {"BaudRate", "ClockSpeed", "Timing", "Mode", "WordLength", "StopBits", "Parity", "DataWidth"}:
                    continue
                config[field] = re.sub(r"\s+", " ", value.strip())
            key = (peripheral, path.relative_to(project_root).as_posix())
            if config and key not in seen:
                seen.add(key)
                records.append(
                    {
                        "peripheral": peripheral,
                        "handle": handle,
                        "source": path.relative_to(project_root).as_posix(),
                        "config": config,
                    }
                )
    return records


def _ioc_summary_lines(
    peripherals: list[dict[str, Any]],
    _pins: list[dict[str, str]],
    _dma: list[dict[str, str]],
    _nvic: list[dict[str, Any]],
) -> list[str]:
    lines: list[str] = []
    for peripheral in peripherals:
        parts = [str(peripheral.get("name") or "")]
        config = peripheral.get("config") if isinstance(peripheral.get("config"), dict) else {}
        if config:
            parts.append("配置 " + ", ".join(f"{key}={value}" for key, value in sorted(config.items())))
        pins = peripheral.get("pins") if isinstance(peripheral.get("pins"), list) else []
        if pins:
            parts.append("引脚 " + ", ".join(f"{pin.get('pin')}={pin.get('signal')}" for pin in pins))
        dma = peripheral.get("dma") if isinstance(peripheral.get("dma"), list) else []
        if dma:
            parts.append(
                "DMA "
                + ", ".join(
                    f"{item.get('request')}->{item.get('instance')}({item.get('direction')})"
                    for item in dma
                )
            )
        if peripheral.get("nvic_enabled"):
            parts.append("NVIC 已启用")
        lines.append("；".join(part for part in parts if part))
    return lines


def _select_project_root(staging_dir: Path) -> Path | None:
    candidates: list[tuple[int, Path]] = []
    for path in [staging_dir, *[p for p in staging_dir.rglob("*") if p.is_dir()]]:
        score = 0
        if (path / "Makefile").exists():
            score += 100
        if (path / "CMakeLists.txt").exists():
            score += 90
        if list(path.glob("*.ioc")):
            score += 25
        if (path / "Core" / "Src").exists() or (path / "Src").exists():
            score += 20
        if score:
            candidates.append((score, path))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (-item[0], len(item[1].parts)))
    return candidates[0][1]


def _is_supported_archive(path: Path) -> bool:
    name = path.name.lower()
    return name.endswith(
        (
            ".zip",
            ".tar",
            ".tgz",
            ".tar.gz",
            ".tar.bz2",
            ".tbz",
            ".tbz2",
            ".tar.xz",
            ".txz",
        )
    )


def _extract_archive(archive_path: Path, dest: Path) -> None:
    name = archive_path.name.lower()
    if name.endswith(".zip"):
        _extract_zip(archive_path, dest)
        return
    if name.endswith((".tar", ".tgz", ".tar.gz", ".tar.bz2", ".tbz", ".tbz2", ".tar.xz", ".txz")):
        _extract_tar(archive_path, dest)
        return
    raise ValueError(f"不支持的 CubeMX 工程压缩包格式：{archive_path.name}")


def _extract_zip(zip_path: Path, dest: Path) -> None:
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            rel = _safe_relative_upload_path(info.filename)
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as src, target.open("wb") as out:
                shutil.copyfileobj(src, out)


def _extract_tar(tar_path: Path, dest: Path) -> None:
    with tarfile.open(tar_path) as archive:
        for member in archive.getmembers():
            if not member.isfile():
                continue
            rel = _safe_relative_upload_path(member.name)
            src = archive.extractfile(member)
            if src is None:
                continue
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with src, target.open("wb") as out:
                shutil.copyfileobj(src, out)


def _safe_relative_upload_path(value: str) -> Path:
    cleaned = str(value or "").replace("\\", "/").strip().lstrip("/")
    parts = [part for part in cleaned.split("/") if part not in {"", ".", ".."}]
    if not parts:
        raise ValueError("invalid CubeMX upload filename")
    safe_parts = [re.sub(r"[^A-Za-z0-9_.() -]+", "_", part)[:160] or "file" for part in parts]
    return Path(*safe_parts)


def _copy_ignore(_dir: str, names: list[str]) -> set[str]:
    return {name for name in names if name in {".git", "build", "Debug", "Release", "__pycache__"}}


def _kind(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".c", ".h", ".s", ".ld", ".ioc", ".txt", ".md", ".cmake"} or path.name in {"Makefile", "CMakeLists.txt"}:
        return "text"
    return "binary"
