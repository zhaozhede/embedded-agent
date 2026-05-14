from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any


EXPERIENCE_SCHEMA_VERSION = 1
EXPERIENCE_DIR = "experience"
EXPERIENCE_LOG = "experience_log.jsonl"
LATEST_EXPERIENCE = "latest_experience.json"


def record_experience(
    work_dir: Path,
    *,
    source: str,
    stage: str,
    outcome: str,
    project: str = "",
    chip: str = "",
    problem: str = "",
    root_cause_hint: str = "",
    resolution_hint: str = "",
    reports: list[Path] | tuple[Path, ...] = (),
    repair_context: Path | None = None,
    tags: list[str] | tuple[str, ...] = (),
    extra: dict[str, Any] | None = None,
) -> Path:
    """Append one project-local experience record.

    The experience log is deliberately passive: it is persisted for later review
    and future retrieval, but current generation prompts do not read it.
    """
    experience_dir = work_dir / EXPERIENCE_DIR
    experience_dir.mkdir(parents=True, exist_ok=True)
    report_summaries = [_summarize_report(path) for path in reports if path]
    record = {
        "schema_version": EXPERIENCE_SCHEMA_VERSION,
        "generated_at": _now(),
        "source": source,
        "stage": stage,
        "outcome": outcome,
        "project": project,
        "chip": chip,
        "problem": problem or _problem_from_stage(stage, outcome),
        "root_cause_hint": root_cause_hint or _root_cause_hint(report_summaries),
        "resolution_hint": resolution_hint or _resolution_hint(stage, outcome),
        "tags": _stable_tags((source, stage, outcome, chip, *tags)),
        "reports": report_summaries,
        "repair_context": str(repair_context) if repair_context else "",
        "extra": extra or {},
    }
    log_path = experience_dir / EXPERIENCE_LOG
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    (experience_dir / LATEST_EXPERIENCE).write_text(
        json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return log_path


def _summarize_report(path: Path) -> dict[str, Any]:
    summary: dict[str, Any] = {"path": str(path)}
    if not path.exists():
        summary["status"] = "missing"
        return summary
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        text = path.read_text(encoding="utf-8", errors="ignore")
        summary.update({"status": "unparsed", "excerpt": text[-2000:]})
        return summary
    for key in (
        "target",
        "status",
        "returncode",
        "warnings",
        "errors",
        "finding_count",
        "serial_status",
        "missing_events",
        "forbidden_events",
        "required_events",
    ):
        if key in data:
            summary[key] = data[key]
    findings = data.get("findings")
    if isinstance(findings, list):
        summary["findings"] = findings[:8]
    stdout = str(data.get("stdout") or "")
    stderr = str(data.get("stderr") or "")
    if stderr:
        summary["stderr_tail"] = stderr[-2000:]
    if stdout:
        summary["stdout_tail"] = stdout[-2000:]
    if "stdout_excerpt" in data:
        summary["stdout_excerpt"] = str(data.get("stdout_excerpt") or "")[-2000:]
    return summary


def _root_cause_hint(reports: list[dict[str, Any]]) -> str:
    hints: list[str] = []
    for report in reports:
        target = str(report.get("target") or "")
        if report.get("finding_count"):
            kinds = []
            for finding in report.get("findings") or []:
                if isinstance(finding, dict):
                    kind = finding.get("kind")
                    path = finding.get("path")
                    line = finding.get("line")
                    if kind:
                        kinds.append(f"{kind}@{path}:{line}")
            hints.append("静态质量问题：" + "；".join(kinds[:5]))
        if report.get("missing_events"):
            hints.append("串口缺少验收日志：" + "、".join(str(item) for item in report.get("missing_events") or []))
        if report.get("forbidden_events"):
            hints.append("串口出现禁止日志：" + "、".join(str(item) for item in report.get("forbidden_events") or []))
        if report.get("returncode") not in (None, 0):
            hints.append(f"{target or '命令'} returncode={report.get('returncode')}")
    return " | ".join(hints[:4])


def _problem_from_stage(stage: str, outcome: str) -> str:
    if outcome == "passed":
        return "流程通过，可作为成功样例记录。"
    if "static_quality" in stage:
        return "静态质量门未通过。"
    if "runtime_log" in stage or "serial" in stage:
        return "串口运行日志验收未通过。"
    if "flash" in stage:
        return "烧录阶段未通过。"
    if "build" in stage:
        return "编译或链接阶段未通过。"
    if "module" in stage:
        return "模块里程碑未达到验收要求。"
    return "流程出现待修复问题。"


def _resolution_hint(stage: str, outcome: str) -> str:
    if outcome == "passed":
        return "后续相似项目可优先复用本次模块拆分、验证日志和修复路径。"
    if "static_quality" in stage:
        return "读取报告中的文件，用 apply_patch 最小修改，清除 TODO、空函数、伪实现和无效占位。"
    if "runtime_log" in stage or "serial" in stage:
        return "确认调试串口配置和实际执行路径，保证固件真实输出要求的验收日志。"
    if "flash" in stage:
        return "先确认烧录器/目标板连接，再检查 make flash 命令和目标芯片配置。"
    if "build" in stage:
        return "读取编译输出和相关源码，用 apply_patch 小步修复后重新 build_project。"
    return "保留已通过部分，围绕失败报告做最小修复并重新验证。"


def _stable_tags(values: tuple[str, ...]) -> list[str]:
    seen: set[str] = set()
    tags: list[str] = []
    for value in values:
        text = str(value).strip()
        if not text or text in seen:
            continue
        seen.add(text)
        tags.append(text)
    return tags


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
