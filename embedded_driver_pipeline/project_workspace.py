from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .document_router import build_document_index, summarize_document_index
from .json_tools import dumps_pretty
from .board_profile import ensure_board_profile
from .agent_overlay import snapshot_agent_overlay
from .codegen_profiles import default_power_profile, default_project_base, default_resource_budget, default_rtos_profile
from .cubemx_project import build_ioc_summary, compact_ioc_summary, project_base_for_output, save_cubemx_project_files
from .mcu_capability import platform_context
from .protocol_spreadsheet import SPREADSHEET_SUFFIXES
from .output_layout import (
    ANALYSIS_DIR,
    LOGS_DIR,
    MODEL_OUTPUTS_DIR,
    REPAIR_DIR,
    REPORTS_DIR,
    SDK_DIR,
    board_profile_path,
    existing_schematic_artifact_paths,
    first_existing_path,
    organize_output_tree,
    pin_map_path,
    schematic_artifact_path_candidates,
)
from .prompt_language import CHINESE_VISIBLE_REASONING_RULE


DEFAULT_USER_FILE_ROOT = Path("user_file")
TEXT_SUFFIXES = {".c", ".h", ".cpp", ".hpp", ".md", ".txt", ".json", ".yaml", ".yml", ".ini", ".cfg", ".ld", ".s", ".S"}
VISUAL_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
CONTROL_FILES = {
    "project.json",
    "chat_history.jsonl",
    "repair_chat.jsonl",
    "project_context.json",
    "project_config.json",
    "requirements.md",
}
CODE_AGENT_STATE_DIR = ".embedded_agent"
CODE_AGENT_SESSION_STATE_FILE = "code_agent_session.json"
PROJECT_DERIVED_INPUTS = {"derived/selected_manuals.md"}
PARSED_ARTIFACTS = (
    "output/analysis/hardware_knowledge.md",
    "output/analysis/pin_map.json",
    "output/analysis/board_profile.json",
)
LEGACY_PARSED_ARTIFACTS = ("output/hardware_knowledge.md", "output/pin_map.json", "output/board_profile.json")
HARDWARE_VERIFICATION_REQUIRED = (
    "output/analysis/hardware_knowledge.md",
    "output/analysis/pin_map.json",
    "output/analysis/board_profile.json",
)
GENERATED_OUTPUT_KEEP = {
    ANALYSIS_DIR,
    "base_project",
    "agent_overlay",
}
GENERATED_STM32_ROLLBACK_DIRS = ("stm32_project", MODEL_OUTPUTS_DIR, REPAIR_DIR, SDK_DIR)
GENERATED_STM32_ROLLBACK_FILES = (
    "pipeline_summary.json",
    "build_report.json",
    "flash_report.json",
    "verify_report.json",
)
GENERATED_STM32_ROLLBACK_PATTERNS = (
    "deepseek_plan*.md",
    "deepseek_response*.md",
    "opencode_response*.md",
    "repair_context_round_*.json",
)


@dataclass(frozen=True)
class ProjectWorkspace:
    name: str
    root: Path
    uploads_dir: Path
    metadata_path: Path
    chat_path: Path
    repair_chat_path: Path
    context_path: Path
    output_dir: Path


def safe_project_name(value: str) -> str:
    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())
    name = name.strip("._-")
    if not name:
        raise ValueError("project_name is required")
    if name in {".", ".."}:
        raise ValueError("invalid project_name")
    return name[:80]


def create_project(root: Path, project_name: str) -> ProjectWorkspace:
    name = safe_project_name(project_name)
    workspace = workspace_for(root, name)
    if workspace.root.exists() and any(workspace.root.iterdir()):
        raise FileExistsError(f"项目已存在：{name}。请打开已有项目，或换一个新项目名称。")
    workspace.root.mkdir(parents=True, exist_ok=True)
    workspace.uploads_dir.mkdir(exist_ok=True)
    workspace.output_dir.mkdir(parents=True, exist_ok=True)
    metadata = {
        "project_name": name,
        "status": "created",
        "created_at": _now(),
        "updated_at": _now(),
    }
    workspace.metadata_path.write_text(dumps_pretty(metadata), encoding="utf-8")
    return workspace


def delete_project(root: Path, project_name: str) -> dict[str, Any]:
    name = safe_project_name(project_name)
    workspace = workspace_for(root, name)
    if not workspace.root.exists():
        raise FileNotFoundError(f"project not found: {name}")
    shutil.rmtree(workspace.root)
    return {"deleted": name}


def code_agent_session_state_path(workspace: ProjectWorkspace) -> Path:
    return workspace.root / CODE_AGENT_STATE_DIR / CODE_AGENT_SESSION_STATE_FILE


def mark_code_agent_session_cleared(workspace: ProjectWorkspace, reason: str) -> Path:
    path = code_agent_session_state_path(workspace)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "session_id": "",
        "cleared": True,
        "reason": reason,
        "updated_at": _now(),
    }
    path.write_text(dumps_pretty(payload), encoding="utf-8")
    return path


