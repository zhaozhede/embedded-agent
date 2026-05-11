from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from .config import ProjectConfig
from .generator import (
    GeneratedProject,
    generate_driver_project,
    generated_project_dir,
    materialize_stm32_sdk,
    postprocess_generated_project,
)
from .project_git import GitEvent, checkout_project_branch, commit_project_milestone, ensure_project_repo
from .runner import make_repair_context, run_make_target
from .schematic import analyze_schematics
from .schematic import SchematicArtifacts
from .sdk_indexer import index_sdk
from .sdk_indexer import SdkArtifacts
from .validator import validate_inputs


@dataclass(frozen=True)
class PipelineResult:
    work_dir: Path
    generated_project_dir: Path | None
    status: str


def run_pipeline(config: ProjectConfig) -> PipelineResult:
    work_dir = config.output_dir
    work_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "logs").mkdir(exist_ok=True)
    (work_dir / "reports").mkdir(exist_ok=True)

    print("[pipeline] stage 1/5: schematic analysis", flush=True)
    schematic = _schematic_artifacts(config, work_dir)
    print("[pipeline] stage 2/5: SDK indexing", flush=True)
    sdk = _sdk_artifacts(config, work_dir)
    print("[pipeline] stage 3/5: validation", flush=True)
    validate_inputs(
        config,
        schematic.pin_map_path,
        sdk.manifest_path,
        sdk.api_index_path,
        work_dir / "validation_report.json",
    )

    repair_context: Path | None = None
    generated: GeneratedProject | None = None
    status = "failed"
    project_dir = generated_project_dir(work_dir)
    for round_index in range(config.max_repair_rounds + 1):
        print(f"[pipeline] stage 4/5: STM32 project edit round {round_index}", flush=True)
        if round_index > 0 and project_dir.exists():
            _record_git_event(work_dir, checkout_project_branch(project_dir, f"repair/round-{round_index}"))
        generated = _generated_project(config, work_dir) if round_index == 0 else None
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
            )
        _record_git_event(work_dir, ensure_project_repo(generated.project_dir))
        if round_index == 0:
            _record_git_event(work_dir, checkout_project_branch(generated.project_dir, "bootstrap"))
        build_report = run_make_target(
            "build",
            config.make_build,
            generated.project_dir,
            work_dir / "reports" / f"build_report_round_{round_index}.json",
        )
        _copy_latest_report(build_report.path, work_dir / "build_report.json")
        print(f"[pipeline] build round {round_index}: {build_report.status}", flush=True)
        if build_report.status == "passed":
            status = "build_passed"
            _record_git_event(
                work_dir,
                commit_project_milestone(generated.project_dir, f"构建通过：round {round_index} 基础工程可编译"),
            )
            break
        repair_context = make_repair_context(
            generated.project_dir,
            [build_report.path],
            work_dir / f"repair_context_round_{round_index}.json",
        )

    if not generated or status != "build_passed":
        return _finalize(work_dir, generated, "build_failed")

    _record_git_event(work_dir, checkout_project_branch(generated.project_dir, "feature/flash-verify"))
    print("[pipeline] stage 5/5: flash", flush=True)
    flash_report = run_make_target("flash", config.make_flash, generated.project_dir, work_dir / "flash_report.json")
    if flash_report.status != "passed":
        return _finalize(work_dir, generated, "flash_failed")
    _record_git_event(work_dir, commit_project_milestone(generated.project_dir, "烧录通过：固件已写入开发板"))

    _record_git_event(work_dir, checkout_project_branch(generated.project_dir, "feature/runtime-verify"))
    print("[pipeline] stage 5/5: verify", flush=True)
    verify_report = run_make_target("verify", config.make_verify, generated.project_dir, work_dir / "verify_report.json")
    if verify_report.status != "passed":
        return _finalize(work_dir, generated, "verify_failed")
    _record_git_event(work_dir, commit_project_milestone(generated.project_dir, "验证通过：运行检查完成"))

    return _finalize(work_dir, generated, "passed")


def _copy_latest_report(source: Path, target: Path) -> None:
    shutil.copy2(source, target)


def _schematic_artifacts(config: ProjectConfig, work_dir: Path) -> SchematicArtifacts:
    hardware_path = work_dir / "hardware_knowledge.md"
    pin_map_path = work_dir / "pin_map.json"
    raw_pages_path = work_dir / "raw_schematic_pages.json"
    if config.reuse_schematic_artifacts and hardware_path.exists() and pin_map_path.exists() and raw_pages_path.exists():
        print("[pipeline] reusing existing schematic artifacts", flush=True)
        return SchematicArtifacts(
            hardware_knowledge_path=hardware_path,
            pin_map_path=pin_map_path,
            raw_pages_path=raw_pages_path,
        )
    return analyze_schematics(config, work_dir)


def _sdk_artifacts(config: ProjectConfig, work_dir: Path) -> SdkArtifacts:
    manifest_path = work_dir / "sdk_manifest.json"
    api_index_path = work_dir / "sdk_api_index.json"
    if config.reuse_sdk_index and manifest_path.exists() and api_index_path.exists():
        print("[pipeline] reusing existing SDK index", flush=True)
        return SdkArtifacts(manifest_path=manifest_path, api_index_path=api_index_path)
    return index_sdk(
        config.sdk_path,
        work_dir,
        max_files=config.sdk_max_files,
        max_api_entries=config.sdk_max_api_entries,
    )


def _generated_project(config: ProjectConfig, work_dir: Path) -> GeneratedProject | None:
    project_dir = generated_project_dir(work_dir)
    makefile = project_dir / "Makefile"
    if config.reuse_generated_project and makefile.exists():
        print("[pipeline] reusing existing local STM32 project", flush=True)
        materialize_stm32_sdk(config, project_dir)
        postprocess_generated_project(project_dir)
        files = tuple(path for path in project_dir.rglob("*") if path.is_file())
        return GeneratedProject(
            project_dir=project_dir,
            response_path=work_dir / "deepseek_response_existing.md",
            files_written=files,
        )
    return None


def _finalize(work_dir: Path, generated: GeneratedProject | None, status: str) -> PipelineResult:
    summary = {
        "status": status,
        "work_dir": str(work_dir),
        "generated_project_dir": str(generated.project_dir) if generated else None,
    }
    (work_dir / "pipeline_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return PipelineResult(
        work_dir=work_dir,
        generated_project_dir=generated.project_dir if generated else None,
        status=status,
    )


def _record_git_event(work_dir: Path, event: GitEvent) -> None:
    path = work_dir / "git_events.jsonl"
    payload = {
        "action": event.action,
        "message": event.message,
        "returncode": event.returncode,
        "stdout": event.stdout[-4000:],
        "stderr": event.stderr[-4000:],
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
