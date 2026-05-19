#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


TEXT_SUFFIXES = {".c", ".h", ".cpp", ".hpp", ".cc", ".hh", ".s", ".S", ".ld", ".mk", ".mak", ""}
SKIP_DIRS = {".git", "build", "ThirdParty", ".embedded_agent_codegen", "__pycache__"}
CONTROL_WORDS = {"if", "for", "while", "switch", "return", "sizeof"}


def _read_json(path: Path | None) -> dict[str, Any]:
    if not path or not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _iter_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_file() and (path.suffix in TEXT_SUFFIXES or path.name == "Makefile"):
            files.append(path)
    return sorted(files)


def _line_finding(path: Path, root: Path, line_no: int, kind: str, message: str, line: str) -> dict[str, Any]:
    return {
        "path": path.relative_to(root).as_posix(),
        "line": line_no,
        "kind": kind,
        "message": message,
        "snippet": line.strip()[:180],
    }


def _scan_file(path: Path, root: Path, budget: dict[str, Any]) -> list[dict[str, Any]]:
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return []
    findings: list[dict[str, Any]] = []
    malloc_allowed = bool(budget.get("malloc_allowed", False))
    scanf_allowed = bool(budget.get("scanf_allowed", False))
    printf_float_allowed = bool(budget.get("printf_float_allowed", False))
    recursion_allowed = bool(budget.get("recursion_allowed", False))
    vla_allowed = bool(budget.get("vla_allowed", False))
    context = ""
    brace_depth = 0
    function_name = ""
    function_calls: dict[str, list[int]] = {}
    function_defs: dict[str, int] = {}

    for idx, line in enumerate(lines, start=1):
        stripped = re.sub(r"//.*", "", line)
        if re.match(r"\s*(?:static\s+)?(?:inline\s+)?(?:[A-Za-z_]\w*[\s\*]+)+([A-Za-z_]\w*)\s*\([^;]*\)\s*\{", stripped):
            match = re.match(r"\s*(?:static\s+)?(?:inline\s+)?(?:[A-Za-z_]\w*[\s\*]+)+([A-Za-z_]\w*)\s*\([^;]*\)\s*\{", stripped)
            function_name = match.group(1) if match else ""
            if function_name in CONTROL_WORDS:
                function_name = ""
                continue
            function_defs[function_name] = idx
            context = "isr" if ("IRQHandler" in function_name or "Callback" in function_name) else "function"
            brace_depth = stripped.count("{") - stripped.count("}")
        elif brace_depth > 0:
            brace_depth += stripped.count("{") - stripped.count("}")
            if brace_depth <= 0:
                context = ""
                function_name = ""

        for called in re.findall(r"\b([A-Za-z_]\w*)\s*\(", stripped):
            if called not in CONTROL_WORDS and function_name:
                function_calls.setdefault(function_name, []).append(idx)

        if not malloc_allowed and re.search(r"\b(malloc|calloc|realloc|free)\s*\(", stripped):
            findings.append(_line_finding(path, root, idx, "dynamic_memory", "默认禁止动态内存", line))
        if not scanf_allowed and re.search(r"\b(f?scanf|sscanf)\s*\(", stripped):
            findings.append(_line_finding(path, root, idx, "scanf", "默认禁止 scanf 系列函数", line))
        if not printf_float_allowed and "_printf_float" in stripped:
            findings.append(_line_finding(path, root, idx, "printf_float", "默认禁止 printf float 支持", line))
        if re.search(r"\b(HAL_Delay)\s*\(", stripped):
            findings.append(_line_finding(path, root, idx, "blocking_delay", "禁止在生成工程中保留阻塞式 HAL_Delay", line))
        if re.search(r"\b(TODO|FIXME|stub|fake success|假成功|空实现)\b", stripped, re.IGNORECASE):
            findings.append(_line_finding(path, root, idx, "placeholder", "禁止 TODO/FIXME/空实现/假成功占位", line))
        if re.search(r"\b(sprintf|strcpy|strcat|gets)\s*\(", stripped):
            findings.append(_line_finding(path, root, idx, "unsafe_string", "禁止无界字符串函数", line))
        if context == "isr" and re.search(r"\b(printf|HAL_UART_Transmit)\s*\(", stripped):
            findings.append(_line_finding(path, root, idx, "blocking_in_isr", "ISR/callback 中禁止 printf 或阻塞 UART", line))
        if not vla_allowed and path.suffix in {".c", ".cpp", ".cc"} and re.search(r"\[[A-Za-z_]\w*\]\s*(?:=|;|,)", stripped):
            findings.append(_line_finding(path, root, idx, "vla_candidate", "疑似 VLA，默认禁止可变长数组", line))

    if not recursion_allowed:
        for name, def_line in function_defs.items():
            if name in function_calls:
                findings.append(_line_finding(path, root, def_line, "recursion_candidate", f"疑似递归调用：{name}", lines[def_line - 1]))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 STM32 工程中常见危险 C 用法")
    parser.add_argument("project", nargs="?", default=".", help="STM32 工程目录")
    parser.add_argument("--budget", help="resource_budget.json 路径")
    parser.add_argument("--out", help="报告输出路径")
    args = parser.parse_args()

    root = Path(args.project).resolve()
    budget_path = Path(args.budget).resolve() if args.budget else root / ".embedded_agent_codegen" / "context" / "resource_budget.json"
    budget = _read_json(budget_path)
    findings: list[dict[str, Any]] = []
    for path in _iter_files(root):
        findings.extend(_scan_file(path, root, budget))

    report = {
        "ok": not findings,
        "project": str(root),
        "budget_path": str(budget_path) if budget_path.exists() else "",
        "finding_count": len(findings),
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