def delete_generated_project_outputs(workspace: ProjectWorkspace) -> dict[str, Any]:
    if not workspace.root.exists():
        raise FileNotFoundError(f"project not found: {workspace.name}")
    removed: list[str] = []
    organize_output_tree(workspace.output_dir)

    for path in (
        workspace.chat_path,
        workspace.repair_chat_path,
        workspace.root / "requirements.md",
        workspace.root / "project_config.json",
    ):
        if path.exists():
            path.unlink()
            removed.append(path.relative_to(workspace.root).as_posix())

    if workspace.context_path.exists():
        workspace.context_path.unlink()
        removed.append(workspace.context_path.relative_to(workspace.root).as_posix())

    logs_dir = workspace.root / "logs"
    if logs_dir.exists():
        shutil.rmtree(logs_dir)
        removed.append("logs/")

    if workspace.output_dir.exists():
        for child in sorted(workspace.output_dir.iterdir()):
            if child.name in GENERATED_OUTPUT_KEEP:
                continue
            rel = child.relative_to(workspace.root).as_posix()
            if child.is_dir():
                shutil.rmtree(child)
                removed.append(rel + "/")
            else:
                child.unlink()
                removed.append(rel)

    metadata = read_metadata(workspace)
    metadata.pop("generated_project_dir", None)
    metadata["status"] = "generated_cleared"
    metadata["updated_at"] = _now()
    workspace.metadata_path.write_text(dumps_pretty(metadata), encoding="utf-8")
    mark_code_agent_session_cleared(workspace, "generated_project_outputs_deleted")
    refresh_project_context(workspace)
    return {
        "removed": removed,
        "kept": [
            "uploads/",
            "uploads/cubemx_project/",
            "output/base_project/",
            "output/agent_overlay/",
            "output/analysis/hardware_knowledge.md",
            "output/analysis/pin_map.json",
            "output/analysis/board_profile.json",
            "output/analysis/raw_schematic_pages.json",
            "output/analysis/schematic_pages/",
        ],
    }


def rollback_generated_stm32_project(workspace: ProjectWorkspace) -> dict[str, Any]:
    if not workspace.root.exists():
        raise FileNotFoundError(f"project not found: {workspace.name}")
    removed: list[str] = []
    organize_output_tree(workspace.output_dir)

    if workspace.repair_chat_path.exists():
        workspace.repair_chat_path.unlink()
        removed.append(workspace.repair_chat_path.relative_to(workspace.root).as_posix())

    if workspace.output_dir.exists():
        for name in GENERATED_STM32_ROLLBACK_DIRS:
            _remove_project_output_path(workspace, workspace.output_dir / name, removed)
        for name in GENERATED_STM32_ROLLBACK_FILES:
            _remove_project_output_path(workspace, workspace.output_dir / name, removed)
        for pattern in GENERATED_STM32_ROLLBACK_PATTERNS:
            for path in sorted(workspace.output_dir.glob(pattern)):
                _remove_project_output_path(workspace, path, removed)
        _remove_stm32_report_outputs(workspace, removed)
        _remove_stm32_log_outputs(workspace, removed)

    metadata = read_metadata(workspace)
    for key in ("generated_project_dir", "template_name", "template_status", "template_error"):
        metadata.pop(key, None)
    metadata["status"] = "stm32_project_removed"
    metadata["updated_at"] = _now()
    workspace.metadata_path.write_text(dumps_pretty(metadata), encoding="utf-8")
    mark_code_agent_session_cleared(workspace, "generated_stm32_project_rolled_back")
    refresh_project_context(workspace)
    return {
        "removed": removed,
        "kept": [
            "chat_history.jsonl",
            "requirements.md",
            "project_config.json",
            "uploads/",
            "output/analysis/hardware_knowledge.md",
            "output/analysis/pin_map.json",
            "output/analysis/board_profile.json",
            "output/analysis/raw_schematic_pages.json",
            "output/analysis/schematic_pages/",
            "output/reports/board_preflight_report.json",
        ],
    }


def generated_stm32_cleanup_status(workspace: ProjectWorkspace) -> dict[str, Any]:
    if not workspace.root.exists():
        return {"available": False, "count": 0, "paths": []}
    paths = _generated_stm32_cleanup_paths(workspace)
    return {"available": bool(paths), "count": len(paths), "paths": paths}


def _generated_stm32_cleanup_paths(workspace: ProjectWorkspace) -> list[str]:
    if not workspace.output_dir.exists():
        return []
    organize_output_tree(workspace.output_dir)
    paths: list[str] = []

    def add(path: Path) -> None:
        if not path.exists():
            return
        rel = path.relative_to(workspace.root).as_posix()
        if path.is_dir():
            rel += "/"
        if rel not in paths:
            paths.append(rel)

    for name in GENERATED_STM32_ROLLBACK_DIRS:
        add(workspace.output_dir / name)
    for name in GENERATED_STM32_ROLLBACK_FILES:
        add(workspace.output_dir / name)
    for pattern in GENERATED_STM32_ROLLBACK_PATTERNS:
        for path in sorted(workspace.output_dir.glob(pattern)):
            add(path)

    reports_dir = workspace.output_dir / REPORTS_DIR
    if reports_dir.exists():
        for child in sorted(reports_dir.iterdir()):
            if child.name == "board_preflight_report.json":
                continue
            add(child)

    logs_dir = workspace.output_dir / LOGS_DIR
    for name in ("git_events.jsonl", "model_write_events.jsonl", "opencode_events"):
        add(logs_dir / name)
    return paths


