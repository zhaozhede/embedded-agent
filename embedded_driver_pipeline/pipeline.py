from __future__ import annotations

import json
import os
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import ProjectConfig
from .experience import record_experience
from .generator import (
    GeneratedProject,
    generate_driver_project,
    generated_project_dir,
    _uses_cubemx_project_base,
    is_template_only_project,
    materialize_stm32_sdk,
    postprocess_generated_project,
)
from .output_layout import (
    ensure_output_layout,
    existing_schematic_artifact_paths,
    existing_sdk_artifact_paths,
    git_events_path,
    latest_report_path,
    model_output_path,
    pipeline_summary_path,
    repair_context_round_path,
    repair_context_runtime_path,
    round_report_path,
    runtime_round_report_path,
    validation_report_path,
)
from .project_git import GitEvent, checkout_project_branch, commit_project_milestone, ensure_project_repo
from .runner import capture_serial_debug, make_repair_context, run_make_target, run_runtime_log_gate, run_static_quality_gate
from .schematic import analyze_schematics
from .schematic import SchematicArtifacts
from .sdk_indexer import SdkArtifacts
from .sdk_indexer import index_sdk
from .sdk_indexer import sdk_stub_artifacts
from .validator import validate_inputs


@dataclass(frozen=True)
class PipelineResult:
    work_dir: Path
    generated_project_dir: Path | None
    status: str


