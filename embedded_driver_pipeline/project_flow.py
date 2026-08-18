from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .agent_overlay import snapshot_agent_overlay
from .config import ModelConfig, ProjectConfig
from .board_preflight import board_preflight_blocks_generation, run_board_preflight
from .document_router import build_document_index, summarize_document_index
from .generator import (
    apply_project_base,
    apply_project_template,
    generated_project_dir,
    materialize_stm32_sdk,
    postprocess_generated_project,
    project_template_name,
)
from .json_tools import dumps_pretty
from .output_layout import (
    board_profile_path,
    existing_schematic_artifact_paths,
    hardware_knowledge_path,
    pin_map_path,
    raw_schematic_pages_path,
)
from .pipeline import run_pipeline
from .project_chat import requirements_summary_status, write_requirements_log
from .project_workspace import (
    ProjectWorkspace,
    delete_generated_project_outputs,
    hardware_verification_status,
    list_project_files,
    read_metadata,
    refresh_project_context,
    rollback_generated_stm32_project,
    update_metadata,
    vision_documents,
    write_project_config,
)
from .schematic import SchematicArtifacts, analyze_schematics
from .st_catalog import build_st_catalog, load_st_catalog, resolve_st_chip


def parse_project_documents(workspace: ProjectWorkspace, catalog_path: Path) -> dict[str, Any]:
    refresh_project_context(workspace)
    docs = vision_documents(workspace)
    if not docs:
        artifacts = _write_text_only_artifacts(workspace)
        update_metadata(workspace, {"status": "text_documents_parsed"})
        refreshed_context = refresh_project_context(workspace)
        return {
            "hardware_knowledge_path": str(artifacts["hardware_knowledge_path"]),
            "pin_map_path": str(artifacts["pin_map_path"]),
            "board_profile_path": str(board_profile_path(workspace.output_dir)),
            "raw_pages_path": str(artifacts["raw_pages_path"]),
            "inferred": {},
            "routing": refreshed_context.get("document_index", {}),
            "kimi_visual_pages": 0,
        }

    metadata = read_metadata(workspace)
    target_chip = metadata.get("target_chip") or "UNKNOWN"
    target_package = metadata.get("target_package") or "UNKNOWN"
    config = ProjectConfig(
        project_name=workspace.name,
        schematic_files=tuple(docs),
        target_vendor=metadata.get("target_vendor") or "STMicroelectronics",
        target_chip=target_chip,
        target_package=target_package,
        sdk_path=Path("."),
        output_dir=workspace.output_dir,
        models=ModelConfig(kimi_thinking_enabled=False, kimi_max_completion_tokens=4096),
        st_catalog_path=catalog_path,
        auto_resolve_st_sdk=False,
        reuse_schematic_artifacts=True,
        reuse_sdk_index=True,
        reuse_generated_project=False,
    )
    artifacts = _parse_schematic_artifacts(config, workspace.output_dir)
    raw_pages = json.loads(artifacts.raw_pages_path.read_text(encoding="utf-8"))
    inferred = _infer_target(raw_pages)
    if inferred:
        update_metadata(workspace, {**inferred, "status": "documents_parsed"})
    else:
        update_metadata(workspace, {"status": "documents_parsed"})
    refreshed_context = refresh_project_context(workspace)
    return {
        "hardware_knowledge_path": str(artifacts.hardware_knowledge_path),
        "pin_map_path": str(artifacts.pin_map_path),
        "board_profile_path": str(board_profile_path(workspace.output_dir)),
        "raw_pages_path": str(artifacts.raw_pages_path),
        "inferred": inferred,
        "routing": refreshed_context.get("document_index", {}),
        "kimi_visual_pages": len(docs),
    }