def _remove_project_output_path(workspace: ProjectWorkspace, path: Path, removed: list[str]) -> None:
    if not path.exists():
        return
    rel = path.relative_to(workspace.root).as_posix()
    if path.is_dir():
        shutil.rmtree(path)
        removed.append(rel + "/")
    else:
        path.unlink()
        removed.append(rel)


def _remove_stm32_report_outputs(workspace: ProjectWorkspace, removed: list[str]) -> None:
    reports_dir = workspace.output_dir / REPORTS_DIR
    if not reports_dir.exists():
        return
    for child in sorted(reports_dir.iterdir()):
        if child.name == "board_preflight_report.json":
            continue
        _remove_project_output_path(workspace, child, removed)
    try:
        reports_dir.rmdir()
    except OSError:
        return
    removed.append((reports_dir.relative_to(workspace.root).as_posix()) + "/")


def _remove_stm32_log_outputs(workspace: ProjectWorkspace, removed: list[str]) -> None:
    logs_dir = workspace.output_dir / LOGS_DIR
    for name in ("git_events.jsonl", "model_write_events.jsonl", "opencode_events"):
        _remove_project_output_path(workspace, logs_dir / name, removed)
    try:
        logs_dir.rmdir()
    except OSError:
        return
    removed.append((logs_dir.relative_to(workspace.root).as_posix()) + "/")


def workspace_for(root: Path, project_name: str) -> ProjectWorkspace:
    name = safe_project_name(project_name)
    project_root = (root / name).resolve()
    base = root.resolve()
    try:
        project_root.relative_to(base)
    except ValueError as exc:
        raise ValueError("project path escapes user_file root") from exc
    return ProjectWorkspace(
        name=name,
        root=project_root,
        uploads_dir=project_root / "uploads",
        metadata_path=project_root / "project.json",
        chat_path=project_root / "chat_history.jsonl",
        repair_chat_path=project_root / "repair_chat.jsonl",
        context_path=project_root / "project_context.json",
        output_dir=project_root / "output",
    )


def list_projects(root: Path) -> list[dict[str, Any]]:
    root.mkdir(parents=True, exist_ok=True)
    projects: list[dict[str, Any]] = []
    for path in sorted(root.iterdir()):
        if not path.is_dir():
            continue
        workspace = workspace_for(root, path.name)
        metadata = read_metadata(workspace)
        metadata["file_count"] = len(list_project_files(workspace))
        metadata["root"] = str(workspace.root)
        projects.append(metadata)
    return projects


def read_metadata(workspace: ProjectWorkspace) -> dict[str, Any]:
    if not workspace.metadata_path.exists():
        return {"project_name": workspace.name, "status": "missing_metadata"}
    return json.loads(workspace.metadata_path.read_text(encoding="utf-8"))


def update_metadata(workspace: ProjectWorkspace, updates: dict[str, Any]) -> dict[str, Any]:
    metadata = read_metadata(workspace)
    metadata.update(updates)
    metadata["updated_at"] = _now()
    workspace.metadata_path.write_text(dumps_pretty(metadata), encoding="utf-8")
    ensure_workspace_board_profile(workspace, metadata=metadata)
    return metadata


def ensure_workspace_board_profile(workspace: ProjectWorkspace, metadata: dict[str, Any] | None = None) -> Path | None:
    return ensure_board_profile(
        project_name=workspace.name,
        workspace_root=workspace.root,
        output_dir=workspace.output_dir,
        metadata=metadata if metadata is not None else read_metadata(workspace),
    )


def hardware_verification_status(workspace: ProjectWorkspace) -> dict[str, Any]:
    ensure_workspace_board_profile(workspace)
    artifacts = hardware_verification_artifacts(workspace)
    artifact_paths = {item["path"] for item in artifacts}
    missing = [path for path in HARDWARE_VERIFICATION_REQUIRED if path not in artifact_paths]
    digest = hardware_verification_digest(workspace, artifacts)
    metadata = read_metadata(workspace)
    stored_digest = str(metadata.get("hardware_verified_digest") or "")
    verified = (
        not missing
        and bool(metadata.get("hardware_verified"))
        and stored_digest == digest
    )
    legacy_digest_migrated = False
    if (
        not verified
        and not missing
        and bool(metadata.get("hardware_verified"))
        and not metadata.get("hardware_verified_digest_version")
        and _legacy_hardware_verification_still_applies(workspace, artifacts, metadata)
    ):
        verified = True
        legacy_digest_migrated = True
    return {
        "ready": not missing,
        "verified": verified,
        "missing": missing,
        "digest": digest,
        "artifacts": artifacts,
        "verified_at": metadata.get("hardware_verified_at") if verified else None,
        "verified_by": metadata.get("hardware_verified_by") if verified else None,
        "legacy_digest_migrated": legacy_digest_migrated,
    }


def confirm_hardware_verification(workspace: ProjectWorkspace, confirm: str) -> dict[str, Any]:
    if confirm.strip().lower() != "yes":
        raise ValueError("confirm must be yes")
    status = hardware_verification_status(workspace)
    if not status["ready"]:
        raise ValueError("硬件解析产物不完整，不能确认：" + "；".join(status["missing"]))
    metadata = update_metadata(
        workspace,
        {
            "hardware_verified": True,
            "hardware_verified_at": _now(),
            "hardware_verified_by": "human",
            "hardware_verified_digest": status["digest"],
            "hardware_verified_digest_version": 2,
        },
    )
    return {
        **hardware_verification_status(workspace),
        "metadata_updated_at": metadata.get("updated_at"),
    }


