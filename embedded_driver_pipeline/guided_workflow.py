from __future__ import annotations

import json
import hashlib
import shutil
import time
from pathlib import Path
from typing import Any

from .json_tools import dumps_pretty
from .project_workspace import (
    LEGACY_PARSED_ARTIFACTS,
    PARSED_ARTIFACTS,
    ProjectWorkspace,
    hardware_verification_artifacts,
    mark_code_agent_session_cleared,
    read_metadata,
    refresh_project_context,
    rollback_generated_stm32_project,
    sha256_file,
)


GUIDED_WORKFLOW_DIR = "workflow"
GUIDED_STATE_FILE = "state.json"
GUIDED_EVENTS_FILE = "events.jsonl"

GUIDED_STEPS = [
    {"id": "NO_PROJECT", "label": "新建/打开项目", "title": "先创建一个项目"},
    {"id": "BASE_REQUIRED", "label": "工程基座", "title": "准备 CubeMX 工程基座"},
    {"id": "MATERIALS_REQUIRED", "label": "上传资料", "title": "上传项目资料"},
    {"id": "PARSE_REQUIRED", "label": "解析资料", "title": "解析硬件与协议资料"},
    {"id": "HARDWARE_REVIEW_REQUIRED", "label": "人工核查", "title": "人工核查解析结果"},
    {"id": "REQUIREMENTS_REQUIRED", "label": "需求对话", "title": "整理可执行开发计划"},
    {"id": "CODE_AGENT_READY", "label": "代码智能体", "title": "打开代码智能体"},
    {"id": "VALIDATION_REQUIRED", "label": "编译/烧录/调试", "title": "验证真实工程"},
    {"id": "DONE", "label": "完成", "title": "项目流程已完成"},
]

GUIDED_STEP_INDEX = {step["id"]: index for index, step in enumerate(GUIDED_STEPS)}


def guided_workflow_state(workspace: ProjectWorkspace, project_state: dict[str, Any]) -> dict[str, Any]:
    frontier = _derive_frontier(workspace, project_state)
    persisted = _read_state(workspace)
    previous_frontier = str(persisted.get("state") or "")
    view_state = str(persisted.get("view_state") or frontier)
    if previous_frontier and previous_frontier != frontier and view_state == previous_frontier:
        view_state = frontier
    if view_state not in GUIDED_STEP_INDEX or GUIDED_STEP_INDEX[view_state] > GUIDED_STEP_INDEX[frontier]:
        view_state = frontier
    _write_state(workspace, {"state": frontier, "view_state": view_state})
    _ensure_completed_snapshots(workspace, project_state, frontier)
    return _frontend_state(workspace, project_state, frontier, view_state)


def set_guided_view_state(workspace: ProjectWorkspace, project_state: dict[str, Any], view_state: str) -> dict[str, Any]:
    frontier = _derive_frontier(workspace, project_state)
    if view_state not in GUIDED_STEP_INDEX:
        raise ValueError(f"unknown guided step: {view_state}")
    if GUIDED_STEP_INDEX[view_state] > GUIDED_STEP_INDEX[frontier]:
        raise ValueError("不能查看尚未生成的步骤")
    _write_state(workspace, {"state": frontier, "view_state": view_state})
    return _frontend_state(workspace, project_state, frontier, view_state)


def record_guided_stage(
    workspace: ProjectWorkspace,
    step_id: str,
    project_state: dict[str, Any],
    *,
    event: str,
    detail: str = "",
    outputs: list[str] | None = None,
) -> dict[str, Any]:
    if step_id not in GUIDED_STEP_INDEX:
        raise ValueError(f"unknown guided step: {step_id}")
    stage = _stage_dir(workspace, step_id)
    stage.mkdir(parents=True, exist_ok=True)
    now = _now()
    manifest = {
        "step_id": step_id,
        "step_index": GUIDED_STEP_INDEX[step_id],
        "event": event,
        "detail": detail,
        "created_at": now,
        "updated_at": now,
        "outputs": sorted(set(outputs or _default_outputs_for_step(project_state, step_id))),
    }
    snapshot = _compact_snapshot(project_state)
    (stage / "manifest.json").write_text(dumps_pretty(manifest), encoding="utf-8")
    (stage / "snapshot.json").write_text(dumps_pretty(snapshot), encoding="utf-8")
    _append_event(workspace, event, detail or GUIDED_STEPS[GUIDED_STEP_INDEX[step_id]]["label"])
    frontier = _derive_frontier(workspace, project_state)
    _write_state(workspace, {"state": frontier, "view_state": frontier})
    return {"manifest": manifest, "snapshot_path": str((stage / "snapshot.json").relative_to(workspace.root))}


