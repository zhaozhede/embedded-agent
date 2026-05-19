#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


def _files(root: Path) -> list[str]:
    result: list[str] = []
    if not root.exists():
        return result
    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(part in {".git", "build", "Debug", "Release", "__pycache__"} for part in path.relative_to(root).parts):
            continue
        result.append(path.relative_to(root).as_posix())
    return result


def analyze(root: Path) -> dict[str, Any]:
    paths = _files(root)
    makefiles = [path for path in paths if Path(path).name == "Makefile"]
    cmake_files = [path for path in paths if Path(path).name == "CMakeLists.txt"]
    ioc_files = [path for path in paths if path.lower().endswith(".ioc")]
    source_roots = [name for name in ("Core/Src", "Src") if (root / name).exists()]
    include_roots = [name for name in ("Core/Inc", "Inc") if (root / name).exists()]
    startup_files = [path for path in paths if re.search(r"startup_.*\.(s|S)$", path)]
    linker_files = [path for path in paths if path.lower().endswith(".ld")]
    hal_conf_files = [path for path in paths if re.search(r"stm32.*_hal_conf\.h$", Path(path).name, re.IGNORECASE)]
    blockers: list[str] = []
    warnings: list[str] = []
    if not root.exists():
        blockers.append("工程目录不存在")
    if not makefiles and not cmake_files:
        blockers.append("未检测到 Makefile 或 CMakeLists.txt。请在 CubeMX 中选择 Makefile/CMake 生成工程。")
    if not source_roots:
        blockers.append("未检测到 Core/Src 或 Src 源码目录")
    if not include_roots:
        blockers.append("未检测到 Core/Inc 或 Inc 头文件目录")
    if not ioc_files:
        warnings.append("未检测到 .ioc 文件，无法提供 CubeMX 配置摘要")
    if not startup_files:
        warnings.append("未检测到 startup 汇编文件")
    if not linker_files:
        warnings.append("未检测到 GCC .ld 链接脚本")
    if not hal_conf_files:
        warnings.append("未检测到 stm32*_hal_conf.h")
    toolchain = "makefile" if makefiles else "cmake" if cmake_files else "unknown"
    return {
        "ok": not blockers,
        "project": str(root),
        "toolchain": toolchain,
        "file_count": len(paths),
        "makefiles": makefiles,
        "cmake_files": cmake_files,
        "ioc_files": ioc_files,
        "source_roots": source_roots,
        "include_roots": include_roots,
        "startup_files": startup_files,
        "linker_files": linker_files,
        "hal_conf_files": hal_conf_files,
        "blockers": blockers,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 CubeMX 上传工程是否可作为 embedded-agent 工程基座")
    parser.add_argument("project", nargs="?", default=".", help="CubeMX 工程目录")
    parser.add_argument("--out", help="报告输出路径")
    args = parser.parse_args()
    report = analyze(Path(args.project).resolve())
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