def hardware_verification_artifacts(workspace: ProjectWorkspace) -> list[dict[str, Any]]:
    ensure_workspace_board_profile(workspace)
    artifacts: list[dict[str, Any]] = []
    seen: set[str] = set()
    for preferred_rel, legacy_rel in zip(PARSED_ARTIFACTS, LEGACY_PARSED_ARTIFACTS, strict=True):
        preferred = workspace.root / preferred_rel
        legacy = workspace.root / legacy_rel
        path = first_existing_path(preferred, legacy)
        if not path or not path.is_file():
            continue
        rel = preferred_rel if path == preferred else legacy_rel
        stat = path.stat()
        artifacts.append(
            {
                "path": rel,
                "bytes": stat.st_size,
                "sha256": sha256_file(path),
                "kind": file_kind(path),
                "updated_at": int(stat.st_mtime),
                "required": rel in HARDWARE_VERIFICATION_REQUIRED,
                "note": "硬件解析产物",
            }
        )
        seen.add(rel)
    for rel, note in _review_artifact_paths(workspace):
        if rel in seen:
            continue
        path = workspace.root / rel
        if not path.is_file():
            continue
        stat = path.stat()
        artifacts.append(
            {
                "path": rel,
                "bytes": stat.st_size,
                "sha256": sha256_file(path),
                "kind": file_kind(path),
                "updated_at": int(stat.st_mtime),
                "required": False,
                "note": note,
            }
        )
        seen.add(rel)
    return artifacts


def _review_artifact_paths(workspace: ProjectWorkspace) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    index = build_document_index(workspace.root, list_project_files(workspace))
    module_knowledge = workspace.root / str(index.get("module_knowledge_path", "derived/module_knowledge.md"))
    if module_knowledge.exists():
        result.append((module_knowledge.relative_to(workspace.root).as_posix(), "模块资料索引，包含 Excel 协议解析摘要"))
    for doc in index.get("documents", []):
        outputs = doc.get("parsed_outputs") if isinstance(doc.get("parsed_outputs"), dict) else {}
        for key in ("markdown", "manifest"):
            rel = str(outputs.get(key) or "")
            if rel:
                result.append((rel, "Excel 通信协议解析产物" if key == "markdown" else "Excel 通信协议结构化 JSON"))
    return result


def hardware_verification_digest(workspace: ProjectWorkspace, artifacts: list[dict[str, Any]] | None = None) -> str:
    metadata = read_metadata(workspace)
    artifact_items = artifacts if artifacts is not None else hardware_verification_artifacts(workspace)
    stable_artifacts = [item for item in artifact_items if item.get("required")]
    source_files = [
        {
            "path": item["path"],
            "sha256": item["sha256"],
        }
        for item in list_project_files(workspace)
        if str(item.get("path", "")).startswith("uploads/")
    ]
    payload = {
        "target_chip": metadata.get("target_chip") or "",
        "target_package": metadata.get("target_package") or "",
        "source_files": source_files,
        "artifacts": [{"path": item["path"], "sha256": item["sha256"]} for item in stable_artifacts],
    }
    payload_bytes = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload_bytes).hexdigest()


