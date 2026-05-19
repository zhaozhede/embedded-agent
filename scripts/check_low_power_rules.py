#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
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


def _default_profile_path(project: Path) -> Path:
    for candidate in (
        project / "config" / "power_profile.json",
        project / ".embedded_agent_codegen" / "context" / "power_profile.json",
        project / "power_profile.json",
    ):
        if candidate.exists():
            return candidate
    return project / ".embedded_agent_codegen" / "context" / "power_profile.json"


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 STM32 低功耗 profile 与源码约束")
    parser.add_argument("project", nargs="?", default=".", help="STM32 工程目录")
    parser.add_argument("--profile", help="power_profile.json 路径")
    parser.add_argument("--out", help="报告输出路径")
    args = parser.parse_args()

    project = Path(args.project).resolve()
    profile_path = Path(args.profile).resolve() if args.profile else _default_profile_path(project)
    profile = _read_json(profile_path)
    goal = str(profile.get("power_goal", "normal"))
    findings: list[dict[str, Any]] = []

    if goal in {"low_power", "ultra_low_power"}:
        if not profile_path.exists():
            findings.append({"kind": "missing_power_profile", "message": "低功耗目标需要 power_profile.json"})
        if not profile.get("wake_sources"):
            findings.append({"kind": "missing_wake_sources", "message": "低功耗目标必须明确 wake_sources"})
        if profile.get("debug_log_policy") == "normal":
            findings.append({"kind": "log_policy", "message": "低功耗目标不应使用 normal 调试日志策略"})
        if not profile.get("allowed_low_power_modes"):
            findings.append({"kind": "missing_low_power_mode", "message": "低功耗目标必须明确 allowed_low_power_modes"})
        readme = _read_text(project / "README.md")
        if not re.search(r"(功耗|电流|低功耗|measurement|current)", readme, re.IGNORECASE):
            findings.append({"kind": "missing_measurement_doc", "message": "README 缺少功耗测量说明"})
        for path in sorted(project.glob("Src/**/*.c")) + sorted(project.glob("Inc/**/*.h")):
            text = _read_text(path)
            if "HAL_Delay(" in text:
                findings.append({"kind": "blocking_delay", "path": path.relative_to(project).as_posix(), "message": "低功耗工程禁止 HAL_Delay"})

    report = {
        "ok": not findings,
        "project": str(project),
        "profile_path": str(profile_path) if profile_path.exists() else "",
        "power_goal": goal,
        "enforced": goal in {"low_power", "ultra_low_power"},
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