def generate_project(workspace: ProjectWorkspace, catalog_path: Path) -> dict[str, Any]:
    refresh_project_context(workspace)
    _ensure_hardware_verified(workspace)
    preflight = run_board_preflight(workspace, catalog_path)
    if board_preflight_blocks_generation(preflight):
        raise ValueError(f"开发板预检失败，已停止生成工程：{preflight.get('summary')}")
    write_requirements_log(workspace)
    _ensure_requirements_ready(workspace)
    if not vision_documents(workspace) and not _schematic_artifacts_exist(workspace):
        _write_text_only_artifacts(workspace)
    config_path = write_project_config(workspace, catalog_path)
    config = ProjectConfig.from_json(config_path)
    result = run_pipeline(config)
    update_metadata(workspace, {"status": result.status, "generated_project_dir": str(result.generated_project_dir)})
    return {
        "status": result.status,
        "config_path": str(config_path),
        "work_dir": str(result.work_dir),
        "generated_project_dir": str(result.generated_project_dir) if result.generated_project_dir else None,
    }


def generate_project_stream(
    workspace: ProjectWorkspace,
    catalog_path: Path,
    on_event: Callable[[str, dict[str, Any]], None],
) -> dict[str, Any]:
    on_event("generate_prepare", {"project": workspace.name, "step": "refresh_project_context"})
    refresh_project_context(workspace)
    _ensure_hardware_verified(workspace)
    preflight = run_board_preflight(workspace, catalog_path, on_event=on_event)
    if board_preflight_blocks_generation(preflight):
        on_event("preflight_blocked", {"summary": preflight.get("summary"), "blockers": preflight.get("blockers", [])})
        raise ValueError(f"开发板预检失败，已停止生成工程：{preflight.get('summary')}")
    write_requirements_log(workspace)
    requirements_status = requirements_summary_status(workspace)
    if not requirements_status["ready"]:
        on_event("requirements_not_ready", requirements_status)
        raise ValueError("需求文档还不能驱动工程生成：" + "；".join(requirements_status["missing"]))
    if not vision_documents(workspace) and not _schematic_artifacts_exist(workspace):
        _write_text_only_artifacts(workspace)
    config_path = write_project_config(workspace, catalog_path)
    config = ProjectConfig.from_json(config_path)
    on_event("generate_config", {"config_path": str(config_path)})
    on_event(
        "generate_backend",
        {
            "backend": config.code_agent.backend,
            "command": config.code_agent.command,
            "model": config.code_agent.model,
            "agent": config.code_agent.agent,
            "timeout_seconds": config.code_agent.timeout_seconds,
            "idle_timeout_seconds": config.code_agent.idle_timeout_seconds,
        },
    )
    result = run_pipeline(config, on_event=on_event)
    update_metadata(workspace, {"status": result.status, "generated_project_dir": str(result.generated_project_dir)})
    payload = {
        "status": result.status,
        "config_path": str(config_path),
        "work_dir": str(result.work_dir),
        "generated_project_dir": str(result.generated_project_dir) if result.generated_project_dir else None,
    }
    on_event("generate_result", payload)
    return payload


def _ensure_requirements_ready(workspace: ProjectWorkspace) -> None:
    status = requirements_summary_status(workspace)
    if not status["ready"]:
        raise ValueError("需求文档还不能驱动工程生成：" + "；".join(status["missing"]))


def _ensure_hardware_verified(workspace: ProjectWorkspace) -> None:
    status = hardware_verification_status(workspace)
    if status["ready"] and not status["verified"]:
        raise ValueError("进入下一步前需要人工核查硬件解析结果")