def confirm_guided_upload_step(
    workspace: ProjectWorkspace,
    project_state: dict[str, Any],
    step_id: str,
    *,
    confirm: str,
) -> dict[str, Any]:
    if confirm.strip().lower() != "yes":
        raise ValueError("confirm must be yes")
    if step_id not in {"BASE_REQUIRED", "MATERIALS_REQUIRED"}:
        raise ValueError("只能确认带上传文件的步骤")
    payload = _upload_confirmation_payload(workspace, project_state, step_id)
    if not payload["required"]:
        raise ValueError("当前步骤没有需要确认的上传文件")
    if not payload["items"]:
        raise ValueError("当前步骤没有可确认的上传文件")

    key = "base" if step_id == "BASE_REQUIRED" else "materials"
    metadata = read_metadata(workspace)
    confirmations = metadata.get("guided_upload_confirmations")
    if not isinstance(confirmations, dict):
        confirmations = {}
    confirmations[key] = {
        "digest": payload["digest"],
        "confirmed_at": _now(),
        "items": payload["items"],
        "manuals": payload.get("manuals") or [],
    }
    metadata["guided_upload_confirmations"] = confirmations
    metadata["updated_at"] = _now()
    workspace.metadata_path.write_text(dumps_pretty(metadata), encoding="utf-8")
    project_state["metadata"] = metadata
    return record_guided_stage(
        workspace,
        step_id,
        project_state,
        event=f"{key}_upload_confirmed",
        detail=f"用户确认 {len(payload['items'])} 个上传文件已齐全",
        outputs=[str(item.get("path")) for item in payload["items"] if item.get("path")],
    )


def confirm_guided_requirements(
    workspace: ProjectWorkspace,
    project_state: dict[str, Any],
    *,
    confirm: str,
) -> dict[str, Any]:
    if confirm.strip().lower() != "yes":
        raise ValueError("confirm must be yes")
    requirements = project_state.get("requirements") or {}
    if not requirements.get("ready"):
        missing = requirements.get("missing") or ["需求摘要尚未完整"]
        raise ValueError("需求尚未满足确认条件：" + "；".join(str(item) for item in missing))
    requirements_path = workspace.root / "requirements.md"
    if not requirements_path.is_file():
        raise ValueError("requirements.md 尚未生成，不能确认需求")

    metadata = read_metadata(workspace)
    metadata["guided_requirements_confirmation"] = {
        "digest": _requirements_digest(workspace, project_state),
        "confirmed_at": _now(),
        "path": "requirements.md",
    }
    metadata["updated_at"] = _now()
    workspace.metadata_path.write_text(dumps_pretty(metadata), encoding="utf-8")
    project_state["metadata"] = metadata
    return record_guided_stage(
        workspace,
        "REQUIREMENTS_REQUIRED",
        project_state,
        event="requirements_confirmed",
        detail="用户确认需求文档可用于代码智能体",
        outputs=["chat_history.jsonl", "requirements.md"],
    )


def record_guided_event(workspace: ProjectWorkspace, event: str, detail: str = "") -> None:
    _append_event(workspace, event, detail)


