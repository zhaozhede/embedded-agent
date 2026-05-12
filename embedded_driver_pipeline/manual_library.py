from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any

from .json_tools import dumps_pretty
from .manual_parser_bridge import parse_manual_pdf_to_dir, read_manual_outputs


MAX_SELECTED_MANUAL_CHARS = 160_000


def list_manuals(root: Path) -> list[dict[str, Any]]:
    root.mkdir(parents=True, exist_ok=True)
    manuals: list[dict[str, Any]] = []
    for path in sorted(root.iterdir()):
        if not path.is_dir() or path.name.startswith("."):
            continue
        metadata_path = path / "manual.json"
        if metadata_path.exists():
            manuals.append(json.loads(metadata_path.read_text(encoding="utf-8")))
    return manuals


def read_manual(root: Path, manual_id: str) -> dict[str, Any]:
    manual_dir = _manual_dir(root, manual_id)
    metadata_path = manual_dir / "manual.json"
    if not metadata_path.exists():
        raise FileNotFoundError(f"manual not found: {manual_id}")
    return json.loads(metadata_path.read_text(encoding="utf-8"))


def save_manual_upload(root: Path, filename: str, data: bytes) -> dict[str, Any]:
    if not filename.lower().endswith(".pdf"):
        raise ValueError("manual upload accepts PDF files only")
    root.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(data).hexdigest()
    manual_id = _manual_id(filename, digest)
    manual_dir = _manual_dir(root, manual_id)
    source_dir = manual_dir / "source"
    source_dir.mkdir(parents=True, exist_ok=True)
    source_path = source_dir / "original.pdf"
    source_path.write_bytes(data)

    existing = _read_json_if_exists(manual_dir / "manual.json")
    now = _now()
    status = existing.get("status") if existing.get("sha256") == digest else None
    if status not in {"parsed", "partial"}:
        status = "uploaded"
    metadata = {
        **existing,
        "manual_id": manual_id,
        "filename": filename,
        "sha256": digest,
        "bytes": len(data),
        "source_path": str(source_path),
        "status": status,
        "created_at": existing.get("created_at", now),
        "updated_at": now,
        "parsed_output_dir": str(manual_dir / "parsed"),
    }
    _write_manual_metadata(manual_dir, metadata)
    return metadata


def parse_manual(root: Path, manual_id: str, *, force: bool = False, use_vision: bool = True) -> dict[str, Any]:
    manual = read_manual(root, manual_id)
    manual_dir = _manual_dir(root, manual_id)
    source_path = Path(str(manual["source_path"]))
    output_dir = manual_dir / "parsed"
    data_dir = root / ".parser_data"

    _write_manual_metadata(manual_dir, {**manual, "status": "parsing", "updated_at": _now()})
    try:
        result = parse_manual_pdf_to_dir(source_path, output_dir, data_dir, force=force, use_vision=use_vision)
    except Exception as exc:
        failed = {**manual, "status": "failed", "error": str(exc), "updated_at": _now()}
        _write_manual_metadata(manual_dir, failed)
        raise

    parsed = _manual_parse_stats(result.output_dir)
    updated = {
        **manual,
        "status": "parsed",
        "error": "",
        "parsed_at": _now(),
        "updated_at": _now(),
        "parsed_output_dir": str(output_dir),
        "parsed_outputs": _manual_outputs(output_dir),
        "parse_report": parsed,
        "chunk_count": len(result.chunks),
    }
    if parsed.get("status") == "partial":
        updated["status"] = "partial"
    _write_manual_metadata(manual_dir, updated)
    return updated