def initialize_project_template(workspace: ProjectWorkspace, catalog_path: Path) -> dict[str, Any]:
    metadata = read_metadata(workspace)
    project_base = metadata.get("project_base") if isinstance(metadata.get("project_base"), dict) else {}
    if not project_base:
        from .cubemx_project import project_base_for_output

        project_base = project_base_for_output(workspace.output_dir)
    if project_base.get("type") == "cubemx_project":
        project_dir = generated_project_dir(workspace.output_dir)
        config = ProjectConfig(
            project_name=workspace.name,
            schematic_files=(),
            target_vendor=str(metadata.get("target_vendor") or "STMicroelectronics"),
            target_chip=str(metadata.get("target_chip") or "UNKNOWN"),
            target_package=str(metadata.get("target_package") or "UNKNOWN"),
            sdk_path=Path("."),
            output_dir=workspace.output_dir,
            st_catalog_path=catalog_path,
            auto_resolve_st_sdk=False,
            reuse_schematic_artifacts=True,
            reuse_sdk_index=True,
            reuse_generated_project=True,
            project_base=project_base,
        )
        written = apply_project_base(config, project_dir)
        metadata = update_metadata(
            workspace,
            {
                "generated_project_dir": str(project_dir),
                "template_name": "CubeMX 工程基座",
                "template_status": "ready",
                "template_error": "",
                "status": "cubemx_base_initialized",
                "project_base": project_base,
            },
        )
        return {
            "status": "ready",
            "template": "CubeMX 工程基座",
            "base_type": "cubemx_project",
            "toolchain": project_base.get("toolchain", "unknown"),
            "generated_project_dir": str(project_dir),
            "files_written": [
                str(path.relative_to(project_dir)) if path.is_relative_to(project_dir) else str(path)
                for path in written[:120]
            ],
            "file_count": len(written),
            "metadata": metadata,
        }

    target_chip = str(metadata.get("target_chip") or "").strip()
    if not target_chip or target_chip.upper() == "UNKNOWN":
        return {"status": "skipped", "reason": "未设置目标芯片"}
    target_vendor = str(metadata.get("target_vendor") or "STMicroelectronics")
    if "st" not in target_vendor.lower():
        return {"status": "skipped", "reason": f"当前厂商暂不支持模板：{target_vendor}"}

    catalog = load_st_catalog(catalog_path) if catalog_path.exists() else build_st_catalog()
    if not catalog_path.exists():
        catalog.write(catalog_path)
    try:
        resolved = resolve_st_chip(target_chip, catalog)
    except Exception as exc:
        update_metadata(workspace, {"template_status": "failed", "template_error": f"芯片目录无法解析 {target_chip}：{exc}"})
        return {
            "status": "failed",
            "reason": f"芯片目录无法解析 {target_chip}（{exc}）。推荐上传 CubeMX 生成的 Makefile/CMake 工程压缩包作为基座，不依赖独立 SDK。",
        }
    sdk_path = resolved.chip.sdk_path
    if not sdk_path:
        update_metadata(workspace, {"template_status": "failed", "template_error": f"{target_chip} 没有关联到已下载 SDK"})
        return {
            "status": "failed",
            "reason": f"{target_chip} 没有关联到已下载 SDK；推荐上传 CubeMX 生成的 Makefile/CMake 工程压缩包作为基座（自带 HAL/SDK），或先执行 make download-st-sdk。",
        }

    config = ProjectConfig(
        project_name=workspace.name,
        schematic_files=(),
        target_vendor=target_vendor,
        target_chip=target_chip,
        target_package=str(metadata.get("target_package") or "UNKNOWN"),
        sdk_path=Path(sdk_path),
        output_dir=workspace.output_dir,
        st_catalog_path=catalog_path,
        auto_resolve_st_sdk=False,
        reuse_schematic_artifacts=True,
        reuse_sdk_index=True,
        reuse_generated_project=True,
    )
    template_name = project_template_name(config)
    if not template_name:
        update_metadata(workspace, {"template_status": "skipped", "template_error": "没有匹配的本地模板"})
        return {"status": "skipped", "reason": "没有匹配的本地模板"}

    project_dir = generated_project_dir(workspace.output_dir)
    project_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    written.extend(apply_project_template(config, project_dir))
    written.extend(materialize_stm32_sdk(config, project_dir))
    written.extend(postprocess_generated_project(project_dir))
    metadata = update_metadata(
        workspace,
        {
            "generated_project_dir": str(project_dir),
            "template_name": template_name,
            "template_status": "ready",
            "template_error": "",
            "status": "template_initialized",
        },
    )
    return {
        "status": "ready",
        "template": template_name,
        "generated_project_dir": str(project_dir),
        "files_written": [
            str(path.relative_to(project_dir)) if path.is_relative_to(project_dir) else str(path)
            for path in written[:120]
        ],
        "file_count": len(written),
        "metadata": metadata,
    }


