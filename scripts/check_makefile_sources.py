#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _makefile_has_glob(makefile: str, rel: str) -> bool:
    patterns = (
        "Src/%.c",
        "Src/modules/%.c",
        "$(wildcard Src/*.c)",
        "$(wildcard Src/**/*.c)",
        "$(wildcard Src/modules/*.c)",
        "find Src",
    )
    if any(pattern in makefile for pattern in patterns):
        return True
    return rel in makefile or f"./{rel}" in makefile


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 Makefile 是否覆盖 Src 下新增源文件")
    parser.add_argument("project", nargs="?", default=".", help="STM32 工程目录")
    parser.add_argument("--out", help="报告输出路径")
    args = parser.parse_args()

    project = Path(args.project).resolve()
    makefile_path = project / "Makefile"
    makefile = _read_text(makefile_path)
    findings: list[dict[str, Any]] = []

    if not makefile:
        findings.append({"kind": "missing_makefile", "message": "缺少 Makefile"})
    for src in sorted((project / "Src").rglob("*.c")) if (project / "Src").exists() else []:
        rel = src.relative_to(project).as_posix()
        if not _makefile_has_glob(makefile, rel):
            findings.append({"kind": "missing_source", "path": rel, "message": "Makefile 未覆盖该源文件"})
    include_dirs = sorted(path.relative_to(project).as_posix() for path in (project / "Inc").rglob("*") if path.is_dir()) if (project / "Inc").exists() else []
    for inc in include_dirs:
        if inc not in makefile and not re.search(r"-I\s*Inc\b", makefile):
            findings.append({"kind": "missing_include_dir", "path": inc, "message": "Makefile 可能未包含该头文件目录"})

    report: dict[str, Any] = {
        "ok": not findings,
        "project": str(project),
        "makefile": str(makefile_path) if makefile_path.exists() else "",
        "findings": findings,
    }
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