def sync_project_manuals(workspace: Any, manual_root: Path, manual_ids: list[str]) -> dict[str, Any]:
    selected: list[dict[str, Any]] = []
    manual_ids = [str(manual_id) for manual_id in manual_ids if str(manual_id).strip()]
    for manual_id in manual_ids:
        manual = read_manual(manual_root, manual_id)
        if manual.get("status") not in {"parsed", "partial"}:
            continue
        selected.append(manual)

    derived_dir = workspace.root / "derived"
    derived_dir.mkdir(parents=True, exist_ok=True)
    selected_json = derived_dir / "selected_manuals.json"
    selected_md = derived_dir / "selected_manuals.md"
    selected_json.write_text(dumps_pretty({"manual_ids": manual_ids, "selected": selected}), encoding="utf-8")

    if selected:
        selected_md.write_text(_selected_manuals_markdown(selected), encoding="utf-8")
    elif selected_md.exists():
        selected_md.unlink()

    return {"manual_ids": manual_ids, "selected": selected, "knowledge_path": str(selected_md)}


def selected_manuals_for_project(workspace: Any, manual_root: Path) -> list[dict[str, Any]]:
    manual_ids = [str(item) for item in (workspace_metadata_manual_ids(workspace) or [])]
    manuals = []
    for manual_id in manual_ids:
        try:
            manuals.append(read_manual(manual_root, manual_id))
        except FileNotFoundError:
            manuals.append({"manual_id": manual_id, "status": "missing"})
    return manuals


def workspace_metadata_manual_ids(workspace: Any) -> list[str]:
    metadata_path = workspace.metadata_path
    if not metadata_path.exists():
        return []
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    values = metadata.get("manual_ids") or []
    return [str(value) for value in values if str(value).strip()]


def _selected_manuals_markdown(manuals: list[dict[str, Any]]) -> str:
    lines = [
        "# Selected Manual Knowledge",
        "",
        "These manuals are parsed once in the global manual library and selected for this STM32 project.",
        "",
    ]
    remaining = MAX_SELECTED_MANUAL_CHARS
    for manual in manuals:
        output_dir = Path(str(manual.get("parsed_output_dir", "")))
        lines.extend(
            [
                f"## {manual.get('filename', manual.get('manual_id', 'manual'))}",
                "",
                f"- manual_id: {manual.get('manual_id')}",
                f"- status: {manual.get('status')}",
                f"- chunks: {manual.get('chunk_count', '-')}",
                "",
            ]
        )
        result = read_manual_outputs(output_dir) if output_dir.exists() else None
        chunks = result.chunks if result else ()
        for chunk in chunks:
            text = str(chunk.get("text", "")).strip()
            if not text:
                continue
            header = f"### page {chunk.get('page') or '-'} · {chunk.get('title') or 'chunk'}\n\n"
            budget = remaining - len(header) - 2
            if budget <= 0:
                lines.append("...[selected manuals truncated]...")
                return "\n".join(lines)
            if len(text) > budget:
                text = text[:budget] + "\n...[truncated]..."
            lines.extend([header.rstrip(), "", text, ""])
            remaining -= len(header) + len(text) + 2
    return "\n".join(lines)


def _manual_outputs(output_dir: Path) -> dict[str, str]:
    outputs = {}
    for name in ("document.md", "document.pdf_like.md", "document.json", "chunks.jsonl", "manifest.json", "parse_report.json"):
        path = output_dir / name
        if path.exists():
            outputs[name] = str(path)
    return outputs


def _manual_parse_stats(output_dir: Path) -> dict[str, Any]:
    path = output_dir / "parse_report.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def _manual_dir(root: Path, manual_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", manual_id).strip("._-")
    if not safe:
        raise ValueError("manual_id is required")
    return (root / safe).resolve()


def _manual_id(filename: str, digest: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", Path(filename).stem).strip("._-")[:48] or "manual"
    return f"{stem}_{digest[:12]}"


def _write_manual_metadata(manual_dir: Path, metadata: dict[str, Any]) -> None:
    manual_dir.mkdir(parents=True, exist_ok=True)
    (manual_dir / "manual.json").write_text(dumps_pretty(metadata), encoding="utf-8")


def _read_json_if_exists(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