def reset_generated_project_to_template(workspace: ProjectWorkspace, catalog_path: Path) -> dict[str, Any]:
    overlay = snapshot_agent_overlay(workspace.output_dir, generated_project_dir(workspace.output_dir))
    cleared = delete_generated_project_outputs(workspace)
    try:
        template = initialize_project_template(workspace, catalog_path)
    except Exception as exc:
        update_metadata(workspace, {"template_status": "failed", "template_error": str(exc)})
        template = {"status": "failed", "reason": str(exc)}
    refresh_project_context(workspace)
    return {
        "status": "ready" if template.get("status") == "ready" else "template_not_ready",
        "agent_overlay": overlay,
        "cleared": cleared,
        "template": template,
    }


def restore_project_base(workspace: ProjectWorkspace, catalog_path: Path) -> dict[str, Any]:
    overlay = snapshot_agent_overlay(workspace.output_dir, generated_project_dir(workspace.output_dir))
    cleared = rollback_generated_stm32_project(workspace)
    try:
        template = initialize_project_template(workspace, catalog_path)
    except Exception as exc:
        update_metadata(workspace, {"template_status": "failed", "template_error": str(exc)})
        template = {"status": "failed", "reason": str(exc)}
    refresh_project_context(workspace)
    return {
        "status": "ready" if template.get("status") == "ready" else "template_not_ready",
        "agent_overlay": overlay,
        "cleared": cleared,
        "template": template,
    }


def _infer_target(raw_pages: list[dict[str, Any]]) -> dict[str, str]:
    for page in raw_pages:
        chip = page.get("chip")
        package = page.get("package")
        updates: dict[str, str] = {}
        if isinstance(chip, str) and chip and chip.upper() != "UNKNOWN":
            updates["target_chip"] = chip
        if isinstance(package, str) and package and package.upper() != "UNKNOWN":
            updates["target_package"] = package
        if updates:
            updates.setdefault("target_vendor", "STMicroelectronics")
            return updates
    return {}


def _write_text_only_artifacts(workspace: ProjectWorkspace) -> dict[str, Path]:
    metadata = read_metadata(workspace)
    index = build_document_index(workspace.root, list_project_files(workspace))
    module_knowledge_path = workspace.root / str(index.get("module_knowledge_path", "derived/module_knowledge.md"))
    module_text = module_knowledge_path.read_text(encoding="utf-8", errors="ignore") if module_knowledge_path.exists() else ""
    workspace.output_dir.mkdir(parents=True, exist_ok=True)

    hardware_path = hardware_knowledge_path(workspace.output_dir)
    pin_map_file = pin_map_path(workspace.output_dir)
    raw_pages_path = raw_schematic_pages_path(workspace.output_dir)
    hardware_path.parent.mkdir(parents=True, exist_ok=True)
    hardware_path.write_text(
        "\n".join(
            [
                f"# 硬件知识：{workspace.name}",
                "",
                f"- 目标厂商：{metadata.get('target_vendor') or 'STMicroelectronics'}",
                f"- 目标芯片：{metadata.get('target_chip') or 'UNKNOWN'}",
                f"- 目标封装：{metadata.get('target_package') or 'UNKNOWN'}",
                "",
                "## 文档路由",
                "",
                "```json",
                json.dumps(summarize_document_index(index), ensure_ascii=False, indent=2, sort_keys=True),
                "```",
                "",
                "## 模块文本知识",
                "",
                module_text[:120_000],
                "",
            ]
        ),
        encoding="utf-8",
    )
    pin_map_file.write_text(
        dumps_pretty(
            {
                "target": {
                    "vendor": metadata.get("target_vendor") or "STMicroelectronics",
                    "chip": metadata.get("target_chip") or "UNKNOWN",
                    "package": metadata.get("target_package") or "UNKNOWN",
                },
                "pins": [],
                "peripherals": [],
                "modules": [],
                "notes": ["仅文本解析；没有路由到 Kimi 的视觉页"],
            }
        ),
        encoding="utf-8",
    )
    raw_pages_path.write_text("[]\n", encoding="utf-8")
    return {
        "hardware_knowledge_path": hardware_path,
        "pin_map_path": pin_map_file,
        "raw_pages_path": raw_pages_path,
    }