def _legacy_hardware_verification_still_applies(
    workspace: ProjectWorkspace,
    artifacts: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> bool:
    """Keep old confirmations valid when only derived review files changed.

    Older versions included optional derived files such as derived/module_knowledge.md
    in the hardware confirmation digest. Those files may be rewritten by context
    refreshes and should not force the user back to hardware review.
    """

    verified_at = _parse_utc_time(str(metadata.get("hardware_verified_at") or ""))
    if verified_at is None:
        return False
    cutoff = verified_at.timestamp() + 1.0
    for item in list_project_files(workspace):
        rel = str(item.get("path") or "")
        if not rel.startswith("uploads/"):
            continue
        path = workspace.root / rel
        if path.exists() and path.stat().st_mtime > cutoff:
            return False
    for item in artifacts:
        if not item.get("required"):
            continue
        path = workspace.root / str(item.get("path") or "")
        if path.exists() and path.stat().st_mtime > cutoff:
            return False
    return True


def _parse_utc_time(value: str) -> datetime | None:
    if not value:
        return None
    try:
        if value.endswith("Z"):
            return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except ValueError:
        return None


def save_upload(workspace: ProjectWorkspace, filename: str, data: bytes) -> Path:
    upload_dir = workspace.root / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = _safe_filename(filename)
    target = upload_dir / safe_name
    if target.exists():
        stem = target.stem
        suffix = target.suffix
        target = upload_dir / f"{stem}_{int(time.time())}{suffix}"
    target.write_bytes(data)
    update_metadata(workspace, {"status": "files_uploaded"})
    refresh_project_context(workspace)
    return target


def delete_upload(workspace: ProjectWorkspace, relative_path: str) -> dict[str, Any]:
    rel = Path(str(relative_path or "").strip())
    if not rel.parts or rel.is_absolute() or ".." in rel.parts:
        raise ValueError("invalid upload path")
    if rel.parts[0] != "uploads":
        raise ValueError("只能删除当前项目 uploads/ 下的资料文件")
    if len(rel.parts) >= 2 and rel.parts[1] == "cubemx_project":
        raise ValueError("CubeMX 工程基座请在工程基座步骤回退或重新上传，不能作为普通资料删除")
    target = (workspace.root / rel).resolve()
    root = workspace.root.resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError("invalid upload path") from exc
    if not target.exists() or not target.is_file():
        raise FileNotFoundError(f"资料文件不存在：{relative_path}")
    target.unlink()
    current = target.parent
    while current != workspace.uploads_dir and current != workspace.root and current.exists():
        try:
            current.rmdir()
        except OSError:
            break
        current = current.parent
    update_metadata(workspace, {"status": "files_updated"})
    refresh_project_context(workspace)
    return {"deleted": rel.as_posix()}


def save_cubemx_project_upload(workspace: ProjectWorkspace, files: list[tuple[str, bytes]]) -> dict[str, Any]:
    overlay_snapshot = snapshot_agent_overlay(workspace.output_dir, workspace.output_dir / "stm32_project")
    result = save_cubemx_project_files(workspace.root, workspace.output_dir, files)
    removed: list[str] = []
    project_base = result.get("project_base") if isinstance(result.get("project_base"), dict) else default_project_base()
    upload_ready = result.get("status") == "ready" and project_base.get("type") == "cubemx_project"
    if upload_ready:
        _remove_project_output_path(workspace, workspace.output_dir / "stm32_project", removed)
        mark_code_agent_session_cleared(workspace, "cubemx_project_base_uploaded")
    current_metadata = read_metadata(workspace)
    metadata_updates = {
        "status": "cubemx_project_uploaded" if upload_ready else "cubemx_project_rejected",
        "project_base": project_base,
        "template_status": "ready" if upload_ready else current_metadata.get("template_status", "skipped"),
        "template_name": "CubeMX 工程基座" if upload_ready else current_metadata.get("template_name", ""),
        "template_error": "; ".join(str(item) for item in result.get("blockers", [])),
    }
    if upload_ready:
        metadata_updates["generated_project_dir"] = ""
    update_metadata(workspace, metadata_updates)
    refresh_project_context(workspace)
    return {**result, "removed_generated_project": removed, "agent_overlay": overlay_snapshot}


def list_project_files(workspace: ProjectWorkspace) -> list[dict[str, Any]]:
    files: list[dict[str, Any]] = []
    if not workspace.root.exists():
        return files
    for path in _iter_workspace_input_files(workspace.root):
        rel = path.relative_to(workspace.root).as_posix()
        if rel in CONTROL_FILES:
            continue
        if rel.startswith("derived/") and rel not in PROJECT_DERIVED_INPUTS:
            continue
        stat = path.stat()
        files.append(
            {
                "path": rel,
                "bytes": stat.st_size,
                "sha256": sha256_file(path),
                "kind": file_kind(path),
                "updated_at": int(stat.st_mtime),
            }
        )
    return files


def _iter_workspace_input_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for current, dirnames, filenames in os.walk(root):
        rel_parts = Path(current).relative_to(root).parts
        if rel_parts and rel_parts[0] in {"output", "logs", ".git", "__pycache__", CODE_AGENT_STATE_DIR, "workflow"}:
            dirnames[:] = []
            continue
        if len(rel_parts) >= 2 and rel_parts[:2] == ("uploads", "cubemx_project"):
            dirnames[:] = []
            continue
        dirnames[:] = [
            name
            for name in dirnames
            if name not in {"output", "logs", ".git", "__pycache__", CODE_AGENT_STATE_DIR, "workflow"}
        ]
        current_path = Path(current)
        for filename in sorted(filenames):
            files.append(current_path / filename)
    return files


def refresh_project_context(workspace: ProjectWorkspace) -> dict[str, Any]:
    organize_output_tree(workspace.output_dir)
    metadata = read_metadata(workspace)
    ensure_workspace_board_profile(workspace, metadata=metadata)
    files = list_project_files(workspace)
    document_index = build_document_index(workspace.root, files)
    parsed = parsed_artifacts(workspace, include_text=False)
    platform = platform_context(metadata.get("target_vendor") or "", metadata.get("target_chip") or "")
    project_base = project_base_for_output(workspace.output_dir)
    cubemx_ioc_summary = _load_cubemx_ioc_summary(project_base)
    digest_source = {
        "files": files,
        "document_index": document_index.get("digest"),
        "parsed_artifacts": parsed,
        "platform": platform,
        "project_base": project_base,
        "cubemx_ioc_summary": cubemx_ioc_summary,
    }
    digest = hashlib.sha256(json.dumps(digest_source, sort_keys=True).encode("utf-8")).hexdigest()
    existing = None
    if workspace.context_path.exists():
        existing = json.loads(workspace.context_path.read_text(encoding="utf-8"))
    if existing and existing.get("digest") == digest and existing.get("document_index") and "parsed_artifacts" in existing:
        return existing

    snippets = []
    for item in files:
        if item["kind"] not in {"text"}:
            continue
        path = workspace.root / item["path"]
        snippets.append(
            {
                "path": item["path"],
                "kind": item["kind"],
                "bytes": item["bytes"],
                "sha256": item["sha256"],
                "text_excerpt": extract_text_excerpt(path, limit=1500),
            }
        )
    context = {
        "project_name": workspace.name,
        "digest": digest,
        "generated_at": _now(),
        "files": files,
        "snippets": snippets,
        "document_index": summarize_document_index(document_index),
        "parsed_artifacts": parsed_artifacts(workspace, include_text=True, text_limit=6000),
        "platform": platform,
        "project_base": project_base,
        "cubemx_ioc_summary": cubemx_ioc_summary,
        "cache_note": (
            "这是用于 DeepSeek 上下文缓存的稳定项目前缀。"
            "模型默认用中文回答；技术标识符保持原样。"
            f"{CHINESE_VISIBLE_REASONING_RULE}"
        ),
    }
    workspace.context_path.write_text(dumps_pretty(context), encoding="utf-8")
    return context


def _load_cubemx_ioc_summary(project_base: dict[str, Any]) -> dict[str, Any]:
    path_text = str(project_base.get("ioc_summary_path") or "")
    if not path_text:
        return {"available": False}
    path = Path(path_text)
    if not path.exists():
        return {"available": False, "path": path_text, "missing": True}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"available": False, "path": path_text, "parse_error": True}
    needs_rebuild = (
        bool(data.get("available"))
        and (
            int(data.get("schema_version") or 0) < 2
            or "summary_lines" not in data
            or "generated_init" not in data
        )
    )
    if needs_rebuild:
        project_root = Path(str(project_base.get("project_root") or project_base.get("path") or ""))
        if project_root.exists():
            data = build_ioc_summary(project_root)
            try:
                path.write_text(dumps_pretty(data), encoding="utf-8")
            except OSError:
                pass
    return compact_ioc_summary(data)