def rollback_guided_to_step(
    workspace: ProjectWorkspace,
    project_state: dict[str, Any],
    step_id: str,
    *,
    confirm: str,
) -> dict[str, Any]:
    if confirm.strip().lower() != "yes":
        raise ValueError("confirm must be yes")
    if step_id not in GUIDED_STEP_INDEX:
        raise ValueError(f"unknown guided step: {step_id}")

    removed: list[str] = []
    target_index = GUIDED_STEP_INDEX[step_id]

    if step_id == "NO_PROJECT":
        raise ValueError("不能通过项目内回退删除整个项目；请使用删除项目功能")
    if target_index <= GUIDED_STEP_INDEX["BASE_REQUIRED"]:
        _clear_base(workspace, removed)
    if target_index <= GUIDED_STEP_INDEX["MATERIALS_REQUIRED"]:
        _clear_materials(workspace, removed)
    if target_index <= GUIDED_STEP_INDEX["PARSE_REQUIRED"]:
        _clear_parse_outputs(workspace, removed)
    if target_index <= GUIDED_STEP_INDEX["HARDWARE_REVIEW_REQUIRED"]:
        _clear_hardware_review(workspace)
    if target_index <= GUIDED_STEP_INDEX["REQUIREMENTS_REQUIRED"]:
        _clear_requirements(workspace, removed)
    if target_index <= GUIDED_STEP_INDEX["CODE_AGENT_READY"]:
        _clear_code_agent(workspace, removed)
    if target_index <= GUIDED_STEP_INDEX["VALIDATION_REQUIRED"] or step_id == "DONE":
        _clear_validation(workspace, removed)

    _remove_stage_dirs_from(workspace, target_index, removed)
    refresh_project_context(workspace)
    _write_state(workspace, {"state": step_id if step_id != "DONE" else "VALIDATION_REQUIRED", "view_state": step_id if step_id != "DONE" else "VALIDATION_REQUIRED"})
    _append_event(workspace, "rollback", f"回退到 {step_id}，移除 {len(removed)} 项")
    return {"step_id": step_id, "removed": removed}


def archive_guided_iteration(
    workspace: ProjectWorkspace,
    project_state: dict[str, Any],
    *,
    confirm: str,
) -> dict[str, Any]:
    if confirm.strip().lower() != "yes":
        raise ValueError("confirm must be yes")
    archive_root = _workflow_dir(workspace) / "iterations"
    archive_root.mkdir(parents=True, exist_ok=True)
    archive_dir = archive_root / time.strftime("%Y%m%d_%H%M%S")
    archive_dir.mkdir()
    (archive_dir / "snapshot.json").write_text(dumps_pretty(_compact_snapshot(project_state)), encoding="utf-8")
    _clear_requirements(workspace, [])
    _clear_code_agent(workspace, [])
    _clear_validation(workspace, [])
    _remove_stage_dirs_from(workspace, GUIDED_STEP_INDEX["REQUIREMENTS_REQUIRED"], [])
    refresh_project_context(workspace)
    _write_state(workspace, {"state": "REQUIREMENTS_REQUIRED", "view_state": "REQUIREMENTS_REQUIRED"})
    _append_event(workspace, "iteration_archived", f"旧版本已归档：{archive_dir.relative_to(workspace.root).as_posix()}")
    return {"archive": archive_dir.relative_to(workspace.root).as_posix()}


def _frontend_state(
    workspace: ProjectWorkspace,
    project_state: dict[str, Any],
    frontier: str,
    view_state: str,
) -> dict[str, Any]:
    metadata = project_state.get("metadata") or {}
    context = project_state.get("context") or {}
    project_base = project_state.get("project_base") or {}
    requirements = project_state.get("requirements") or {}
    reports = project_state.get("reports") or {}
    material_files = _material_file_items(project_state)
    files = [str(item.get("path")) for item in material_files if item.get("path")]
    artifacts = _frontend_artifact_paths(workspace, context)
    metadata_manual_ids = metadata.get("manual_ids") or []
    selected_manual_ids = [str(item) for item in metadata_manual_ids if str(item).strip()]
    code_agent_started = _code_agent_has_user_action(workspace)
    session_path = workspace.root / ".embedded_agent" / "code_agent_session.json"
    code_agent = None
    if code_agent_started:
        code_agent = {
            "session_state": session_path.relative_to(workspace.root).as_posix(),
            "generated_project_dir": project_state.get("generated_project_dir") or "",
        }
    validation = _validation_summary(reports)
    return {
        "state": frontier,
        "viewState": view_state,
        "project": {
            "name": workspace.name,
            "chip": metadata.get("target_chip") or "未设置芯片",
            "package": metadata.get("target_package") or "未设置封装",
        },
        "base": project_base if project_base else None,
        "files": files,
        "artifacts": artifacts,
        "selectedManualIds": selected_manual_ids,
        "selectedManuals": project_state.get("selected_manuals") or [],
        "chat": _compact_chat(project_state.get("chat") or []),
        "uploadConfirmations": {
            "base": _upload_confirmation_payload(workspace, project_state, "BASE_REQUIRED"),
            "materials": _upload_confirmation_payload(workspace, project_state, "MATERIALS_REQUIRED"),
        },
        "hardwareVerified": bool((project_state.get("hardware_verification") or {}).get("verified")),
        "requirements": (
            {**requirements, "confirmed": _requirements_confirmed(workspace, project_state)}
            if requirements.get("ready")
            else None
        ),
        "codeAgent": code_agent,
        "validation": validation,
        "events": _read_events(workspace),
        "stageSnapshots": _stage_snapshot_index(workspace),
        "backend": True,
    }


