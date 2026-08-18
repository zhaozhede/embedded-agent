from __future__ import annotations

import json
import re
import shutil
import shlex
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .config import CommandConfig, ProjectConfig
from .experience import record_experience
from .generator import generate_driver_project, generated_project_dir
from .output_layout import (
    ensure_output_layout,
    existing_schematic_artifact_paths,
    existing_sdk_artifact_paths,
    latest_report_path,
    model_output_path,
    pipeline_summary_path,
)
from .project_workspace import (
    ProjectWorkspace,
    append_repair_chat,
    update_metadata,
    write_project_config,
)
from .repair_context_builder import build_manual_repair_context
from .runner import capture_serial_debug, capture_serial_debug_after_reset, run_make_target, run_static_quality_gate
from .sdk_indexer import index_sdk, sdk_stub_artifacts


def repair_project(
    workspace: ProjectWorkspace,
    catalog_path: Path,
    user_observation: str,
    manual_serial_log: str = "",
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    message = user_observation.strip()
    if not message:
        raise ValueError("message is required")
    project_dir = generated_project_dir(workspace.output_dir)
    if not (project_dir / "Makefile").exists():
        raise FileNotFoundError("还没有可调试修复的 STM32 工程，请先生成工程。")

    append_repair_chat(workspace, "user", message)
    ensure_output_layout(workspace.output_dir)
    _emit(on_event, "repair_prepare", {"project": workspace.name, "project_dir": str(project_dir)})
    try:
        config = _load_or_write_config(workspace, catalog_path)
        schematic_paths = existing_schematic_artifact_paths(workspace.output_dir)
        if not schematic_paths:
            raise FileNotFoundError("缺少硬件解析结果，无法建立调试修复上下文。")
        sdk_paths = _sdk_artifacts(config, workspace.output_dir, on_event=on_event)
        round_index = _next_repair_round(workspace.output_dir)
        auto_debug = _auto_reset_and_capture_for_repair(config, workspace, project_dir, round_index, on_event=on_event)
        precheck_quality = _run_repair_static_quality_precheck(
            workspace.output_dir,
            project_dir,
            round_index,
            on_event=on_event,
        )
        combined_serial_log = _combine_serial_logs(manual_serial_log, auto_debug)
        repair_context = build_manual_repair_context(workspace, message, manual_serial_log=combined_serial_log)
        _emit(
            on_event,
            "repair_context",
            {
                "round": round_index,
                "path": str(repair_context),
                "kind": "manual_debug_repair",
                "message": "已生成增量修复上下文",
            },
        )
        _emit(
            on_event,
            "repair_backend",
            {
                "backend": config.code_agent.backend,
                "command": config.code_agent.command,
                "model": config.code_agent.model,
                "agent": config.code_agent.agent,
                "timeout_seconds": config.code_agent.timeout_seconds,
                "idle_timeout_seconds": config.code_agent.idle_timeout_seconds,
            },
        )
        generated = generate_driver_project(
            config,
            workspace.output_dir,
            schematic_paths[0],
            schematic_paths[1],
            sdk_paths[0],
            sdk_paths[1],
            repair_context_path=repair_context,
            round_index=round_index,
            on_event=on_event,
        )
        response_text = _read_text(generated.response_path, limit=12000)
        _emit(
            on_event,
            "repair_codegen_done",
            {
                "round": round_index,
                "response_path": str(generated.response_path),
                "files_written": [
                    str(path.relative_to(project_dir)) if path.is_relative_to(project_dir) else str(path)
                    for path in generated.files_written[:120]
                ],
            },
        )
        build_report = _run_repair_build(config, workspace.output_dir, project_dir, round_index, on_event=on_event)
        quality_report = None
        if build_report["status"] == "passed":
            quality_report = _run_repair_static_quality(workspace.output_dir, project_dir, round_index, on_event=on_event)
        status = "repair_build_passed" if build_report["status"] == "passed" and (not quality_report or quality_report["status"] == "passed") else "repair_needs_attention"
        result = {
            "status": status,
            "round": round_index,
            "repair_context": str(repair_context),
            "response_path": str(generated.response_path),
            "generated_project_dir": str(project_dir),
            "precheck_static_quality_report": precheck_quality,
            "build_report": build_report,
            "static_quality_report": quality_report,
        }
        _write_repair_summary(workspace.output_dir, result)
        _record_repair_experience(workspace, config, result, repair_context)
        update_metadata(workspace, {"status": status, "generated_project_dir": str(project_dir)})
        append_repair_chat(workspace, "assistant", _assistant_repair_summary(result, response_text))
        _emit(on_event, "repair_result", result)
        return result
    except Exception as exc:
        update_metadata(workspace, {"status": "repair_failed", "generated_project_dir": str(project_dir)})
        append_repair_chat(workspace, "assistant", f"调试修复失败：{exc}")
        raise


def _auto_reset_and_capture_for_repair(
    config: ProjectConfig,
    workspace: ProjectWorkspace,
    project_dir: Path,
    round_index: int,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    reset_command = _repair_reset_command(config, project_dir)
    capture_seconds = max(float(config.serial_debug.capture_seconds), 8.0)
    serial_config = type(config.serial_debug)(
        enabled=config.serial_debug.enabled,
        port=config.serial_debug.port,
        baud=config.serial_debug.baud,
        capture_seconds=capture_seconds,
        max_bytes=config.serial_debug.max_bytes,
    )
    report_path = workspace.output_dir / "reports" / f"manual_repair_auto_reset_serial_report_round_{round_index}.json"
    _emit(
        on_event,
        "repair_auto_debug_start",
        {
            "round": round_index,
            "reset_command": reset_command.command if reset_command else "",
            "capture_seconds": capture_seconds,
            "serial_port": serial_config.port,
            "baud": serial_config.baud,
        },
    )
    report = capture_serial_debug_after_reset(serial_config, project_dir, report_path, reset_command=reset_command)
    _copy_report(report.path, latest_report_path(workspace.output_dir, "serial_debug"))
    payload = _read_report_payload(report.path)
    update_metadata(workspace, {"status": "repair_auto_debug_captured", "generated_project_dir": str(project_dir)})
    reset_payload = payload.get("reset") if isinstance(payload.get("reset"), dict) else {}
    _emit(
        on_event,
        "repair_auto_debug_done",
        {
            "round": round_index,
            "status": report.status,
            "port": report.port,
            "baud": payload.get("baud"),
            "bytes_read": report.bytes_read,
            "report": str(report.path),
            "reset_status": reset_payload.get("status"),
            "reset_returncode": reset_payload.get("returncode"),
            "stdout": str(payload.get("stdout") or "")[-12000:],
            "stderr": str(payload.get("stderr") or "")[-4000:],
        },
    )
    return payload


def _combine_serial_logs(manual_serial_log: str, auto_debug: dict[str, Any]) -> str:
    parts: list[str] = []
    manual = manual_serial_log.strip()
    if manual:
        parts.append("[用户提供的串口/现象补充]\n" + manual)
    stdout = str(auto_debug.get("stdout") or "").strip()
    stderr = str(auto_debug.get("stderr") or "").strip()
    reset = auto_debug.get("reset") if isinstance(auto_debug.get("reset"), dict) else {}
    reset_status = str(reset.get("status") or "").strip()
    if stdout or stderr or reset_status:
        body = []
        if reset_status:
            body.append(f"reset_status={reset_status} returncode={reset.get('returncode', '-')}")
        if stdout:
            body.append("stdout:\n" + stdout[-12000:])
        if stderr:
            body.append("stderr:\n" + stderr[-4000:])
        parts.append("[embedded-agent 自动复位后串口采集]\n" + "\n".join(body))
    return "\n\n".join(parts)


def _repair_reset_command(config: ProjectConfig, project_dir: Path) -> CommandConfig | None:
    makefile = project_dir / "Makefile"
    if config.reset_recipe.strip():
        return CommandConfig(config.reset_recipe, timeout_seconds=60)
    if makefile.exists():
        try:
            text = makefile.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            text = ""
        if re.search(r"(?m)^reset\s*:", text):
            return config.make_reset
    derived = _derive_openocd_reset_command(config.flash_recipe)
    if derived:
        return CommandConfig(derived, timeout_seconds=60)
    return None


def _derive_openocd_reset_command(flash_command: str) -> str:
    try:
        parts = shlex.split(flash_command)
    except ValueError:
        return ""
    if not parts or Path(parts[0]).name != "openocd":
        return ""
    args = [parts[0]]
    i = 1
    while i < len(parts):
        token = parts[i]
        if token == "-c":
            break
        if token in {"-f", "-s", "-d"} and i + 1 < len(parts):
            args.extend([token, parts[i + 1]])
            i += 2
            continue
        args.append(token)
        i += 1
    args.extend(["-c", "init; reset run; shutdown"])
    return shlex.join(args)


def capture_repair_serial(
    workspace: ProjectWorkspace,
    catalog_path: Path,
    *,
    capture_seconds: float | None = None,
) -> dict[str, Any]:
    project_dir = generated_project_dir(workspace.output_dir)
    if not project_dir.exists():
        raise FileNotFoundError("还没有可读取串口的 STM32 工程，请先生成工程。")
    ensure_output_layout(workspace.output_dir)
    config = _load_or_write_config(workspace, catalog_path)
    serial_config = config.serial_debug
    if capture_seconds is not None:
        capture_seconds = max(0.5, min(float(capture_seconds), 30.0))
        serial_config = type(config.serial_debug)(
            enabled=config.serial_debug.enabled,
            port=config.serial_debug.port,
            baud=config.serial_debug.baud,
            capture_seconds=capture_seconds,
            max_bytes=config.serial_debug.max_bytes,
        )
    report_path = workspace.output_dir / "reports" / "manual_repair_serial_capture_report.json"
    report = capture_serial_debug(serial_config, project_dir, report_path)
    _copy_report(report.path, latest_report_path(workspace.output_dir, "serial_debug"))
    payload = _read_report_payload(report.path)
    update_metadata(workspace, {"status": "repair_serial_captured", "generated_project_dir": str(project_dir)})
    return {
        "status": report.status,
        "port": report.port,
        "bytes_read": report.bytes_read,
        "report": str(report.path),
        "stdout": str(payload.get("stdout") or ""),
        "stderr": str(payload.get("stderr") or ""),
        "baud": payload.get("baud"),
        "capture_seconds": payload.get("capture_seconds"),
        "elapsed_seconds": payload.get("elapsed_seconds"),
    }


def _load_or_write_config(workspace: ProjectWorkspace, catalog_path: Path) -> ProjectConfig:
    config_path = workspace.root / "project_config.json"
    if not config_path.exists():
        config_path = write_project_config(workspace, catalog_path)
    return ProjectConfig.from_json(config_path)


def _sdk_artifacts(
    config: ProjectConfig,
    output_dir: Path,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> tuple[Path, Path]:
    existing = existing_sdk_artifact_paths(output_dir)
    if existing:
        _emit(on_event, "reuse", {"kind": "sdk", "message": "调试修复复用已有 SDK 索引"})
        return existing
    if not config.sdk_path.parts or not config.sdk_path.is_dir():
        _emit(on_event, "sdk_skipped", {"message": "未安装独立 ST SDK，CubeMX 工程基座自带 HAL，跳过 SDK 索引"})
        stub = sdk_stub_artifacts(output_dir)
        return stub.manifest_path, stub.api_index_path
    _emit(on_event, "sdk_index_start", {"sdk_path": str(config.sdk_path), "reason": "调试修复缺少 SDK 索引"})
    indexed = index_sdk(
        config.sdk_path,
        output_dir,
        max_files=config.sdk_max_files,
        max_api_entries=config.sdk_max_api_entries,
    )
    return indexed.manifest_path, indexed.api_index_path


def _next_repair_round(output_dir: Path) -> int:
    indexes = [0]
    for path in model_output_path(output_dir, "placeholder").parent.glob("opencode_response_round_*.md"):
        match = re.search(r"round_(\d+)", path.name)
        if match:
            indexes.append(int(match.group(1)))
    reports_dir = output_dir / "reports"
    for path in reports_dir.glob("manual_repair_*_report_round_*.json"):
        match = re.search(r"(?:round|runtime|context)_(\d+)", path.name)
        if match:
            indexes.append(int(match.group(1)))
    return max(indexes) + 1


def _run_repair_build(
    config: ProjectConfig,
    output_dir: Path,
    project_dir: Path,
    round_index: int,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    report_path = output_dir / "reports" / f"manual_repair_build_report_round_{round_index}.json"
    _emit(on_event, "repair_build_start", {"round": round_index, "command": config.make_build.command, "cwd": str(project_dir)})
    report = run_make_target("build", config.make_build, project_dir, report_path)
    _copy_report(report.path, latest_report_path(output_dir, "build"))
    payload = {
        "round": round_index,
        "status": report.status,
        "returncode": report.returncode,
        "warnings": report.warnings,
        "errors": report.errors,
        "report": str(report.path),
        "excerpt": _report_excerpt(report.path),
    }
    _emit(on_event, "repair_build_done", payload)
    return payload


def _run_repair_static_quality(
    output_dir: Path,
    project_dir: Path,
    round_index: int,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    report = run_static_quality_gate(project_dir, output_dir / "reports" / f"manual_repair_static_quality_report_round_{round_index}.json")
    _copy_report(report.path, latest_report_path(output_dir, "static_quality"))
    payload = {
        "round": round_index,
        "status": report.status,
        "findings": report.findings,
        "finding_count": report.findings,
        "report": str(report.path),
        "excerpt": _report_excerpt(report.path),
    }
    _emit(on_event, "repair_static_quality_done", payload)
    return payload


def _run_repair_static_quality_precheck(
    output_dir: Path,
    project_dir: Path,
    round_index: int,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    report = run_static_quality_gate(
        project_dir,
        output_dir / "reports" / f"manual_repair_precheck_static_quality_report_round_{round_index}.json",
    )
    _copy_report(report.path, latest_report_path(output_dir, "static_quality"))
    payload = {
        "round": round_index,
        "status": report.status,
        "findings": report.findings,
        "finding_count": report.findings,
        "report": str(report.path),
        "excerpt": _report_excerpt(report.path),
    }
    _emit(on_event, "repair_static_quality_precheck_done", payload)
    return payload


def _write_repair_summary(output_dir: Path, result: dict[str, Any]) -> None:
    summary_path = pipeline_summary_path(output_dir)
    summary = {}
    if summary_path.exists():
        try:
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            summary = {}
    summary.update(
        {
            "status": result["status"],
            "generated_project_dir": result["generated_project_dir"],
            "latest_manual_repair": {
                "round": result["round"],
                "repair_context": result["repair_context"],
                "response_path": result["response_path"],
                "build_status": result["build_report"]["status"],
                "precheck_static_quality_status": (result.get("precheck_static_quality_report") or {}).get("status"),
                "static_quality_status": (result.get("static_quality_report") or {}).get("status"),
            },
        }
    )
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _record_repair_experience(workspace: ProjectWorkspace, config: ProjectConfig, result: dict[str, Any], repair_context: Path) -> None:
    reports = [Path(result["build_report"]["report"])]
    quality = result.get("static_quality_report")
    if quality and quality.get("report"):
        reports.append(Path(str(quality["report"])))
    precheck = result.get("precheck_static_quality_report")
    if precheck and precheck.get("report"):
        reports.append(Path(str(precheck["report"])))
    record_experience(
        workspace.output_dir,
        source="manual_repair",
        stage="debug_repair",
        outcome="passed" if result["status"] == "repair_build_passed" else "failed",
        project=workspace.name,
        chip=config.target_chip,
        reports=reports,
        repair_context=repair_context,
        tags=("manual", "debug"),
    )


def _assistant_repair_summary(result: dict[str, Any], response_text: str) -> str:
    lines = [
        f"调试修复已执行：{result['status']}",
        f"修复上下文：{result['repair_context']}",
        f"构建结果：{result['build_report']['status']}，warnings={result['build_report']['warnings']}，errors={result['build_report']['errors']}",
    ]
    quality = result.get("static_quality_report")
    if quality:
        lines.append(f"静态质量：{quality.get('status')}，findings={quality.get('finding_count', quality.get('findings', 0))}")
    precheck = result.get("precheck_static_quality_report")
    if precheck:
        lines.append(
            f"修复前静态诊断：{precheck.get('status')}，findings={precheck.get('finding_count', precheck.get('findings', 0))}"
        )
    if response_text.strip():
        lines.append("\nOpenCode 摘要：\n" + response_text.strip()[-6000:])
    return "\n".join(lines)


def _copy_report(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.resolve() != target.resolve():
        shutil.copyfile(source, target)


def _report_excerpt(path: Path, limit: int = 6000) -> dict[str, str]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"text": path.read_text(encoding="utf-8", errors="ignore")[-limit:]}
    stdout = str(data.get("stdout") or "")
    stderr = str(data.get("stderr") or "")
    return {
        "command": str(data.get("command") or ""),
        "cwd": str(data.get("cwd") or ""),
        "stdout": stdout[-limit:],
        "stderr": stderr[-limit:],
    }


def _read_report_payload(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"stdout": path.read_text(encoding="utf-8", errors="replace")}


def _read_text(path: Path, limit: int = 12000) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")[-limit:]


def _emit(on_event: Callable[[str, dict[str, Any]], None] | None, event: str, payload: dict[str, Any]) -> None:
    if on_event:
        on_event(event, payload)