def parse_project_documents_stream(
    workspace: ProjectWorkspace,
    catalog_path: Path,
    on_event: Callable[[str, dict[str, Any]], None],
) -> dict[str, Any]:
    context = refresh_project_context(workspace)
    on_event(
        "document_index",
        {
            "routing": context.get("document_index", {}).get("routing", {}),
            "documents": context.get("document_index", {}).get("documents", []),
            "module_knowledge_path": context.get("document_index", {}).get("module_knowledge_path", ""),
        },
    )
    docs = vision_documents(workspace)
    if not docs:
        artifacts = _write_text_only_artifacts(workspace)
        update_metadata(workspace, {"status": "text_documents_parsed"})
        refreshed_context = refresh_project_context(workspace)
        result = {
            "hardware_knowledge_path": str(artifacts["hardware_knowledge_path"]),
            "pin_map_path": str(artifacts["pin_map_path"]),
            "board_profile_path": str(board_profile_path(workspace.output_dir)),
            "raw_pages_path": str(artifacts["raw_pages_path"]),
            "inferred": {},
            "routing": refreshed_context.get("document_index", {}),
            "kimi_visual_pages": 0,
        }
        on_event("parse_done", result)
        return result

    metadata = read_metadata(workspace)
    target_chip = metadata.get("target_chip") or "UNKNOWN"
    target_package = metadata.get("target_package") or "UNKNOWN"
    config = ProjectConfig(
        project_name=workspace.name,
        schematic_files=tuple(docs),
        target_vendor=metadata.get("target_vendor") or "STMicroelectronics",
        target_chip=target_chip,
        target_package=target_package,
        sdk_path=Path("."),
        output_dir=workspace.output_dir,
        models=ModelConfig(kimi_thinking_enabled=False, kimi_max_completion_tokens=4096),
        st_catalog_path=catalog_path,
        auto_resolve_st_sdk=False,
        reuse_schematic_artifacts=True,
        reuse_sdk_index=True,
        reuse_generated_project=False,
    )
    on_event("parse_start", {"pages": len(docs), "chip": target_chip})
    artifacts = _parse_schematic_artifacts(config, workspace.output_dir, on_event=on_event)
    raw_pages = json.loads(artifacts.raw_pages_path.read_text(encoding="utf-8"))
    inferred = _infer_target(raw_pages)
    if inferred:
        update_metadata(workspace, {**inferred, "status": "documents_parsed"})
    else:
        update_metadata(workspace, {"status": "documents_parsed"})
    refreshed_context = refresh_project_context(workspace)
    result = {
        "hardware_knowledge_path": str(artifacts.hardware_knowledge_path),
        "pin_map_path": str(artifacts.pin_map_path),
        "board_profile_path": str(board_profile_path(workspace.output_dir)),
        "raw_pages_path": str(artifacts.raw_pages_path),
        "inferred": inferred,
        "routing": refreshed_context.get("document_index", {}),
        "kimi_visual_pages": len(docs),
    }
    on_event("parse_done", result)
    return result


def _schematic_artifacts_exist(workspace: ProjectWorkspace) -> bool:
    return existing_schematic_artifact_paths(workspace.output_dir) is not None


def _parse_schematic_artifacts(
    config: ProjectConfig,
    output_dir: Path,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> SchematicArtifacts:
    existing = existing_schematic_artifact_paths(output_dir)
    if config.reuse_schematic_artifacts and existing:
        hardware_path, pin_map_file, raw_pages_path = existing
        if on_event:
            on_event(
                "reuse",
                {
                    "kind": "schematic",
                    "message": "复用已有原理图解析产物，跳过 Kimi 视觉解析",
                    "hardware_knowledge_path": str(hardware_path),
                    "pin_map_path": str(pin_map_file),
                    "raw_pages_path": str(raw_pages_path),
                },
            )
        return SchematicArtifacts(
            hardware_knowledge_path=hardware_path,
            pin_map_path=pin_map_file,
            raw_pages_path=raw_pages_path,
        )
    return analyze_schematics(config, output_dir, on_event=on_event)