def _frontend_artifact_paths(workspace: ProjectWorkspace, context: dict[str, Any]) -> list[str]:
    if not _parsed_context_complete(context):
        return []
    paths: list[str] = []
    seen: set[str] = set()
    for item in context.get("parsed_artifacts") or []:
        path = str(item.get("path") or "")
        if path and path not in seen:
            paths.append(path)
            seen.add(path)
    if not paths:
        return paths
    for item in hardware_verification_artifacts(workspace):
        path = str(item.get("path") or "")
        if path and path not in seen:
            paths.append(path)
            seen.add(path)
    return paths


def _derive_frontier(workspace: ProjectWorkspace, project_state: dict[str, Any]) -> str:
    metadata = project_state.get("metadata") or {}
    project_base = project_state.get("project_base") or {}
    template_status = str(metadata.get("template_status") or "")
    base_ready = (
        project_base.get("type") == "cubemx_project"
        and project_base.get("usable_as_base") is not False
    ) or template_status == "ready" or bool(project_state.get("generated_project_dir"))
    if not base_ready:
        return "BASE_REQUIRED"
    base_confirmation = _upload_confirmation_payload(workspace, project_state, "BASE_REQUIRED")
    if base_confirmation["required"] and not base_confirmation["confirmed"]:
        return "BASE_REQUIRED"
    files = _material_file_items(project_state)
    if not files:
        return "MATERIALS_REQUIRED"
    materials_confirmation = _upload_confirmation_payload(workspace, project_state, "MATERIALS_REQUIRED")
    if materials_confirmation["required"] and not materials_confirmation["confirmed"]:
        return "MATERIALS_REQUIRED"
    if not _parsed_context_complete(project_state.get("context") or {}):
        return "PARSE_REQUIRED"
    hardware = project_state.get("hardware_verification") or {}
    if not hardware.get("verified"):
        return "HARDWARE_REVIEW_REQUIRED"
    requirements = project_state.get("requirements") or {}
    if not requirements.get("ready"):
        return "REQUIREMENTS_REQUIRED"
    if not _requirements_confirmed(workspace, project_state):
        return "REQUIREMENTS_REQUIRED"
    if not _code_agent_has_user_action(workspace):
        return "CODE_AGENT_READY"
    validation = _validation_summary(project_state.get("reports") or {})
    if not validation or not validation.get("_complete"):
        return "VALIDATION_REQUIRED"
    return "DONE"


def _code_agent_has_user_action(workspace: ProjectWorkspace) -> bool:
    manifest = _read_stage_manifest(workspace, "CODE_AGENT_READY")
    event = str(manifest.get("event") or "")
    if event in {"code_agent_opened", "code_generated"}:
        return True

    session_path = workspace.root / ".embedded_agent" / "code_agent_session.json"
    try:
        session = json.loads(session_path.read_text(encoding="utf-8")) if session_path.exists() else {}
    except json.JSONDecodeError:
        session = {}
    return bool(session.get("session_id")) and session.get("cleared") is not True


