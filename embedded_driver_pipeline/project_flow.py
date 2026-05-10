from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import ProjectConfig
from .document_router import build_document_index, summarize_document_index
from .json_tools import dumps_pretty
from .pipeline import run_pipeline
from .project_chat import write_requirements_log
from .project_workspace import (
    ProjectWorkspace,
    list_project_files,
    read_metadata,
    refresh_project_context,
    update_metadata,
    vision_documents,
    write_project_config,
)
from .schematic import analyze_schematics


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
        st_catalog_path=catalog_path,
        auto_resolve_st_sdk=False,
        reuse_schematic_artifacts=False,
        reuse_sdk_index=True,
        reuse_generated_project=False,
    )
    artifacts = analyze_schematics(config, workspace.output_dir)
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
        "raw_pages_path": str(artifacts.raw_pages_path),
        "inferred": inferred,
        "routing": refreshed_context.get("document_index", {}),
        "kimi_visual_pages": len(docs),
    }


def generate_project(workspace: ProjectWorkspace, catalog_path: Path) -> dict[str, Any]:
    refresh_project_context(workspace)
    write_requirements_log(workspace)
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

    hardware_path = workspace.output_dir / "hardware_knowledge.md"
    pin_map_path = workspace.output_dir / "pin_map.json"
    raw_pages_path = workspace.output_dir / "raw_schematic_pages.json"
    hardware_path.write_text(
        "\n".join(
            [
                f"# Hardware Knowledge: {workspace.name}",
                "",
                f"- Target vendor: {metadata.get('target_vendor') or 'STMicroelectronics'}",
                f"- Target chip: {metadata.get('target_chip') or 'UNKNOWN'}",
                f"- Target package: {metadata.get('target_package') or 'UNKNOWN'}",
                "",
                "## Document Routing",
                "",
                "```json",
                json.dumps(summarize_document_index(index), ensure_ascii=False, indent=2, sort_keys=True),
                "```",
                "",
                "## Module Text Knowledge",
                "",
                module_text[:120_000],
                "",
            ]
        ),
        encoding="utf-8",
    )
    pin_map_path.write_text(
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
                "notes": ["text-only parse; no Kimi visual pages were routed"],
            }
        ),
        encoding="utf-8",
    )
    raw_pages_path.write_text("[]\n", encoding="utf-8")
    return {
        "hardware_knowledge_path": hardware_path,
        "pin_map_path": pin_map_path,
        "raw_pages_path": raw_pages_path,
    }


def _schematic_artifacts_exist(workspace: ProjectWorkspace) -> bool:
    return all(
        (workspace.output_dir / name).exists()
        for name in ("hardware_knowledge.md", "pin_map.json", "raw_schematic_pages.json")
    )