def append_chat(
    workspace: ProjectWorkspace,
    role: str,
    content: str,
    usage: dict[str, Any] | None = None,
    reasoning_content: str | None = None,
) -> None:
    _append_chat_record(workspace.chat_path, role, content, usage=usage, reasoning_content=reasoning_content)


def append_repair_chat(
    workspace: ProjectWorkspace,
    role: str,
    content: str,
    usage: dict[str, Any] | None = None,
    reasoning_content: str | None = None,
) -> None:
    _append_chat_record(workspace.repair_chat_path, role, content, usage=usage, reasoning_content=reasoning_content)


def _append_chat_record(
    path: Path,
    role: str,
    content: str,
    usage: dict[str, Any] | None = None,
    reasoning_content: str | None = None,
) -> None:
    record = {
        "time": _now(),
        "role": role,
        "content": content,
        "usage": usage,
    }
    if reasoning_content:
        record["reasoning_content"] = reasoning_content
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def read_chat(workspace: ProjectWorkspace, limit: int = 50) -> list[dict[str, Any]]:
    return _read_chat_records(workspace.chat_path, limit=limit)


def read_repair_chat(workspace: ProjectWorkspace, limit: int = 50) -> list[dict[str, Any]]:
    return _read_chat_records(workspace.repair_chat_path, limit=limit)


def _read_chat_records(path: Path, limit: int = 50) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines if line.strip()]
    return records[-limit:]


def visual_documents(workspace: ProjectWorkspace) -> list[Path]:
    candidates = []
    for item in list_project_files(workspace):
        path = workspace.root / item["path"]
        if path.suffix.lower() in VISUAL_SUFFIXES:
            candidates.append(path)
    return candidates


def vision_documents(workspace: ProjectWorkspace) -> list[Path]:
    index = build_document_index(workspace.root, list_project_files(workspace))
    candidates = []
    for item in index.get("vision_pages", []):
        image_path = Path(str(item.get("image_path", "")))
        path = image_path if image_path.is_absolute() else workspace.root / image_path
        if path.exists():
            candidates.append(path)
    return candidates


def module_documents(workspace: ProjectWorkspace) -> list[Path]:
    candidates = []
    requirements_path = workspace.root / "requirements.md"
    if requirements_path.exists():
        candidates.append(requirements_path)
    selected_manuals_path = workspace.root / "derived" / "selected_manuals.md"
    if selected_manuals_path.exists():
        candidates.append(selected_manuals_path)
    index = build_document_index(workspace.root, list_project_files(workspace))
    module_knowledge = workspace.root / str(index.get("module_knowledge_path", "derived/module_knowledge.md"))
    if module_knowledge.exists():
        candidates.append(module_knowledge)
    return candidates


def parsed_artifacts(workspace: ProjectWorkspace, include_text: bool = False, text_limit: int = 8000) -> list[dict[str, Any]]:
    artifacts: list[dict[str, Any]] = []
    for rel, path in _parsed_artifact_paths(workspace):
        stat = path.stat()
        item: dict[str, Any] = {
            "path": rel,
            "bytes": stat.st_size,
            "sha256": sha256_file(path),
            "kind": file_kind(path),
            "updated_at": int(stat.st_mtime),
        }
        if include_text:
            item["text_excerpt"] = extract_text_excerpt(path, limit=text_limit)
        artifacts.append(item)
    return artifacts