def _read_stage_manifest(workspace: ProjectWorkspace, step_id: str) -> dict[str, Any]:
    path = _stage_dir(workspace, step_id) / "manifest.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _validation_summary(reports: dict[str, Any]) -> dict[str, Any] | None:
    passed = {}
    for key in ("build", "static_quality", "flash", "serial_debug", "runtime_log_gate", "verify"):
        report = reports.get(key)
        if not isinstance(report, dict):
            continue
        status = str(report.get("status") or report.get("result") or "").lower()
        returncode = report.get("returncode")
        passed[key] = status in {"passed", "ok", "success", "captured"} or returncode == 0
    if not passed:
        return None
    passed["_complete"] = all(
        passed.get(key)
        for key in ("build", "static_quality", "flash", "serial_debug", "runtime_log_gate")
    )
    return passed


def _compact_chat(history: Any) -> list[dict[str, Any]]:
    if not isinstance(history, list):
        return []
    output: list[dict[str, Any]] = []
    for item in history[-30:]:
        if not isinstance(item, dict):
            continue
        output.append(
            {
                "role": str(item.get("role") or ""),
                "content": str(item.get("content") or ""),
                "reasoning_content": str(item.get("reasoning_content") or ""),
                "time": str(item.get("time") or ""),
            }
        )
    return output


def _parsed_context_complete(context: dict[str, Any]) -> bool:
    parsed = context.get("parsed_artifacts") or []
    paths = {str(item.get("path") or "") for item in parsed if isinstance(item, dict)}
    if not paths:
        return False
    for preferred, legacy in zip(PARSED_ARTIFACTS, LEGACY_PARSED_ARTIFACTS, strict=True):
        if preferred not in paths and legacy not in paths:
            return False
    return True


def _requirements_confirmed(workspace: ProjectWorkspace, project_state: dict[str, Any]) -> bool:
    requirements = project_state.get("requirements") or {}
    if not requirements.get("ready"):
        return False
    stored = (project_state.get("metadata") or {}).get("guided_requirements_confirmation")
    if not isinstance(stored, dict):
        return False
    return bool(stored.get("digest") == _requirements_digest(workspace, project_state))


