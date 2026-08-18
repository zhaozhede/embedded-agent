from __future__ import annotations

import hashlib
import json
import re
import shutil
import time
from pathlib import Path
from typing import Any

from .json_tools import dumps_pretty
from .manual_parser_bridge import ManualParseResult, parse_manual_pdf_to_dir, read_manual_outputs


MAX_SELECTED_MANUAL_CHARS = 160_000
MAX_SELECTED_MANUAL_TITLES = 180
MAX_SELECTED_MANUAL_HIGHLIGHT_CHARS = 28_000
MANUAL_HIGHLIGHT_KEYWORDS = (
    "默认",
    "波特率",
    "baud",
    "uart",
    "usart",
    "串口",
    "at+ciobaud",
    "at+uart",
    "at command",
    "at指令",
    "at命令",
    "命令",
    "透传",
    "wifi",
    "esp8266",
    "gpio",
    "引脚",
    "复位",
    "reset",
    "ch_pd",
    "gpio0",
    "gpio2",
    "电源",
    "电压",
    "电流",
    "时序",
)
MANUAL_HIGHLIGHT_PRIORITY_KEYWORDS = (
    "默认波特率",
    "波特率",
    "baud",
    "at+ciobaud",
    "at+uart",
)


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
    existing_by_digest = _manual_by_digest(root, digest)
    if existing_by_digest:
        return existing_by_digest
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


def _manual_by_digest(root: Path, digest: str) -> dict[str, Any] | None:
    for manual in list_manuals(root):
        if manual.get("sha256") == digest:
            return manual
    return None


def parse_manual(
    root: Path,
    manual_id: str,
    *,
    force: bool = False,
    use_vision: bool = True,
    ocr_pages: tuple[int, ...] = (),
) -> dict[str, Any]:
    manual = read_manual(root, manual_id)
    manual_dir = _manual_dir(root, manual_id)
    source_path = Path(str(manual["source_path"]))
    output_dir = manual_dir / "parsed"
    data_dir = root / ".parser_data"

    _write_manual_metadata(manual_dir, {**manual, "status": "parsing", "updated_at": _now()})
    try:
        result = parse_manual_pdf_to_dir(
            source_path,
            output_dir,
            data_dir,
            force=force,
            use_vision=use_vision,
            ocr_pages=ocr_pages,
        )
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


def repair_manual_ocr_pages(root: Path, manual_id: str, pages: list[int] | tuple[int, ...]) -> dict[str, Any]:
    unique_pages = tuple(sorted({int(page) for page in pages if int(page) > 0}))
    if not unique_pages:
        return read_manual(root, manual_id)
    return parse_manual(root, manual_id, force=False, use_vision=True, ocr_pages=unique_pages)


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


def selected_manual_catalog_for_project(workspace: Any, manual_root: Path) -> list[dict[str, Any]]:
    catalog: list[dict[str, Any]] = []
    for manual in selected_manuals_for_project(workspace, manual_root):
        if manual.get("status") not in {"parsed", "partial"}:
            catalog.append(
                {
                    "manual_id": manual.get("manual_id"),
                    "filename": manual.get("filename"),
                    "status": manual.get("status"),
                    "available_for_search": False,
                    "reason": manual.get("error") or "手册未完成解析",
                }
            )
            continue
        output_dir = Path(str(manual.get("parsed_output_dir", "")))
        result = read_manual_outputs(output_dir) if output_dir.exists() else None
        titles = []
        if result:
            seen: set[str] = set()
            for chunk in result.chunks:
                title = _manual_chunk_title(chunk)
                if title in seen:
                    continue
                seen.add(title)
                titles.append(title)
                if len(titles) >= MAX_SELECTED_MANUAL_TITLES:
                    titles.append("...[目录已截断]...")
                    break
        catalog.append(
            {
                "manual_id": manual.get("manual_id"),
                "filename": manual.get("filename"),
                "status": manual.get("status"),
                "chunk_count": manual.get("chunk_count", len(result.chunks) if result else 0),
                "available_for_search": bool(result and result.chunks),
                "topics": titles,
            }
        )
    return catalog


def search_project_manuals(
    workspace: Any,
    manual_root: Path,
    query: str,
    *,
    limit: int = 8,
    max_chars: int = 18_000,
) -> list[dict[str, Any]]:
    manual_ids = workspace_metadata_manual_ids(workspace)
    return search_manual_chunks(manual_root, manual_ids, query, limit=limit, max_chars=max_chars)


