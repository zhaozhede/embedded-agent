from __future__ import annotations

import filecmp
import shutil
from pathlib import Path


ANALYSIS_DIR = "analysis"
SDK_DIR = "sdk"
REPORTS_DIR = "reports"
RUNTIME_REPORTS_DIR = "runtime"
REPAIR_DIR = "repair"
LOGS_DIR = "logs"
MODEL_OUTPUTS_DIR = "model_outputs"


def ensure_output_layout(output_dir: Path) -> None:
    for path in (
        analysis_dir(output_dir),
        sdk_dir(output_dir),
        reports_dir(output_dir),
        runtime_reports_dir(output_dir),
        repair_dir(output_dir),
        logs_dir(output_dir),
        model_outputs_dir(output_dir),
    ):
        path.mkdir(parents=True, exist_ok=True)


def analysis_dir(output_dir: Path) -> Path:
    return output_dir / ANALYSIS_DIR


def sdk_dir(output_dir: Path) -> Path:
    return output_dir / SDK_DIR


def reports_dir(output_dir: Path) -> Path:
    return output_dir / REPORTS_DIR


def runtime_reports_dir(output_dir: Path) -> Path:
    return reports_dir(output_dir) / RUNTIME_REPORTS_DIR


def repair_dir(output_dir: Path) -> Path:
    return output_dir / REPAIR_DIR


def logs_dir(output_dir: Path) -> Path:
    return output_dir / LOGS_DIR


def model_outputs_dir(output_dir: Path) -> Path:
    return output_dir / MODEL_OUTPUTS_DIR


def hardware_knowledge_path(output_dir: Path) -> Path:
    return analysis_dir(output_dir) / "hardware_knowledge.md"


def pin_map_path(output_dir: Path) -> Path:
    return analysis_dir(output_dir) / "pin_map.json"


def board_profile_path(output_dir: Path) -> Path:
    return analysis_dir(output_dir) / "board_profile.json"


def raw_schematic_pages_path(output_dir: Path) -> Path:
    return analysis_dir(output_dir) / "raw_schematic_pages.json"


def schematic_pages_dir(output_dir: Path) -> Path:
    return analysis_dir(output_dir) / "schematic_pages"


def sdk_manifest_path(output_dir: Path) -> Path:
    return sdk_dir(output_dir) / "sdk_manifest.json"


def sdk_api_index_path(output_dir: Path) -> Path:
    return sdk_dir(output_dir) / "sdk_api_index.json"


def board_preflight_report_path(output_dir: Path) -> Path:
    return reports_dir(output_dir) / "board_preflight_report.json"


def validation_report_path(output_dir: Path) -> Path:
    return reports_dir(output_dir) / "validation_report.json"


def latest_report_path(output_dir: Path, report_name: str) -> Path:
    return reports_dir(output_dir) / f"{report_name}_report.json"


def round_report_path(output_dir: Path, report_name: str, round_index: int) -> Path:
    return reports_dir(output_dir) / f"{report_name}_report_round_{round_index}.json"


def runtime_round_report_path(output_dir: Path, report_name: str, runtime_round: int) -> Path:
    return runtime_reports_dir(output_dir) / f"{report_name}_report_runtime_{runtime_round}.json"


def repair_context_round_path(output_dir: Path, round_index: int) -> Path:
    return repair_dir(output_dir) / f"repair_context_round_{round_index}.json"


def repair_context_runtime_path(output_dir: Path, runtime_round: int) -> Path:
    return repair_dir(output_dir) / f"repair_context_runtime_{runtime_round}.json"


def model_output_path(output_dir: Path, filename: str) -> Path:
    return model_outputs_dir(output_dir) / filename


def model_write_events_path(output_dir: Path) -> Path:
    return logs_dir(output_dir) / "model_write_events.jsonl"


def git_events_path(output_dir: Path) -> Path:
    return logs_dir(output_dir) / "git_events.jsonl"


def model_calls_path(output_dir: Path) -> Path:
    return logs_dir(output_dir) / "model_calls.jsonl"


def pipeline_summary_path(output_dir: Path) -> Path:
    return output_dir / "pipeline_summary.json"


def first_existing_path(*paths: Path) -> Path | None:
    for path in paths:
        if path.exists():
            return path
    return None


def schematic_artifact_paths(output_dir: Path) -> tuple[Path, Path, Path]:
    return (
        hardware_knowledge_path(output_dir),
        pin_map_path(output_dir),
        raw_schematic_pages_path(output_dir),
    )


def schematic_artifact_path_candidates(output_dir: Path) -> tuple[tuple[Path, Path], tuple[Path, Path], tuple[Path, Path]]:
    return (
        (hardware_knowledge_path(output_dir), output_dir / "hardware_knowledge.md"),
        (pin_map_path(output_dir), output_dir / "pin_map.json"),
        (raw_schematic_pages_path(output_dir), output_dir / "raw_schematic_pages.json"),
    )


def existing_schematic_artifact_paths(output_dir: Path) -> tuple[Path, Path, Path] | None:
    resolved: list[Path] = []
    for preferred, legacy in schematic_artifact_path_candidates(output_dir):
        found = first_existing_path(preferred, legacy)
        if not found:
            return None
        resolved.append(found)
    return tuple(resolved)  # type: ignore[return-value]


