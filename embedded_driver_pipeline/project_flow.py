from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import ProjectConfig
from .pipeline import run_pipeline
from .project_workspace import (
    ProjectWorkspace,
    read_metadata,
    update_metadata,
    visual_documents,
    write_project_config,
)
from .schematic import analyze_schematics


def parse_project_documents(workspace: ProjectWorkspace, catalog_path: Path) -> dict[str, Any]:
    docs = visual_documents(workspace)
    if not docs:
        raise ValueError("project has no visual documents to parse")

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
    return {
        "hardware_knowledge_path": str(artifacts.hardware_knowledge_path),
        "pin_map_path": str(artifacts.pin_map_path),
        "raw_pages_path": str(artifacts.raw_pages_path),
        "inferred": inferred,
    }


def generate_project(workspace: ProjectWorkspace, catalog_path: Path) -> dict[str, Any]:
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
