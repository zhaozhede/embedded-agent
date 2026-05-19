#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def _read_json(path: Path | None) -> dict[str, Any]:
    if not path or not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _default_budget_path(project: Path) -> Path:
    for candidate in (
        project / "config" / "resource_budget.json",
        project / ".embedded_agent_codegen" / "context" / "resource_budget.json",
        project / "resource_budget.json",
    ):
        if candidate.exists():
            return candidate
    return project / ".embedded_agent_codegen" / "context" / "resource_budget.json"


def _find_elf(project: Path, value: str | None) -> Path | None:
    if value:
        path = Path(value)
        return path if path.is_absolute() else project / path
    matches = sorted((project / "build").glob("*.elf"))
    return matches[0] if matches else None


def _read_size(elf: Path) -> tuple[dict[str, int] | None, str]:
    tool = shutil.which("arm-none-eabi-size") or shutil.which("size")
    if not tool:
        return None, "未找到 arm-none-eabi-size 或 size"
    try:
        proc = subprocess.run([tool, str(elf)], check=False, text=True, capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"执行 size 失败：{exc}"
    if proc.returncode != 0:
        return None, proc.stderr.strip() or proc.stdout.strip()
    lines = [line.split() for line in proc.stdout.splitlines() if line.strip()]
    if len(lines) < 2 or len(lines[1]) < 4:
        return None, f"无法解析 size 输出：{proc.stdout.strip()}"
    try:
        text, data, bss, dec = (int(lines[1][0]), int(lines[1][1]), int(lines[1][2]), int(lines[1][3]))
    except ValueError:
        return None, f"无法解析 size 数值：{proc.stdout.strip()}"
    return {"text": text, "data": data, "bss": bss, "flash_bytes": text + data, "ram_bytes": data + bss, "dec": dec}, ""


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 STM32 工程 Flash/RAM 是否超过 resource_budget")
    parser.add_argument("project", nargs="?", default=".", help="STM32 工程目录")
    parser.add_argument("--budget", help="resource_budget.json 路径")
    parser.add_argument("--elf", help="ELF 文件路径，默认查找 build/*.elf")
    parser.add_argument("--out", help="报告输出路径")
    args = parser.parse_args()

    project = Path(args.project).resolve()
    budget_path = Path(args.budget).resolve() if args.budget else _default_budget_path(project)
    budget = _read_json(budget_path)
    elf = _find_elf(project, args.elf)
    findings: list[dict[str, Any]] = []
    size_info: dict[str, int] | None = None
    size_error = ""

    if elf and elf.exists():
        size_info, size_error = _read_size(elf)
    else:
        size_error = "未找到 build/*.elf，无法检查资源占用"

    if size_info:
        flash_limit = budget.get("flash_max_bytes")
        ram_limit = budget.get("ram_max_bytes")
        if isinstance(flash_limit, int) and size_info["flash_bytes"] > flash_limit:
            findings.append({"kind": "flash_over_budget", "message": "Flash 超过预算", "actual": size_info["flash_bytes"], "limit": flash_limit})
        if isinstance(ram_limit, int) and size_info["ram_bytes"] > ram_limit:
            findings.append({"kind": "ram_over_budget", "message": "RAM 超过预算", "actual": size_info["ram_bytes"], "limit": ram_limit})
    elif isinstance(budget.get("flash_max_bytes"), int) or isinstance(budget.get("ram_max_bytes"), int):
        findings.append({"kind": "size_unavailable", "message": size_error})

    report = {
        "ok": not findings,
        "project": str(project),
        "budget_path": str(budget_path) if budget_path.exists() else "",
        "elf": str(elf) if elf else "",
        "size": size_info,
        "size_error": size_error,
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