def _requirements_digest(workspace: ProjectWorkspace, project_state: dict[str, Any]) -> str:
    requirements_path = workspace.root / "requirements.md"
    digest_source = {
        "requirements": project_state.get("requirements") or {},
        "requirements_md": sha256_file(requirements_path) if requirements_path.is_file() else "",
    }
    return hashlib.sha256(json.dumps(digest_source, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _ensure_completed_snapshots(workspace: ProjectWorkspace, project_state: dict[str, Any], frontier: str) -> None:
    frontier_index = GUIDED_STEP_INDEX[frontier]
    for step in GUIDED_STEPS[1:frontier_index]:
        manifest = _stage_dir(workspace, step["id"]) / "manifest.json"
        if not manifest.exists():
            record_guided_stage(
                workspace,
                step["id"],
                project_state,
                event="snapshot_imported",
                detail="从现有项目状态补建步骤快照",
            )


def _default_outputs_for_step(project_state: dict[str, Any], step_id: str) -> list[str]:
    if step_id == "BASE_REQUIRED":
        base = project_state.get("project_base") or {}
        return [str(value) for value in (base.get("path"), base.get("project_root"), base.get("ioc_summary_path")) if value]
    if step_id == "MATERIALS_REQUIRED":
        return [str(item.get("path")) for item in _material_file_items(project_state) if item.get("path")]
    if step_id == "PARSE_REQUIRED":
        return [str(item.get("path")) for item in ((project_state.get("context") or {}).get("parsed_artifacts") or []) if item.get("path")]
    if step_id == "HARDWARE_REVIEW_REQUIRED":
        return ["project.json:hardware_verified"]
    if step_id == "REQUIREMENTS_REQUIRED":
        return ["chat_history.jsonl", "requirements.md"]
    if step_id == "CODE_AGENT_READY":
        return [".embedded_agent/code_agent_session.json", "open_code_agent.sh"]
    if step_id == "VALIDATION_REQUIRED":
        return ["output/reports/"]
    return []


def _upload_confirmation_payload(workspace: ProjectWorkspace, project_state: dict[str, Any], step_id: str) -> dict[str, Any]:
    if step_id == "BASE_REQUIRED":
        items = _base_confirmation_items(workspace, project_state)
        project_base = project_state.get("project_base") or {}
        required = bool(items) and project_base.get("type") == "cubemx_project"
        key = "base"
        title = "确认 CubeMX 工程基座"
        message = "请确认这些工程基座文件就是本项目要使用的 CubeMX Makefile/CMake 工程，且内容齐全。"
        manuals: list[dict[str, Any]] = []
    elif step_id == "MATERIALS_REQUIRED":
        items = _materials_confirmation_items(project_state)
        required = bool(items)
        key = "materials"
        title = "确认项目资料齐全"
        message = "请确认原理图、通信协议、模块资料、项目说明等当前阶段需要的资料已上传齐全。"
        manuals = _manual_confirmation_items(project_state)
    else:
        return {"required": False, "confirmed": True, "items": [], "manuals": [], "digest": ""}

    digest_source = {
        "step_id": step_id,
        "items": items,
        "manuals": manuals,
    }
    digest = hashlib.sha256(json.dumps(digest_source, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    confirmations = (project_state.get("metadata") or {}).get("guided_upload_confirmations") or {}
    stored = confirmations.get(key) if isinstance(confirmations, dict) else {}
    confirmed = bool(required and stored and stored.get("digest") == digest)
    return {
        "required": required,
        "confirmed": confirmed,
        "digest": digest if required else "",
        "items": items,
        "manuals": manuals,
        "title": title,
        "message": message,
        "confirmed_at": stored.get("confirmed_at", "") if isinstance(stored, dict) and confirmed else "",
    }


def _base_confirmation_items(workspace: ProjectWorkspace, project_state: dict[str, Any]) -> list[dict[str, Any]]:
    raw_dir = workspace.root / "uploads" / "cubemx_project"
    items = _file_items_under(workspace, raw_dir, "CubeMX 工程包")
    if items:
        return items
    project_base = project_state.get("project_base") or {}
    fallback: list[dict[str, Any]] = []
    for key, label in (
        ("project_root", "CubeMX 工程目录"),
        ("manifest_path", "CubeMX 文件清单"),
        ("ioc_summary_path", "CubeMX IOC 摘要"),
    ):
        value = str(project_base.get(key) or "").strip()
        if not value:
            continue
        path = _path_from_project_value(workspace, value)
        fallback.append(_path_item(workspace, path, label, value))
    return fallback


def _materials_confirmation_items(project_state: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for item in _material_file_items(project_state):
        path = str(item.get("path") or "").strip()
        if not path:
            continue
        items.append(
            {
                "path": path,
                "kind": str(item.get("kind") or "项目资料"),
                "bytes": item.get("bytes", 0),
                "sha256": str(item.get("sha256") or ""),
                "updated_at": item.get("updated_at", 0),
            }
        )
    return sorted(items, key=lambda value: str(value.get("path") or ""))


def _material_file_items(project_state: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for item in project_state.get("files") or []:
        path = str(item.get("path") or "").strip()
        if not path.startswith("uploads/"):
            continue
        if path.startswith("uploads/cubemx_project/"):
            continue
        items.append(item)
    return items


def _manual_confirmation_items(project_state: dict[str, Any]) -> list[dict[str, Any]]:
    manuals: list[dict[str, Any]] = []
    for manual in project_state.get("selected_manuals") or []:
        manual_id = str(manual.get("manual_id") or "").strip()
        if not manual_id:
            continue
        manuals.append(
            {
                "manual_id": manual_id,
                "filename": str(manual.get("filename") or manual_id),
                "status": str(manual.get("status") or ""),
                "chunk_count": manual.get("chunk_count", 0),
            }
        )
    return sorted(manuals, key=lambda value: str(value.get("manual_id") or ""))


def _file_items_under(workspace: ProjectWorkspace, root: Path, kind: str) -> list[dict[str, Any]]:
    if not root.exists():
        return []
    items: list[dict[str, Any]] = []
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        items.append(_path_item(workspace, path, kind, ""))
    return items


def _path_item(workspace: ProjectWorkspace, path: Path, kind: str, fallback: str) -> dict[str, Any]:
    display = _display_path(workspace, path, fallback)
    if not path.exists() or not path.is_file():
        return {"path": display, "kind": kind, "bytes": 0, "sha256": "", "updated_at": 0}
    stat = path.stat()
    return {
        "path": display,
        "kind": kind,
        "bytes": stat.st_size,
        "sha256": _sha256_file(path),
        "updated_at": int(stat.st_mtime),
    }


def _path_from_project_value(workspace: ProjectWorkspace, value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return workspace.root / path


def _display_path(workspace: ProjectWorkspace, path: Path, fallback: str) -> str:
    try:
        return path.relative_to(workspace.root).as_posix()
    except ValueError:
        return fallback or path.as_posix()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _compact_snapshot(project_state: dict[str, Any]) -> dict[str, Any]:
    return {
        "metadata": project_state.get("metadata"),
        "files": project_state.get("files"),
        "context": project_state.get("context"),
        "hardware_verification": project_state.get("hardware_verification"),
        "requirements": project_state.get("requirements"),
        "project_base": project_state.get("project_base"),
        "generated_project_dir": project_state.get("generated_project_dir"),
        "reports": project_state.get("reports"),
        "captured_at": _now(),
    }


def _workflow_dir(workspace: ProjectWorkspace) -> Path:
    return workspace.root / GUIDED_WORKFLOW_DIR


def _stage_dir(workspace: ProjectWorkspace, step_id: str) -> Path:
    index = GUIDED_STEP_INDEX[step_id]
    return _workflow_dir(workspace) / "stages" / f"{index:02d}_{step_id.lower()}"


def _read_state(workspace: ProjectWorkspace) -> dict[str, Any]:
    path = _workflow_dir(workspace) / GUIDED_STATE_FILE
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _write_state(workspace: ProjectWorkspace, updates: dict[str, Any]) -> None:
    root = _workflow_dir(workspace)
    root.mkdir(parents=True, exist_ok=True)
    state = _read_state(workspace)
    state.update(updates)
    state["updated_at"] = _now()
    (root / GUIDED_STATE_FILE).write_text(dumps_pretty(state), encoding="utf-8")


def _append_event(workspace: ProjectWorkspace, event: str, detail: str) -> None:
    root = _workflow_dir(workspace)
    root.mkdir(parents=True, exist_ok=True)
    record = {"time": _now(), "title": event, "detail": detail}
    with (root / GUIDED_EVENTS_FILE).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def _read_events(workspace: ProjectWorkspace, limit: int = 80) -> list[dict[str, Any]]:
    path = _workflow_dir(workspace) / GUIDED_EVENTS_FILE
    if not path.exists():
        return []
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return records[-limit:]


def _stage_snapshot_index(workspace: ProjectWorkspace) -> dict[str, Any]:
    root = _workflow_dir(workspace) / "stages"
    if not root.exists():
        return {}
    result: dict[str, Any] = {}
    for stage in sorted(root.iterdir()):
        manifest = stage / "manifest.json"
        snapshot = stage / "snapshot.json"
        if not manifest.exists():
            continue
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["manifest_path"] = manifest.relative_to(workspace.root).as_posix()
        if snapshot.exists():
            data["snapshot_path"] = snapshot.relative_to(workspace.root).as_posix()
        result[str(data.get("step_id"))] = data
    return result


def _clear_base(workspace: ProjectWorkspace, removed: list[str]) -> None:
    _remove(workspace, workspace.root / "uploads" / "cubemx_project", removed)
    for rel in ("output/base_project", "output/agent_overlay", "output/stm32_project"):
        _remove(workspace, workspace.root / rel, removed)
    metadata = read_metadata(workspace)
    for key in ("project_base", "template_status", "template_name", "template_error", "generated_project_dir"):
        metadata.pop(key, None)
    _remove_upload_confirmation(metadata, "base")
    _remove_upload_confirmation(metadata, "materials")
    metadata["status"] = "base_cleared"
    metadata["updated_at"] = _now()
    workspace.metadata_path.write_text(dumps_pretty(metadata), encoding="utf-8")


def _clear_materials(workspace: ProjectWorkspace, removed: list[str]) -> None:
    uploads = workspace.root / "uploads"
    if uploads.exists():
        for child in sorted(uploads.iterdir()):
            if child.name == "cubemx_project":
                continue
            _remove(workspace, child, removed)
    metadata = read_metadata(workspace)
    metadata["manual_ids"] = []
    metadata["status"] = "materials_cleared"
    _remove_upload_confirmation(metadata, "materials")
    metadata["updated_at"] = _now()
    workspace.metadata_path.write_text(dumps_pretty(metadata), encoding="utf-8")


def _clear_parse_outputs(workspace: ProjectWorkspace, removed: list[str]) -> None:
    for rel in (
        "output/analysis",
        "output/hardware_knowledge.md",
        "output/pin_map.json",
        "output/board_profile.json",
        "output/raw_schematic_pages.json",
        "derived/document_index.json",
        "derived/module_knowledge.md",
        "derived/protocol_spreadsheets",
        "derived/protocol_tables",
        "derived/vision_pages",
        "project_context.json",
    ):
        _remove(workspace, workspace.root / rel, removed)
    _clear_hardware_review(workspace)


def _clear_hardware_review(workspace: ProjectWorkspace) -> None:
    metadata = read_metadata(workspace)
    for key in ("hardware_verified", "hardware_verified_at", "hardware_verified_by", "hardware_verified_digest"):
        metadata.pop(key, None)
    metadata["updated_at"] = _now()
    workspace.metadata_path.write_text(dumps_pretty(metadata), encoding="utf-8")


def _clear_requirements(workspace: ProjectWorkspace, removed: list[str]) -> None:
    for rel in ("chat_history.jsonl", "requirements.md"):
        _remove(workspace, workspace.root / rel, removed)
    metadata = read_metadata(workspace)
    metadata.pop("guided_requirements_confirmation", None)
    metadata["updated_at"] = _now()
    workspace.metadata_path.write_text(dumps_pretty(metadata), encoding="utf-8")


def _clear_code_agent(workspace: ProjectWorkspace, removed: list[str]) -> None:
    before = read_metadata(workspace)
    preserved_base = {
        key: before[key]
        for key in ("project_base", "template_name", "template_status", "template_error")
        if key in before
    }
    try:
        result = rollback_generated_stm32_project(workspace)
        removed.extend(str(item) for item in result.get("removed", []))
    except FileNotFoundError:
        pass
    if preserved_base:
        metadata = read_metadata(workspace)
        metadata.update(preserved_base)
        metadata["updated_at"] = _now()
        workspace.metadata_path.write_text(dumps_pretty(metadata), encoding="utf-8")
    mark_code_agent_session_cleared(workspace, "guided_workflow_rollback")
    _remove(workspace, workspace.root / "open_code_agent.sh", removed)


def _clear_validation(workspace: ProjectWorkspace, removed: list[str]) -> None:
    for rel in (
        "output/reports/build_report.json",
        "output/reports/static_quality_report.json",
        "output/reports/flash_report.json",
        "output/reports/serial_debug_report.json",
        "output/reports/runtime_log_gate_report.json",
        "output/reports/verify_report.json",
        "output/build_report.json",
        "output/flash_report.json",
        "output/verify_report.json",
    ):
        _remove(workspace, workspace.root / rel, removed)


def _remove_stage_dirs_from(workspace: ProjectWorkspace, start_index: int, removed: list[str]) -> None:
    stages = _workflow_dir(workspace) / "stages"
    if not stages.exists():
        return
    for stage in sorted(stages.iterdir()):
        try:
            index = int(stage.name.split("_", 1)[0])
        except (ValueError, IndexError):
            continue
        if index >= start_index:
            _remove(workspace, stage, removed)


def _remove(workspace: ProjectWorkspace, path: Path, removed: list[str]) -> None:
    if not path.exists():
        return
    rel = path.relative_to(workspace.root).as_posix()
    if path.is_dir():
        shutil.rmtree(path)
        removed.append(rel + "/")
    else:
        path.unlink()
        removed.append(rel)


def _remove_upload_confirmation(metadata: dict[str, Any], key: str) -> None:
    confirmations = metadata.get("guided_upload_confirmations")
    if not isinstance(confirmations, dict):
        return
    confirmations.pop(key, None)
    if confirmations:
        metadata["guided_upload_confirmations"] = confirmations
    else:
        metadata.pop("guided_upload_confirmations", None)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")