def search_manual_chunks(
    manual_root: Path,
    manual_ids: list[str],
    query: str,
    *,
    limit: int = 8,
    max_chars: int = 18_000,
) -> list[dict[str, Any]]:
    tokens = _manual_query_tokens(query)
    scored: list[tuple[int, int, dict[str, Any]]] = []
    for manual_id in [str(item) for item in manual_ids if str(item).strip()]:
        try:
            manual = read_manual(manual_root, manual_id)
        except FileNotFoundError:
            continue
        if manual.get("status") not in {"parsed", "partial"}:
            continue
        output_dir = Path(str(manual.get("parsed_output_dir", "")))
        result = read_manual_outputs(output_dir) if output_dir.exists() else None
        if not result:
            continue
        repair_pages = _manual_search_ocr_pages(manual_root, manual, result, query, tokens)
        if repair_pages:
            try:
                manual = repair_manual_ocr_pages(manual_root, manual_id, repair_pages)
                output_dir = Path(str(manual.get("parsed_output_dir", "")))
                result = read_manual_outputs(output_dir) if output_dir.exists() else None
            except Exception:
                pass
            if not result:
                continue
        filename = str(manual.get("filename", manual_id))
        for index, chunk in enumerate(result.chunks):
            text = str(chunk.get("text", "")).strip()
            if not text:
                continue
            title = _manual_chunk_title(chunk)
            haystack = f"{filename}\n{title}\n{text}".lower()
            score = _manual_chunk_score(haystack, tokens, query)
            if score <= 0:
                continue
            scored.append(
                (
                    score,
                    index,
                    {
                        "manual_id": manual_id,
                        "filename": filename,
                        "page": chunk.get("page"),
                        "title": title,
                        "score": score,
                        "text": text,
                    },
                )
            )

    scored.sort(key=lambda item: (-item[0], item[2].get("filename", ""), item[1]))
    selected: list[dict[str, Any]] = []
    used_chars = 0
    for _score, _index, chunk in scored:
        text = str(chunk["text"])
        if used_chars + len(text) > max_chars and selected:
            break
        allowed = max(0, max_chars - used_chars)
        if len(text) > allowed:
            text = text[:allowed] + "\n...[手册检索结果已截断]..."
        selected.append({**chunk, "text": text})
        used_chars += len(text)
        if len(selected) >= limit:
            break
    return selected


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


def delete_manual(root: Path, manual_id: str) -> dict[str, Any]:
    manual = read_manual(root, manual_id)
    manual_dir = _manual_dir(root, manual_id)
    if manual_dir.exists():
        shutil.rmtree(manual_dir)
    return {"deleted": manual_id, "filename": manual.get("filename", manual_id)}


def _selected_manuals_markdown(manuals: list[dict[str, Any]]) -> str:
    lines = [
        "# 已选手册索引",
        "",
        "这些手册已在全局手册库中解析，并被当前 STM32 项目选用。",
        "本文件只保存手册清单和目录索引，不复制长手册正文；需要正文依据时应使用 manual_search 工具或后端检索结果。",
        "模型默认用中文回答；技术标识符保持原样。",
        "",
    ]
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
        if not chunks:
            lines.extend(["（未找到可检索文本块）", ""])
            continue
        lines.extend(["### 目录索引", ""])
        seen: set[str] = set()
        written = 0
        for chunk in chunks:
            title = _manual_chunk_title(chunk)
            if title in seen:
                continue
            seen.add(title)
            lines.append(f"- {title}")
            written += 1
            if written >= MAX_SELECTED_MANUAL_TITLES:
                lines.append("...[目录已截断]...")
                break
        lines.append("")
    return "\n".join(lines)


def _selected_manual_highlights(manuals: list[dict[str, Any]]) -> list[str]:
    scored: list[tuple[int, str, int, str, str]] = []
    for manual in manuals:
        output_dir = Path(str(manual.get("parsed_output_dir", "")))
        result = read_manual_outputs(output_dir) if output_dir.exists() else None
        if not result:
            continue
        filename = str(manual.get("filename", manual.get("manual_id", "manual")))
        for index, chunk in enumerate(result.chunks):
            text = str(chunk.get("text", "")).strip()
            if not text:
                continue
            haystack = f"{chunk.get('title') or ''}\n{text}".lower()
            score = sum(1 for keyword in MANUAL_HIGHLIGHT_KEYWORDS if keyword.lower() in haystack)
            score += sum(3 for keyword in MANUAL_HIGHLIGHT_PRIORITY_KEYWORDS if keyword.lower() in haystack)
            if score <= 0:
                continue
            scored.append((score, filename, index, _manual_chunk_title(chunk), text))
    if not scored:
        return []

    scored.sort(key=lambda item: (-item[0], item[1], item[2]))
    lines = [
        "## 自动重点摘录",
        "",
        "下面是从已选手册中按嵌入式生成风险自动提前抽出的片段，供需求对话和生成工程优先读取。",
        "",
    ]
    used = sum(len(line) + 1 for line in lines)
    seen: set[tuple[str, str]] = set()
    for score, filename, _index, title, text in scored:
        key = (filename, title)
        if key in seen:
            continue
        seen.add(key)
        excerpt = text[:2200]
        if len(text) > len(excerpt):
            excerpt += "\n...[重点摘录已截断]..."
        block = [
            f"### {filename} · {title}",
            "",
            f"- 命中强度: {score}",
            "",
            excerpt,
            "",
        ]
        block_size = sum(len(line) + 1 for line in block)
        if used + block_size > MAX_SELECTED_MANUAL_HIGHLIGHT_CHARS:
            lines.append("...[自动重点摘录已截断]...")
            break
        lines.extend(block)
        used += block_size
    return lines


