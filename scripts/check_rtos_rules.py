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
        project / "config" / "rtos_profile.json",
        project / ".embedded_agent_codegen" / "context" / "rtos_profile.json",
        project / "rtos_profile.json",
    ):
        if candidate.exists():
            return candidate
    return project / ".embedded_agent_codegen" / "context" / "rtos_profile.json"


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 STM32 RTOS 工程基础规则")
    parser.add_argument("project", nargs="?", default=".", help="STM32 工程目录")
    parser.add_argument("--profile", help="rtos_profile.json 路径")
    parser.add_argument("--out", help="报告输出路径")
    args = parser.parse_args()

    project = Path(args.project).resolve()
    profile_path = Path(args.profile).resolve() if args.profile else _default_profile_path(project)
    profile = _read_json(profile_path)
    enabled = bool(profile.get("enabled", False))
    findings: list[dict[str, Any]] = []

    if enabled:
        freertos_configs = list(project.rglob("FreeRTOSConfig.h"))
        cmsis_configs = [path for path in project.rglob("*") if path.is_file() and path.name.lower() in {"cmsis_os.h", "cmsis_os2.h"}]
        if not freertos_configs and not cmsis_configs:
            findings.append({"kind": "missing_rtos_config", "message": "rtos_profile.enabled=true 但未找到 FreeRTOSConfig.h 或 CMSIS-RTOS 配置"})
        for cfg in freertos_configs:
            text = _read_text(cfg)
            if "configASSERT" not in text and profile.get("config_assert_required", True):
                findings.append({"kind": "missing_config_assert", "path": cfg.relative_to(project).as_posix(), "message": "缺少 configASSERT"})
            if "configCHECK_FOR_STACK_OVERFLOW" not in text and profile.get("stack_overflow_hook_required", True):
                findings.append({"kind": "missing_stack_overflow_hook", "path": cfg.relative_to(project).as_posix(), "message": "缺少 stack overflow hook 配置"})
            if "configUSE_MALLOC_FAILED_HOOK" not in text and profile.get("malloc_failed_hook_required", True):
                findings.append({"kind": "missing_malloc_failed_hook", "path": cfg.relative_to(project).as_posix(), "message": "缺少 malloc failed hook 配置"})
        for path in sorted(project.glob("Src/**/*.c")):
            text = _read_text(path)
            for match in re.finditer(r"(IRQHandler|Callback)[\s\S]{0,1200}?(xQueueSend|xSemaphoreGive|xTaskNotify|osMessageQueuePut|osSemaphoreRelease)\s*\(", text):
                snippet = text[match.start() : match.end()]
                if "FromISR" not in snippet:
                    findings.append({"kind": "missing_from_isr", "path": path.relative_to(project).as_posix(), "message": "ISR/callback 中疑似使用非 FromISR RTOS API"})
            if "HAL_Delay(" in text and re.search(r"(vTaskStartScheduler|osKernelStart)", text):
                findings.append({"kind": "hal_delay_after_scheduler", "path": path.relative_to(project).as_posix(), "message": "scheduler 启动后禁止应用层 HAL_Delay"})

    report = {
        "ok": not findings,
        "project": str(project),
        "profile_path": str(profile_path) if profile_path.exists() else "",
        "enabled": enabled,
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