def run_pipeline(
    config: ProjectConfig,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> PipelineResult:
    work_dir = config.output_dir
    work_dir.mkdir(parents=True, exist_ok=True)
    ensure_output_layout(work_dir)

    _emit(on_event, "generate_start", {"project": config.project_name, "chip": config.target_chip})
    print("[pipeline] stage 1/5: schematic analysis", flush=True)
    _emit(on_event, "stage", {"index": 1, "total": 5, "name": "原理图分析"})
    schematic = _schematic_artifacts(config, work_dir, on_event=on_event)
    print("[pipeline] stage 2/5: SDK indexing", flush=True)
    _emit(on_event, "stage", {"index": 2, "total": 5, "name": "SDK 索引"})
    sdk = _sdk_artifacts(config, work_dir, on_event=on_event)
    print("[pipeline] stage 3/5: validation", flush=True)
    _emit(on_event, "stage", {"index": 3, "total": 5, "name": "输入验证"})
    validate_inputs(
        config,
        schematic.pin_map_path,
        sdk.manifest_path,
        sdk.api_index_path,
        validation_report_path(work_dir),
    )
    _emit(on_event, "validation_done", {"report": str(validation_report_path(work_dir))})

    repair_context: Path | None = None
    generated: GeneratedProject | None = None
    status = "failed"
    project_dir = generated_project_dir(work_dir)
    for round_index in range(config.max_repair_rounds + 1):
        print(f"[pipeline] stage 4/5: STM32 project edit round {round_index}", flush=True)
        _emit(
            on_event,
            "edit_round_start",
            {
                "round": round_index,
                "max_round": config.max_repair_rounds,
                "stage": "STM32 工程生成" if round_index == 0 else "编译修复",
            },
        )
        if round_index > 0 and project_dir.exists():
            _record_git_event(work_dir, checkout_project_branch(project_dir, f"repair/round-{round_index}"))
        generated = _generated_project(config, work_dir, on_event=on_event) if round_index == 0 else None
        if generated is None:
            generated = generate_driver_project(
                config,
                work_dir,
                schematic.hardware_knowledge_path,
                schematic.pin_map_path,
                sdk.manifest_path,
                sdk.api_index_path,
                repair_context_path=repair_context,
                round_index=round_index,
                on_event=on_event,
            )
        _record_git_event(work_dir, ensure_project_repo(generated.project_dir))
        if round_index == 0:
            _record_git_event(work_dir, checkout_project_branch(generated.project_dir, "bootstrap"))
        _emit(
            on_event,
            "build_start",
            {"round": round_index, "command": config.make_build.command, "cwd": str(generated.project_dir)},
        )
        build_report = run_make_target(
            "build",
            config.make_build,
            generated.project_dir,
            round_report_path(work_dir, "build", round_index),
        )
        _copy_latest_report(build_report.path, latest_report_path(work_dir, "build"))
        print(f"[pipeline] build round {round_index}: {build_report.status}", flush=True)
        _emit(
            on_event,
            "build_done",
            {
                "round": round_index,
                "status": build_report.status,
                "returncode": build_report.returncode,
                "warnings": build_report.warnings,
                "errors": build_report.errors,
                "report": str(build_report.path),
                "excerpt": _report_excerpt(build_report.path),
            },
        )
        if build_report.status == "passed":
            quality_report = run_static_quality_gate(
                generated.project_dir,
                round_report_path(work_dir, "static_quality", round_index),
            )
            _copy_latest_report(quality_report.path, latest_report_path(work_dir, "static_quality"))
            _emit(
                on_event,
                "static_quality_done",
                {
                    "round": round_index,
                    "status": quality_report.status,
                    "findings": quality_report.findings,
                    "report": str(quality_report.path),
                    "excerpt": _report_excerpt(quality_report.path),
                },
            )
            if quality_report.status != "passed":
                repair_context = make_repair_context(
                    generated.project_dir,
                    [quality_report.path, build_report.path],
                    repair_context_round_path(work_dir, round_index),
                )
                _record_experience(
                    work_dir,
                    config,
                    source="pipeline",
                    stage="static_quality",
                    outcome="failed",
                    reports=[quality_report.path, build_report.path],
                    repair_context=repair_context,
                    tags=("round", str(round_index)),
                    on_event=on_event,
                )
                _emit(on_event, "repair_context", {"round": round_index, "path": str(repair_context), "kind": "static_quality"})
                continue
            status = "build_passed"
            _record_git_event(
                work_dir,
                commit_project_milestone(generated.project_dir, f"构建通过：round {round_index} 基础工程可编译"),
            )
            break
        repair_context = make_repair_context(
            generated.project_dir,
            [build_report.path],
            repair_context_round_path(work_dir, round_index),
        )
        _record_experience(
            work_dir,
            config,
            source="pipeline",
            stage="build",
            outcome="failed",
            reports=[build_report.path],
            repair_context=repair_context,
            tags=("round", str(round_index)),
            on_event=on_event,
        )
        _emit(on_event, "repair_context", {"round": round_index, "path": str(repair_context)})

    if not generated or status != "build_passed":
        return _finalize(work_dir, generated, "build_failed", on_event=on_event)

    _record_git_event(work_dir, checkout_project_branch(generated.project_dir, "feature/flash-verify"))
    print("[pipeline] stage 5/5: flash", flush=True)
    _emit(on_event, "stage", {"index": 5, "total": 5, "name": "烧录"})
    flash_report = run_make_target("flash", config.make_flash, generated.project_dir, latest_report_path(work_dir, "flash"))
    if flash_report.status != "passed":
        _emit(on_event, "flash_done", {"status": flash_report.status, "report": str(flash_report.path), "excerpt": _report_excerpt(flash_report.path)})
        _record_experience(
            work_dir,
            config,
            source="pipeline",
            stage="flash",
            outcome="failed",
            reports=[flash_report.path],
            on_event=on_event,
        )
        return _finalize(work_dir, generated, "flash_failed", on_event=on_event)
    _record_git_event(work_dir, commit_project_milestone(generated.project_dir, "烧录通过：固件已写入开发板"))
    _emit(on_event, "flash_done", {"status": flash_report.status, "report": str(flash_report.path), "excerpt": _report_excerpt(flash_report.path)})

    serial_report = _capture_serial_debug_report(
        config,
        work_dir,
        generated.project_dir,
        latest_report_path(work_dir, "serial_debug"),
        on_event,
    )
    log_gate = run_runtime_log_gate(
        serial_report.path,
        latest_report_path(work_dir, "runtime_log_gate"),
        required_events=_runtime_required_events(config, schematic),
    )
    _emit(
        on_event,
        "runtime_log_gate_done",
        {
            "status": log_gate.status,
            "missing": list(log_gate.missing),
            "forbidden": list(log_gate.forbidden),
            "report": str(log_gate.path),
            "excerpt": _report_excerpt(log_gate.path),
        },
    )

    _record_git_event(work_dir, checkout_project_branch(generated.project_dir, "feature/runtime-verify"))
    print("[pipeline] stage 5/5: verify", flush=True)
    _emit(on_event, "stage", {"index": 5, "total": 5, "name": "运行验证"})
    verify_report = run_make_target("verify", config.make_verify, generated.project_dir, latest_report_path(work_dir, "verify"))
    if verify_report.status != "passed" or log_gate.status != "passed":
        _emit(on_event, "verify_done", {"status": verify_report.status, "report": str(verify_report.path), "excerpt": _report_excerpt(verify_report.path)})
        _record_experience(
            work_dir,
            config,
            source="pipeline",
            stage="runtime_verify",
            outcome="failed",
            reports=[verify_report.path, serial_report.path, log_gate.path],
            on_event=on_event,
        )
        if _skip_runtime_auto_repair(config):
            _emit(
                on_event,
                "runtime_repair_skipped",
                {
                    "reason": "OpenCode 默认生成流程只做一次运行验收；串口/硬件问题先展示报告，不再自动进入长时间模型修复。",
                    "verify_status": verify_report.status,
                    "log_gate_status": log_gate.status,
                    "reports": [str(verify_report.path), str(serial_report.path), str(log_gate.path)],
                },
            )
            return _finalize(work_dir, generated, "verify_failed", on_event=on_event)
        repaired = _repair_runtime_failures(
            config,
            work_dir,
            generated,
            schematic,
            sdk,
            [verify_report.path, serial_report.path, log_gate.path],
            on_event,
        )
        if repaired:
            return repaired
        return _finalize(work_dir, generated, "verify_failed", on_event=on_event)
    _record_git_event(work_dir, commit_project_milestone(generated.project_dir, "验证通过：运行检查完成"))
    _emit(on_event, "verify_done", {"status": verify_report.status, "report": str(verify_report.path), "excerpt": _report_excerpt(verify_report.path)})
    _record_experience(
        work_dir,
        config,
        source="pipeline",
        stage="pipeline",
        outcome="passed",
        reports=[build_report.path, flash_report.path, verify_report.path, serial_report.path, log_gate.path],
        on_event=on_event,
    )

    return _finalize(work_dir, generated, "passed", on_event=on_event)


def _skip_runtime_auto_repair(config: ProjectConfig) -> bool:
    backend = str(config.code_agent.backend or "").lower()
    variant = str(config.code_agent.variant or "").lower()
    if backend not in {"opencode", "open_code"}:
        return False
    return "runtime-repair" not in variant and "runtime_repair" not in variant


def _copy_latest_report(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def _capture_serial_debug_report(
    config: ProjectConfig,
    work_dir: Path,
    project_dir: Path,
    report_path: Path,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
):
    _emit(
        on_event,
        "serial_debug_start",
        {
            "port": config.serial_debug.port,
            "baud": config.serial_debug.baud,
            "capture_seconds": config.serial_debug.capture_seconds,
        },
    )
    report = capture_serial_debug(config.serial_debug, project_dir, report_path)
    _emit(
        on_event,
        "serial_debug_done",
        {
            "status": report.status,
            "port": report.port,
            "bytes": report.bytes_read,
            "report": str(report.path),
            "excerpt": _report_excerpt(report.path),
        },
    )
    return report


def _repair_runtime_failures(
    config: ProjectConfig,
    work_dir: Path,
    generated: GeneratedProject,
    schematic: SchematicArtifacts,
    sdk: SdkArtifacts,
    reports: list[Path],
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> PipelineResult | None:
    current_reports = reports
    for runtime_round in range(config.max_repair_rounds):
        round_index = config.max_repair_rounds + 1 + runtime_round
        repair_context = make_repair_context(
            generated.project_dir,
            current_reports,
            repair_context_runtime_path(work_dir, runtime_round),
        )
        _emit(on_event, "repair_context", {"round": round_index, "path": str(repair_context), "kind": "runtime"})
        _record_experience(
            work_dir,
            config,
            source="runtime_repair",
            stage="runtime_repair_context",
            outcome="started",
            reports=current_reports,
            repair_context=repair_context,
            tags=("runtime", f"round_{runtime_round}"),
            on_event=on_event,
        )
        _emit(
            on_event,
            "edit_round_start",
            {
                "round": round_index,
                "max_round": config.max_repair_rounds,
                "stage": "串口/运行修复",
            },
        )
        _record_git_event(work_dir, checkout_project_branch(generated.project_dir, f"runtime-repair/round-{runtime_round}"))
        generated = generate_driver_project(
            config,
            work_dir,
            schematic.hardware_knowledge_path,
            schematic.pin_map_path,
            sdk.manifest_path,
            sdk.api_index_path,
            repair_context_path=repair_context,
            round_index=round_index,
            on_event=on_event,
        )
        _record_git_event(work_dir, ensure_project_repo(generated.project_dir))

        _emit(
            on_event,
            "build_start",
            {"round": round_index, "command": config.make_build.command, "cwd": str(generated.project_dir)},
        )
        build_report = run_make_target(
            "build",
            config.make_build,
            generated.project_dir,
            round_report_path(work_dir, "runtime_build", runtime_round),
        )
        _copy_latest_report(build_report.path, latest_report_path(work_dir, "build"))
        _emit(
            on_event,
            "build_done",
            {
                "round": round_index,
                "status": build_report.status,
                "returncode": build_report.returncode,
                "warnings": build_report.warnings,
                "errors": build_report.errors,
                "report": str(build_report.path),
                "excerpt": _report_excerpt(build_report.path),
            },
        )
        if build_report.status != "passed":
            _record_experience(
                work_dir,
                config,
                source="runtime_repair",
                stage="build",
                outcome="failed",
                reports=[build_report.path, *current_reports[-2:]],
                tags=("runtime", f"round_{runtime_round}"),
                on_event=on_event,
            )
            current_reports = [build_report.path, *current_reports[-2:]]
            continue
        quality_report = run_static_quality_gate(
            generated.project_dir,
            round_report_path(work_dir, "runtime_static_quality", runtime_round),
        )
        _copy_latest_report(quality_report.path, latest_report_path(work_dir, "static_quality"))
        _emit(
            on_event,
            "static_quality_done",
            {
                "round": round_index,
                "status": quality_report.status,
                "findings": quality_report.findings,
                "report": str(quality_report.path),
                "excerpt": _report_excerpt(quality_report.path),
            },
        )
        if quality_report.status != "passed":
            _record_experience(
                work_dir,
                config,
                source="runtime_repair",
                stage="static_quality",
                outcome="failed",
                reports=[quality_report.path, build_report.path, *current_reports[-1:]],
                tags=("runtime", f"round_{runtime_round}"),
                on_event=on_event,
            )
            current_reports = [quality_report.path, build_report.path, *current_reports[-1:]]
            continue

        flash_report = run_make_target(
            "flash",
            config.make_flash,
            generated.project_dir,
            runtime_round_report_path(work_dir, "flash", runtime_round),
        )
        _copy_latest_report(flash_report.path, latest_report_path(work_dir, "flash"))
        _emit(on_event, "flash_done", {"status": flash_report.status, "report": str(flash_report.path), "excerpt": _report_excerpt(flash_report.path)})
        if flash_report.status != "passed":
            _record_experience(
                work_dir,
                config,
                source="runtime_repair",
                stage="flash",
                outcome="failed",
                reports=[flash_report.path, *current_reports[-2:]],
                tags=("runtime", f"round_{runtime_round}"),
                on_event=on_event,
            )
            current_reports = [flash_report.path, *current_reports[-2:]]
            continue

        serial_report = _capture_serial_debug_report(
            config,
            work_dir,
            generated.project_dir,
            runtime_round_report_path(work_dir, "serial_debug", runtime_round),
            on_event,
        )
        log_gate = run_runtime_log_gate(
            serial_report.path,
            runtime_round_report_path(work_dir, "runtime_log_gate", runtime_round),
            required_events=_runtime_required_events(config, schematic),
        )
        _emit(
            on_event,
            "runtime_log_gate_done",
            {
                "round": round_index,
                "status": log_gate.status,
                "missing": list(log_gate.missing),
                "forbidden": list(log_gate.forbidden),
                "report": str(log_gate.path),
                "excerpt": _report_excerpt(log_gate.path),
            },
        )
        verify_report = run_make_target(
            "verify",
            config.make_verify,
            generated.project_dir,
            runtime_round_report_path(work_dir, "verify", runtime_round),
        )
        _copy_latest_report(verify_report.path, latest_report_path(work_dir, "verify"))
        _emit(on_event, "verify_done", {"status": verify_report.status, "report": str(verify_report.path), "excerpt": _report_excerpt(verify_report.path)})
        if verify_report.status == "passed" and log_gate.status == "passed":
            _record_git_event(work_dir, commit_project_milestone(generated.project_dir, "串口调试后验证通过"))
            _record_experience(
                work_dir,
                config,
                source="runtime_repair",
                stage="runtime_verify",
                outcome="passed",
                reports=[verify_report.path, serial_report.path, log_gate.path],
                tags=("runtime", f"round_{runtime_round}"),
                on_event=on_event,
            )
            return _finalize(work_dir, generated, "passed", on_event=on_event)
        _record_experience(
            work_dir,
            config,
            source="runtime_repair",
            stage="runtime_verify",
            outcome="failed",
            reports=[verify_report.path, serial_report.path, log_gate.path],
            tags=("runtime", f"round_{runtime_round}"),
            on_event=on_event,
        )
        current_reports = [verify_report.path, serial_report.path, log_gate.path]
    return None


def _schematic_artifacts(
    config: ProjectConfig,
    work_dir: Path,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> SchematicArtifacts:
    existing = existing_schematic_artifact_paths(work_dir)
    if config.reuse_schematic_artifacts and existing:
        print("[pipeline] reusing existing schematic artifacts", flush=True)
        _emit(on_event, "reuse", {"kind": "schematic", "message": "复用已有原理图解析产物"})
        hardware_path, pin_map_file, raw_pages_path = existing
        return SchematicArtifacts(
            hardware_knowledge_path=hardware_path,
            pin_map_path=pin_map_file,
            raw_pages_path=raw_pages_path,
        )
    return analyze_schematics(config, work_dir, on_event=on_event)


def _sdk_artifacts(
    config: ProjectConfig,
    work_dir: Path,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> SdkArtifacts:
    existing = existing_sdk_artifact_paths(work_dir)
    if config.reuse_sdk_index and existing:
        print("[pipeline] reusing existing SDK index", flush=True)
        _emit(on_event, "reuse", {"kind": "sdk", "message": "复用已有 SDK 索引"})
        manifest_path, api_index_path = existing
        return SdkArtifacts(manifest_path=manifest_path, api_index_path=api_index_path)
    if not config.sdk_path.parts or not config.sdk_path.is_dir():
        print("[pipeline] no local ST SDK; CubeMX base provides HAL, using stub SDK index", flush=True)
        _emit(on_event, "sdk_skipped", {"message": "未安装独立 ST SDK，CubeMX 工程基座自带 HAL，跳过 SDK 索引"})
        return sdk_stub_artifacts(work_dir)
    _emit(on_event, "sdk_index_start", {"sdk_path": str(config.sdk_path)})
    return index_sdk(
        config.sdk_path,
        work_dir,
        max_files=config.sdk_max_files,
        max_api_entries=config.sdk_max_api_entries,
    )


def _generated_project(
    config: ProjectConfig,
    work_dir: Path,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> GeneratedProject | None:
    project_dir = generated_project_dir(work_dir)
    makefile = project_dir / "Makefile"
    if config.reuse_generated_project and makefile.exists():
        if is_template_only_project(project_dir):
            print("[pipeline] local STM32 template exists; continue with model edit", flush=True)
            _emit(on_event, "reuse", {"kind": "template", "message": "模板基座已存在，继续让模型做增量修改"})
            return None
        print("[pipeline] reusing existing local STM32 project", flush=True)
        if not _uses_cubemx_project_base(config):
            materialize_stm32_sdk(config, project_dir)
            postprocess_generated_project(project_dir)
        files = tuple(_iter_generated_project_files(project_dir))
        return GeneratedProject(
            project_dir=project_dir,
            response_path=model_output_path(work_dir, "deepseek_response_existing.md"),
            files_written=files,
        )
    return None


def _iter_generated_project_files(project_dir: Path) -> list[Path]:
    files: list[Path] = []
    for root, dirnames, filenames in os.walk(project_dir):
        dirnames[:] = [name for name in dirnames if name not in {".git", "build", "ThirdParty", "__pycache__"}]
        root_path = Path(root)
        for filename in sorted(filenames):
            files.append(root_path / filename)
    return files


def _finalize(
    work_dir: Path,
    generated: GeneratedProject | None,
    status: str,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> PipelineResult:
    summary = {
        "status": status,
        "work_dir": str(work_dir),
        "generated_project_dir": str(generated.project_dir) if generated else None,
    }
    pipeline_summary_path(work_dir).write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _emit(on_event, "generate_done", summary)
    return PipelineResult(
        work_dir=work_dir,
        generated_project_dir=generated.project_dir if generated else None,
        status=status,
    )


def _record_experience(
    work_dir: Path,
    config: ProjectConfig,
    *,
    source: str,
    stage: str,
    outcome: str,
    reports: list[Path] | tuple[Path, ...] = (),
    repair_context: Path | None = None,
    tags: tuple[str, ...] = (),
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> None:
    try:
        path = record_experience(
            work_dir,
            source=source,
            stage=stage,
            outcome=outcome,
            project=config.project_name,
            chip=config.target_chip,
            reports=reports,
            repair_context=repair_context,
            tags=tags,
        )
    except Exception as exc:
        _emit(on_event, "experience_record_failed", {"stage": stage, "outcome": outcome, "error": str(exc)})
        return
    _emit(on_event, "experience_recorded", {"stage": stage, "outcome": outcome, "path": str(path)})


def _emit(on_event: Callable[[str, dict[str, Any]], None] | None, event: str, payload: dict[str, Any]) -> None:
    if on_event:
        on_event(event, payload)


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


def _runtime_required_events(config: ProjectConfig, schematic: SchematicArtifacts | None = None) -> tuple[str, ...]:
    evidence_parts = [config.project_name, config.target_chip]
    for path in config.module_docs:
        if path.exists():
            evidence_parts.append(path.read_text(encoding="utf-8", errors="ignore")[:20_000])
    if schematic:
        for path in (schematic.hardware_knowledge_path, schematic.pin_map_path):
            if path.exists():
                evidence_parts.append(path.read_text(encoding="utf-8", errors="ignore")[:20_000])
    evidence = "\n".join(evidence_parts)
    explicit = _explicit_required_log_events(evidence)
    events = ["[BOOT]", "[INIT]", "[STATE]"]
    if explicit:
        events.extend(explicit)
    return tuple(dict.fromkeys(events))


def _explicit_required_log_events(text: str) -> list[str]:
    events: list[str] = []
    in_log_section = False
    for line in text.splitlines():
        stripped = line.strip()
        lowered = stripped.lower()
        if any(term in lowered for term in ("required_logs", "required log", "验收日志", "调试日志", "日志契约")):
            in_log_section = True
        elif stripped.startswith("#") and in_log_section:
            in_log_section = False
        if not in_log_section and not any(term in lowered for term in ("日志", "log", "串口", "serial")):
            continue
        for match in re.findall(r"\[[A-Za-z0-9_ -]{2,32}\]", stripped):
            if match not in {"[ERROR]", "[WARN]", "[FAIL]"}:
                events.append(match)
    return events[:20]


def _record_git_event(work_dir: Path, event: GitEvent) -> None:
    path = git_events_path(work_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "action": event.action,
        "message": event.message,
        "returncode": event.returncode,
        "stdout": event.stdout[-4000:],
        "stderr": event.stderr[-4000:],
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