def _manual_chunk_title(chunk: dict[str, Any]) -> str:
    page = chunk.get("page")
    title = str(chunk.get("title") or "文本块").strip()
    if page:
        return f"第 {page} 页 · {title}"
    return title


def _manual_query_tokens(query: str) -> set[str]:
    tokens = {token.lower() for token in re.findall(r"[A-Za-z0-9_+\-.]{2,}", query)}
    tokens.update(
        term
        for term in (
            "默认",
            "波特率",
            "命令",
            "指令",
            "串口",
            "透传",
            "引脚",
            "复位",
            "下载",
            "烧录",
            "电源",
            "电压",
            "电流",
            "地址",
            "寄存器",
            "时序",
            "初始化",
            "配置",
            "服务器",
            "客户端",
            "连接",
            "发送",
            "接收",
            "数据",
            "格式",
            "语法",
            "热点",
        )
        if term in query
    )
    return tokens


def _manual_chunk_score(haystack: str, tokens: set[str], raw_query: str) -> int:
    score = sum(1 for token in tokens if token and token in haystack)
    lowered_query = raw_query.strip().lower()
    if lowered_query and lowered_query in haystack:
        score += 4
    for keyword in MANUAL_HIGHLIGHT_PRIORITY_KEYWORDS:
        if keyword.lower() in haystack and keyword.lower() in lowered_query:
            score += 3
    return score


def _manual_search_ocr_pages(
    manual_root: Path,
    manual: dict[str, Any],
    result: ManualParseResult,
    query: str,
    tokens: set[str],
) -> list[int]:
    unresolved = _manual_unresolved_ocr_pages(manual_root, manual)
    if not unresolved:
        return []

    pages_by_match: set[int] = set()
    for chunk in result.chunks:
        page = _safe_int(chunk.get("page"))
        if page not in unresolved:
            continue
        haystack = f"{chunk.get('title') or ''}\n{chunk.get('text') or ''}".lower()
        if _manual_chunk_score(haystack, tokens, query) > 0:
            pages_by_match.add(page)
    if pages_by_match:
        return sorted(pages_by_match)

    if _query_has_precise_identifier(query):
        full_text = "\n".join(str(chunk.get("text") or "") for chunk in result.chunks).lower()
        if not any(token in full_text for token in tokens if token.startswith("at+") or token.startswith("+")):
            return sorted(unresolved)[:8]
    return []


def _manual_unresolved_ocr_pages(manual_root: Path, manual: dict[str, Any]) -> set[int]:
    pages: set[int] = set()
    for page_data in _manual_parser_page_data(manual_root, manual):
        page = _safe_int(page_data.get("page"))
        if page <= 0:
            continue
        ocr_result = page_data.get("page_ocr_result")
        if isinstance(ocr_result, dict) and ocr_result:
            status = str(ocr_result.get("status") or "")
            if status == "parsed" or status in {"vision_skipped_no_api_key", "vision_skipped_api_key_invalid"}:
                continue
        text = str(page_data.get("markdown") or "")
        if page_data.get("needs_page_ocr") or (
            page_data.get("needs_vision") and len(text.strip()) < 220 and not page_data.get("figures")
        ):
            pages.add(page)
    return pages


def _manual_parser_page_data(manual_root: Path, manual: dict[str, Any]) -> list[dict[str, Any]]:
    source_path = Path(str(manual.get("source_path", "")))
    if not source_path.exists():
        return []
    try:
        doc_id = hashlib.sha256(source_path.read_bytes()).hexdigest()[:16]
    except OSError:
        return []
    pages_dir = manual_root / ".parser_data" / "library" / doc_id / "pages"
    if not pages_dir.exists():
        return []
    pages: list[dict[str, Any]] = []
    for path in sorted(pages_dir.glob("page_*.json")):
        try:
            pages.append(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            continue
    return pages


def _query_has_precise_identifier(query: str) -> bool:
    return bool(re.search(r"\b[A-Za-z]{1,8}\+[A-Za-z0-9_]+", query) or re.search(r"\+[A-Za-z0-9_]{2,}", query))


def _safe_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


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