def parsed_artifact_context(workspace: ProjectWorkspace, total_limit: int = 60_000) -> list[dict[str, Any]]:
    artifacts: list[dict[str, Any]] = []
    remaining = total_limit
    for rel, path in _parsed_artifact_paths(workspace):
        if remaining <= 0:
            break
        text = extract_text_excerpt(path, limit=remaining)
        remaining -= len(text)
        artifacts.append(
            {
                "path": rel,
                "sha256": sha256_file(path),
                "text": text,
            }
        )
    return artifacts


def _parsed_artifact_paths(workspace: ProjectWorkspace) -> list[tuple[str, Path]]:
    result: list[tuple[str, Path]] = []
    for preferred_rel, legacy_rel in zip(PARSED_ARTIFACTS, LEGACY_PARSED_ARTIFACTS, strict=True):
        preferred = workspace.root / preferred_rel
        legacy = workspace.root / legacy_rel
        path = first_existing_path(preferred, legacy)
        if not path or not path.is_file():
            continue
        rel = preferred_rel if path == preferred else legacy_rel
        result.append((rel, path))
    return result


def hardware_facts(workspace: ProjectWorkspace) -> dict[str, Any]:
    ensure_workspace_board_profile(workspace)
    path = first_existing_path(pin_map_path(workspace.output_dir), workspace.output_dir / "pin_map.json")
    if not path:
        return {}
    try:
        pin_map = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}

    modules = [item for item in pin_map.get("modules", []) if isinstance(item, dict)]
    peripherals = [item for item in pin_map.get("peripherals", []) if isinstance(item, dict)]
    pins = [item for item in pin_map.get("pins", []) if isinstance(item, dict)]
    led_circuits = [item for item in pin_map.get("led_circuits", []) if isinstance(item, dict)]
    circuits = [item for item in pin_map.get("circuits", []) if isinstance(item, dict)]
    compact_modules = _compact_records(modules, 80)
    compact_peripherals = _compact_records(peripherals, 120)
    compact_pins = _compact_records(pins, 180)
    compact_circuits = _compact_records(circuits, 120)
    compact_led_circuits = _compact_records(led_circuits, 80)
    pin_roles = _pin_roles(compact_pins + compact_led_circuits + compact_circuits)

    profile_path = first_existing_path(board_profile_path(workspace.output_dir), workspace.output_dir / "board_profile.json")
    board_profile: dict[str, Any] = {}
    if profile_path:
        try:
            board_profile = json.loads(profile_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            board_profile = {}

    return {
        "source": path.relative_to(workspace.root).as_posix(),
        "board_profile_source": profile_path.relative_to(workspace.root).as_posix() if profile_path else "",
        "target": pin_map.get("target", {}),
        "board_profile": board_profile,
        "authoritative": True,
        "rule": (
            "必须优先使用这些事实，而不是历史 assistant 猜测或常见 STM32 开发板默认值。"
            "如果这里没有某个引脚角色，请回答未知，不要编造。"
            "如果记录中存在电平、极性、复位、电源或连接方向字段，必须按记录处理。"
        ),
        "modules": compact_modules,
        "peripherals": compact_peripherals,
        "pins": compact_pins,
        "circuits": compact_circuits,
        "led_circuits": compact_led_circuits,
        "pin_roles": pin_roles,
    }


def write_project_config(workspace: ProjectWorkspace, catalog_path: Path) -> Path:
    metadata = read_metadata(workspace)
    schematic_files = [str(path) for path in vision_documents(workspace)]
    module_docs = [str(path) for path in module_documents(workspace)]
    artifacts_exist = existing_schematic_artifact_paths(workspace.output_dir) is not None
    if not schematic_files and not artifacts_exist:
        raise ValueError("项目没有可供 Kimi 解析的视觉页，也没有已解析的文本产物")
    target_chip = metadata.get("target_chip") or "UNKNOWN"
    target_package = metadata.get("target_package") or "UNKNOWN"
    project_base = metadata.get("project_base") if isinstance(metadata.get("project_base"), dict) else {}
    cubemx_base = project_base.get("type") == "cubemx_project"
    config = {
        "project_name": workspace.name,
        "schematic_files": schematic_files,
        "target_vendor": metadata.get("target_vendor") or "STMicroelectronics",
        "target_chip": target_chip,
        "target_package": target_package,
        "sdk_path": "" if cubemx_base else ("auto" if target_chip != "UNKNOWN" else ""),
        "st_catalog_path": str(catalog_path.resolve()),
        "auto_resolve_st_sdk": (not cubemx_base) and target_chip != "UNKNOWN",
        "output_dir": str(workspace.output_dir),
        "module_docs": module_docs,
        "flash": {
            "command": "openocd -f interface/stlink.cfg -f target/stm32f1x.cfg -c \"program build/firmware.elf verify reset exit\""
        },
        "reset": {
            "command": "openocd -f interface/stlink.cfg -f target/stm32f1x.cfg -c \"init; reset run; shutdown\""
        },
        "verify": {"command": "./scripts/smoke_verify.sh /dev/ttyUSB0 115200"},
        "make_build": {"command": "make all", "timeout_seconds": 300},
        "make_reset": {"command": "make reset", "timeout_seconds": 60},
        "make_flash": {"command": "make flash", "timeout_seconds": 300},
        "make_verify": {"command": "make verify", "timeout_seconds": 300},
        "serial_debug": {
            "enabled": True,
            "port": "auto",
            "baud": 115200,
            "capture_seconds": 5,
            "max_bytes": 20000,
        },
        "models": {
            "kimi_model": "kimi-k2.6",
            "kimi_base_url": "https://api.moonshot.cn/v1",
            "kimi_api_key_env": "MOONSHOT_API_KEY",
            "deepseek_model": "deepseek-v4-pro",
            "deepseek_base_url": "https://api.deepseek.com",
            "deepseek_api_key_env": "DEEPSEEK_API_KEY",
            "reasoning_effort": "high",
            "kimi_timeout_seconds": 600,
            "deepseek_timeout_seconds": 600,
            "kimi_thinking_enabled": False,
            "kimi_max_completion_tokens": 4096,
            "kimi_image_input_mode": "base64",
            "deepseek_max_tokens": 32000,
            "deepseek_stream": True,
        },
        "code_agent": {
            "backend": os.environ.get("EMBEDDED_CODE_AGENT_BACKEND", "opencode"),
            "command": os.environ.get(
                "OPENCODE_COMMAND",
                str((Path(__file__).resolve().parent.parent / "scripts" / "run_opencode_source_bridge.sh").resolve()),
            ),
            "model": os.environ.get("OPENCODE_MODEL", "deepseek/deepseek-v4-pro"),
            "agent": os.environ.get("OPENCODE_AGENT", "embedded-stm32"),
            "variant": os.environ.get("OPENCODE_VARIANT", "agent"),
            "timeout_seconds": int(os.environ.get("OPENCODE_TIMEOUT_SECONDS", "900")),
            "idle_timeout_seconds": int(os.environ.get("OPENCODE_IDLE_TIMEOUT_SECONDS", "180")),
            "dangerously_skip_permissions": os.environ.get("OPENCODE_SKIP_PERMISSIONS", "1") not in {"0", "false", "False"},
        },
        "project_base": project_base_for_output(workspace.output_dir),
        "power_profile": default_power_profile(),
        "resource_budget": default_resource_budget(),
        "rtos_profile": default_rtos_profile(),
        "pdf_dpi": 150,
        "max_repair_rounds": 2,
        "module_milestone_debug": os.environ.get("EMBEDDED_MODULE_MILESTONE_DEBUG", "0") in {"1", "true", "True"},
        "sdk_max_files": 5000,
        "sdk_max_api_entries": 2500,
        "reuse_schematic_artifacts": True,
        "reuse_sdk_index": True,
        "reuse_generated_project": True,
    }
    path = workspace.root / "project_config.json"
    path.write_text(dumps_pretty(config), encoding="utf-8")
    return path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_kind(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in SPREADSHEET_SUFFIXES:
        return "spreadsheet_protocol"
    if suffix in VISUAL_SUFFIXES:
        return "visual_doc"
    if suffix in TEXT_SUFFIXES:
        return "text"
    return "binary"


def extract_text_excerpt(path: Path, limit: int) -> str:
    suffix = path.suffix.lower()
    if suffix in TEXT_SUFFIXES:
        return path.read_text(encoding="utf-8", errors="ignore")[:limit]
    return ""


def _safe_filename(value: str) -> str:
    name = Path(value).name
    name = re.sub(r"[^A-Za-z0-9_.() -]+", "_", name).strip()
    if not name:
        return f"upload_{int(time.time())}"
    return name[:160]


def _matching_records(records: list[dict[str, Any]], keywords: tuple[str, ...]) -> list[dict[str, Any]]:
    return [_compact_record(record) for record in records if _record_contains(record, keywords)]


def _compact_records(records: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    return [_compact_record(record) for record in records[:limit]]


def _record_contains(record: dict[str, Any], keywords: tuple[str, ...]) -> bool:
    text = json.dumps(record, ensure_ascii=False).lower()
    return any(keyword.lower() in text for keyword in keywords)


def _compact_record(record: dict[str, Any]) -> dict[str, Any]:
    keep = (
        "name",
        "refdes",
        "interface",
        "type",
        "pins",
        "pin",
        "gpio_pin",
        "signal",
        "net",
        "gpio_net",
        "anode_net",
        "cathode_net",
        "series_resistor",
        "resistor_value",
        "drive_polarity",
        "on_level",
        "active_level",
        "connection",
        "evidence",
    )
    return {key: record[key] for key in keep if key in record}


def _pin_roles(records: list[dict[str, Any]]) -> dict[str, list[dict[str, str]]]:
    roles: dict[str, list[dict[str, str]]] = {}
    for record in records:
        pin = _gpio_name(record)
        if not pin:
            continue
        roles.setdefault(pin, []).append(
            {
                "signal": str(record.get("signal", "")),
                "net": str(record.get("net", "")),
                "evidence": str(record.get("evidence", ""))[:240],
            }
        )
    return roles


def _gpio_name(record: dict[str, Any]) -> str:
    for key in ("pin", "gpio_pin", "signal", "net", "gpio_net", "evidence"):
        value = str(record.get(key, "")).upper()
        match = re.search(r"\bP[A-K][0-9]{1,2}\b", value)
        if match:
            return match.group(0)
    return ""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