def existing_sdk_artifact_paths(output_dir: Path) -> tuple[Path, Path] | None:
    manifest = first_existing_path(sdk_manifest_path(output_dir), output_dir / "sdk_manifest.json")
    api_index = first_existing_path(sdk_api_index_path(output_dir), output_dir / "sdk_api_index.json")
    if not manifest or not api_index:
        return None
    return manifest, api_index


ROOT_FILE_MOVES = {
    "hardware_knowledge.md": Path(ANALYSIS_DIR) / "hardware_knowledge.md",
    "pin_map.json": Path(ANALYSIS_DIR) / "pin_map.json",
    "board_profile.json": Path(ANALYSIS_DIR) / "board_profile.json",
    "raw_schematic_pages.json": Path(ANALYSIS_DIR) / "raw_schematic_pages.json",
    "sdk_manifest.json": Path(SDK_DIR) / "sdk_manifest.json",
    "sdk_api_index.json": Path(SDK_DIR) / "sdk_api_index.json",
    "board_preflight_report.json": Path(REPORTS_DIR) / "board_preflight_report.json",
    "validation_report.json": Path(REPORTS_DIR) / "validation_report.json",
    "build_report.json": Path(REPORTS_DIR) / "build_report.json",
    "static_quality_report.json": Path(REPORTS_DIR) / "static_quality_report.json",
    "flash_report.json": Path(REPORTS_DIR) / "flash_report.json",
    "serial_debug_report.json": Path(REPORTS_DIR) / "serial_debug_report.json",
    "runtime_log_gate_report.json": Path(REPORTS_DIR) / "runtime_log_gate_report.json",
    "verify_report.json": Path(REPORTS_DIR) / "verify_report.json",
    "git_events.jsonl": Path(LOGS_DIR) / "git_events.jsonl",
    "model_write_events.jsonl": Path(LOGS_DIR) / "model_write_events.jsonl",
}

ROOT_DIR_MOVES = {
    "schematic_pages": Path(ANALYSIS_DIR) / "schematic_pages",
}

ROOT_PATTERN_MOVES = (
    ("flash_report_runtime_*.json", Path(REPORTS_DIR) / RUNTIME_REPORTS_DIR),
    ("serial_debug_report_runtime_*.json", Path(REPORTS_DIR) / RUNTIME_REPORTS_DIR),
    ("runtime_log_gate_report_runtime_*.json", Path(REPORTS_DIR) / RUNTIME_REPORTS_DIR),
    ("verify_report_runtime_*.json", Path(REPORTS_DIR) / RUNTIME_REPORTS_DIR),
    ("repair_context_round_*.json", Path(REPAIR_DIR)),
    ("repair_context_runtime_*.json", Path(REPAIR_DIR)),
    ("deepseek_plan*.md", Path(MODEL_OUTPUTS_DIR)),
    ("deepseek_response*.md", Path(MODEL_OUTPUTS_DIR)),
    ("opencode_response*.md", Path(MODEL_OUTPUTS_DIR)),
)


def organize_output_tree(output_dir: Path) -> list[dict[str, str]]:
    if not output_dir.exists() or not output_dir.is_dir():
        return []
    moved: list[dict[str, str]] = []
    for name, relative_target in ROOT_DIR_MOVES.items():
        _move_known_path(output_dir, output_dir / name, output_dir / relative_target, moved)
    for name, relative_target in ROOT_FILE_MOVES.items():
        _move_known_path(output_dir, output_dir / name, output_dir / relative_target, moved)
    for pattern, relative_dir in ROOT_PATTERN_MOVES:
        for path in sorted(output_dir.glob(pattern)):
            _move_known_path(output_dir, path, output_dir / relative_dir / path.name, moved)
    return moved


def _move_known_path(output_dir: Path, source: Path, target: Path, moved: list[dict[str, str]]) -> None:
    if not source.exists() or source == target:
        return
    source_is_dir = source.is_dir()
    if source.is_dir() and target.exists() and target.is_dir():
        for child in sorted(source.iterdir()):
            _move_known_path(output_dir, child, target / child.name, moved)
        try:
            source.rmdir()
        except OSError:
            return
        moved.append({"from": _rel(source, output_dir) + "/", "to": _rel(target, output_dir) + "/", "mode": "merged"})
        return

    target.parent.mkdir(parents=True, exist_ok=True)
    actual_target = target
    mode = "moved"
    if target.exists():
        if source.is_file() and target.is_file() and filecmp.cmp(source, target, shallow=False):
            source.unlink()
            moved.append({"from": _rel(source, output_dir), "to": _rel(target, output_dir), "mode": "deduped"})
            return
        actual_target = _unique_target(target)
        mode = "moved_conflict"
    shutil.move(str(source), str(actual_target))
    suffix = "/" if source_is_dir else ""
    moved.append({"from": _rel(source, output_dir) + suffix, "to": _rel(actual_target, output_dir) + suffix, "mode": mode})


def _unique_target(target: Path) -> Path:
    stem = target.stem
    suffix = target.suffix
    parent = target.parent
    for index in range(1, 1000):
        candidate = parent / f"{stem}_legacy_{index}{suffix}"
        if not candidate.exists():
            return candidate
    raise FileExistsError(f"too many conflicting output files for {target}")


def _rel(path: Path, output_dir: Path) -> str:
    return (Path("output") / path.relative_to(output_dir)).as_posix()
