from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .json_tools import dumps_pretty
from .protocol_spreadsheet import SPREADSHEET_SUFFIXES, parse_protocol_spreadsheet_to_dir


TEXT_SUFFIXES = {".c", ".h", ".cpp", ".hpp", ".md", ".txt", ".json", ".yaml", ".yml", ".ini", ".cfg", ".ld", ".s", ".S"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
PDF_SUFFIX = ".pdf"
SCHEMA_VERSION = 6
CHUNK_CHARS = 1800
CHUNK_OVERLAP = 180
MAX_CHUNKS_PER_DOC = 80
MAX_VISION_PAGES_PER_DOC = 4

SCHEMATIC_NAME_KEYWORDS = (
    "schematic",
    "sch",
    "circuit",
    "原理图",
    "电路图",
)
VISION_PAGE_KEYWORDS = (
    "schematic",
    "circuit",
    "原理图",
    "电路图",
    "timing diagram",
    "时序图",
    "waveform diagram",
    "波形图",
    "pinout",
    "pin assignment diagram",
    "引脚图",
    "引脚分配图",
    "管脚图",
    "框图",
    "block diagram",
)


def build_document_index(project_root: Path, files: list[dict[str, Any]]) -> dict[str, Any]:
    derived_dir = project_root / "derived"
    vision_dir = derived_dir / "vision_pages"
    derived_dir.mkdir(parents=True, exist_ok=True)
    vision_dir.mkdir(parents=True, exist_ok=True)

    source_fingerprint = {
        "schema_version": SCHEMA_VERSION,
        "files": [
            {
                "path": item["path"],
                "bytes": item["bytes"],
                "sha256": item["sha256"],
                "updated_at": item["updated_at"],
            }
            for item in files
        ],
    }
    digest = hashlib.sha256(json.dumps(source_fingerprint, sort_keys=True).encode("utf-8")).hexdigest()
    index_path = derived_dir / "document_index.json"
    module_knowledge_path = derived_dir / "module_knowledge.md"
    if index_path.exists():
        existing = json.loads(index_path.read_text(encoding="utf-8"))
        if (
            existing.get("digest") == digest
            and existing.get("schema_version") == SCHEMA_VERSION
            and module_knowledge_path.exists()
        ):
            return existing

    documents: list[dict[str, Any]] = []
    chunks: list[dict[str, Any]] = []
    vision_pages: list[dict[str, Any]] = []
    warnings: list[str] = []

    for item in files:
        path = project_root / item["path"]
        doc, doc_chunks, doc_vision, doc_warnings = _route_file(project_root, path, item, vision_dir)
        documents.append(doc)
        chunks.extend(doc_chunks)
        vision_pages.extend(doc_vision)
        warnings.extend(doc_warnings)

    index = {
        "schema_version": SCHEMA_VERSION,
        "digest": digest,
        "documents": documents,
        "chunks": chunks,
        "vision_pages": vision_pages,
        "routing": {
            "document_count": len(documents),
            "text_chunk_count": len(chunks),
            "kimi_visual_page_count": len(vision_pages),
            "warnings": warnings,
        },
        "document_index_path": str(index_path.relative_to(project_root)),
        "module_knowledge_path": str(module_knowledge_path.relative_to(project_root)),
    }
    index_path.write_text(dumps_pretty(index), encoding="utf-8")
    module_knowledge_path.write_text(_module_knowledge_markdown(index), encoding="utf-8")
    return index


def summarize_document_index(index: dict[str, Any]) -> dict[str, Any]:
    return {
        "digest": index.get("digest"),
        "routing": index.get("routing", {}),
        "documents": [
            {
                "path": item.get("path"),
                "route": item.get("route"),
                "text_chars": item.get("text_chars", 0),
                "text_chunks": item.get("text_chunks", 0),
                "vision_pages": item.get("vision_pages", 0),
                "notes": item.get("notes", []),
                "parsed_outputs": item.get("parsed_outputs", {}),
                "sheet_count": item.get("sheet_count", 0),
                "color_count": item.get("color_count", 0),
                "protocol_highlights": item.get("protocol_highlights", []),
            }
            for item in index.get("documents", [])
        ],
        "protocol_highlights": [
            {"path": doc.get("path"), **highlight}
            for doc in index.get("documents", [])
            for highlight in (doc.get("protocol_highlights") or [])[:20]
        ][:80],
        "document_index_path": index.get("document_index_path"),
        "module_knowledge_path": index.get("module_knowledge_path"),
    }


def load_document_index(project_root: Path) -> dict[str, Any] | None:
    path = project_root / "derived" / "document_index.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def select_relevant_chunks(project_root: Path, query: str, limit: int = 8, max_chars: int = 24_000) -> list[dict[str, Any]]:
    index = load_document_index(project_root)
    if not index:
        return []
    tokens = _query_tokens(query)
    scored = []
    for chunk in index.get("chunks", []):
        text = str(chunk.get("text", ""))
        haystack = f"{chunk.get('path', '')} {chunk.get('title', '')} {text}".lower()
        score = _score_text(haystack, tokens, query)
        if score > 0:
            scored.append((score, chunk))
    if not scored and index.get("chunks"):
        scored = [(1, chunk) for chunk in index.get("chunks", [])[:limit]]
    scored.sort(key=lambda item: (-item[0], item[1].get("id", "")))

    selected: list[dict[str, Any]] = []
    used_chars = 0
    for score, chunk in scored:
        text = str(chunk.get("text", ""))
        if used_chars + len(text) > max_chars and selected:
            break
        item = {key: value for key, value in chunk.items() if key != "text"}
        item["score"] = score
        item["text"] = text[: max(0, max_chars - used_chars)]
        used_chars += len(item["text"])
        selected.append(item)
        if len(selected) >= limit:
            break
    return selected


def _route_file(
    project_root: Path,
    path: Path,
    item: dict[str, Any],
    vision_dir: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    rel = item["path"]
    suffix = path.suffix.lower()
    doc = {
        "path": rel,
        "kind": item.get("kind", "unknown"),
        "bytes": item.get("bytes", 0),
        "sha256": item.get("sha256"),
        "route": "skipped",
        "text_chars": 0,
        "text_chunks": 0,
        "vision_pages": 0,
        "notes": [],
    }
    warnings: list[str] = []

    if suffix in TEXT_SUFFIXES:
        text = path.read_text(encoding="utf-8", errors="ignore")
        chunks = _chunk_text(rel, text, page=None)
        doc.update({"route": "text_deepseek", "text_chars": len(text), "text_chunks": len(chunks)})
        return doc, chunks, [], warnings

    if suffix in IMAGE_SUFFIXES:
        vision = [_vision_record(project_root, path, source=rel, page=None, reason="上传的图片")]
        doc.update({"route": "vision_kimi", "vision_pages": 1})
        return doc, [], vision, warnings

    if suffix == PDF_SUFFIX:
        return _route_pdf(project_root, path, item, vision_dir, doc)

    if suffix in SPREADSHEET_SUFFIXES:
        return _route_spreadsheet(project_root, path, item, doc)

    doc["notes"].append("不支持的文件类型")
    return doc, [], [], warnings


def _route_spreadsheet(
    project_root: Path,
    path: Path,
    item: dict[str, Any],
    doc: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    rel = item["path"]
    output_dir = project_root / "derived" / "protocol_spreadsheets" / _safe_id(rel)
    warnings: list[str] = []
    try:
        result = parse_protocol_spreadsheet_to_dir(path, output_dir)
    except Exception as exc:
        doc["notes"].append(f"Excel 协议解析失败：{exc}")
        doc.update({"route": "spreadsheet_parse_failed"})
        return doc, [], [], warnings

    chunks = _chunk_text(rel, result.markdown, page=None)
    try:
        markdown_rel = result.markdown_path.relative_to(project_root).as_posix()
        manifest_rel = result.manifest_path.relative_to(project_root).as_posix()
    except ValueError:
        markdown_rel = str(result.markdown_path)
        manifest_rel = str(result.manifest_path)
    doc.update(
        {
            "route": "spreadsheet_protocol",
            "text_chars": len(result.markdown),
            "text_chunks": len(chunks),
            "vision_pages": 0,
            "parsed_outputs": {
                "markdown": markdown_rel,
                "manifest": manifest_rel,
            },
            "sheet_count": len(result.manifest.get("sheets", [])),
            "color_count": len(result.manifest.get("color_legend", [])),
            "protocol_highlights": result.manifest.get("protocol_highlights", [])[:80],
        }
    )
    return doc, chunks[:MAX_CHUNKS_PER_DOC], [], warnings


def _route_pdf(
    project_root: Path,
    path: Path,
    item: dict[str, Any],
    vision_dir: Path,
    doc: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    rel = item["path"]
    warnings: list[str] = []
    page_texts = _extract_pdf_pages(path)
    page_count = len(page_texts) or _pdf_page_count(path)
    filename_hint = _has_any(rel, SCHEMATIC_NAME_KEYWORDS)
    chunks: list[dict[str, Any]] = []
    vision: list[dict[str, Any]] = []

    for page_index, text in enumerate(page_texts, start=1):
        if text.strip():
            chunks.extend(_chunk_text(rel, text, page=page_index))
        reason = _vision_reason(rel, text, page_count, filename_hint)
        if reason and len(vision) < MAX_VISION_PAGES_PER_DOC:
            rendered = _render_pdf_page(path, page_index, vision_dir)
            if rendered:
                vision.append(_vision_record(project_root, rendered, source=rel, page=page_index, reason=reason))
            else:
                warnings.append(f"无法渲染 {rel} 第 {page_index} 页；请安装 poppler-utils 以启用 Kimi 视觉路由")

    if not page_texts and (filename_hint or 0 < page_count <= 3):
        for page_index in range(1, min(page_count, MAX_VISION_PAGES_PER_DOC) + 1):
            rendered = _render_pdf_page(path, page_index, vision_dir)
            if rendered:
                vision.append(_vision_record(project_root, rendered, source=rel, page=page_index, reason="扫描版视觉 PDF"))
            else:
                warnings.append(f"无法渲染 {rel} 第 {page_index} 页；请安装 poppler-utils 以启用 Kimi 视觉路由")
    elif not page_texts:
        doc["notes"].append("没有可抽取文本；长扫描 PDF 已跳过自动 Kimi 路由")

    doc.update(
        {
            "route": _pdf_route_name(chunks, vision),
            "page_count": page_count,
            "text_chars": sum(len(chunk["text"]) for chunk in chunks),
            "text_chunks": len(chunks),
            "vision_pages": len(vision),
        }
    )
    if len(vision) >= MAX_VISION_PAGES_PER_DOC:
        doc["notes"].append(f"vision routing capped at {MAX_VISION_PAGES_PER_DOC} pages")
    return doc, chunks[:MAX_CHUNKS_PER_DOC], vision, warnings


def _chunk_text(path: str, text: str, page: int | None) -> list[dict[str, Any]]:
    normalized = re.sub(r"\n{3,}", "\n\n", text.replace("\r\n", "\n")).strip()
    if not normalized:
        return []
    chunks: list[dict[str, Any]] = []
    start = 0
    index = 0
    while start < len(normalized) and len(chunks) < MAX_CHUNKS_PER_DOC:
        end = min(len(normalized), start + CHUNK_CHARS)
        chunk_text = normalized[start:end].strip()
        if chunk_text:
            page_part = f"p{page}" if page else "text"
            chunks.append(
                {
                    "id": f"{_safe_id(path)}:{page_part}:{index}",
                    "path": path,
                    "page": page,
                    "title": _title_from_text(chunk_text),
                    "text": chunk_text,
                }
            )
        if end >= len(normalized):
            break
        start = max(end - CHUNK_OVERLAP, start + 1)
        index += 1
    return chunks


def _extract_pdf_pages(path: Path) -> list[str]:
    if not shutil.which("pdftotext"):
        return []
    try:
        result = subprocess.run(
            ["pdftotext", "-layout", str(path), "-"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=30,
        )
    except (subprocess.SubprocessError, OSError):
        return []
    pages = [page.strip() for page in result.stdout.split("\f")]
    return [page for page in pages if page]


def _pdf_page_count(path: Path) -> int:
    if not shutil.which("pdfinfo"):
        return 0
    try:
        result = subprocess.run(
            ["pdfinfo", str(path)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
        )
    except (subprocess.SubprocessError, OSError):
        return 0
    match = re.search(r"^Pages:\s+(\d+)$", result.stdout, re.MULTILINE)
    return int(match.group(1)) if match else 0


def _render_pdf_page(path: Path, page: int, vision_dir: Path) -> Path | None:
    if not shutil.which("pdftoppm"):
        return None
    stem = f"{_safe_id(path.stem)}_{hashlib.sha1(str(path).encode('utf-8')).hexdigest()[:8]}_p{page}"
    prefix = vision_dir / stem
    target = prefix.with_suffix(".png")
    if target.exists():
        return target
    try:
        subprocess.run(
            ["pdftoppm", "-png", "-singlefile", "-r", "150", "-f", str(page), "-l", str(page), str(path), str(prefix)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    return target if target.exists() else None


def _vision_reason(path: str, text: str, page_count: int, filename_hint: bool) -> str:
    if filename_hint:
        return "文件名包含原理图/电路图关键词"
    if page_count > 6:
        return ""
    if _has_any(text, VISION_PAGE_KEYWORDS):
        return "页面包含视觉关键词"
    if 0 < page_count <= 6 and _looks_like_schematic_text(text):
        return "短 PDF 且包含类似原理图的网络名"
    if len(text.strip()) < 120 and 0 < page_count <= 6:
        return "短 PDF 页面文本很少"
    return ""


def _vision_record(project_root: Path, image_path: Path, source: str, page: int | None, reason: str) -> dict[str, Any]:
    try:
        rel_image = image_path.relative_to(project_root).as_posix()
    except ValueError:
        rel_image = str(image_path)
    return {
        "source_path": source,
        "page": page,
        "image_path": rel_image,
        "reason": reason,
    }


def _module_knowledge_markdown(index: dict[str, Any]) -> str:
    selected_chunks, excluded = _module_knowledge_chunks(index)
    lines = [
        "# 模块知识",
        "",
        "由本地文本抽取生成，只保留业务/模块资料。原理图硬件事实使用 output/analysis，已选手册正文使用 manual_search。",
        "DeepSeek/OpenCode 在代码生成前可读取这些文本块；默认请用中文回答，技术标识符保持原样。",
        "",
        "## 文档路由",
        "",
        "```json",
        json.dumps(index["routing"], ensure_ascii=False, indent=2, sort_keys=True),
        "```",
        "",
    ]
    for doc in index.get("documents", []):
        lines.append(f"- {doc['path']}: {doc['route']}, text_chunks={doc['text_chunks']}, vision_pages={doc['vision_pages']}")
    lines.extend(["", "## 已排除", ""])
    if excluded:
        for item in excluded:
            lines.append(f"- {item['path']}: {item['reason']}")
    else:
        lines.append("- 无")
    lines.extend(["", "## 文本块", ""])
    if not selected_chunks:
        lines.append("暂无业务/模块文本资料。")
        lines.append("")
    for chunk in selected_chunks:
        page = f" 第 {chunk['page']} 页" if chunk.get("page") else ""
        lines.extend([f"### {chunk['path']}{page}", "", chunk["text"], ""])
    lines.extend(["## Kimi 视觉页", ""])
    for page in index.get("vision_pages", []):
        lines.append(f"- {page['source_path']} 页={page.get('page') or '-'} -> {page['image_path']} ({page['reason']})")
    lines.append("")
    return "\n".join(lines)


def _module_knowledge_chunks(index: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    docs = {str(doc.get("path") or ""): doc for doc in index.get("documents", [])}
    selected: list[dict[str, Any]] = []
    excluded_by_path: dict[str, str] = {}
    for chunk in index.get("chunks", []):
        path = str(chunk.get("path") or "")
        doc = docs.get(path, {})
        reason = _module_knowledge_exclude_reason(path, doc)
        if reason:
            excluded_by_path[path] = reason
            continue
        selected.append(chunk)
    excluded = [{"path": path, "reason": reason} for path, reason in sorted(excluded_by_path.items())]
    return selected, excluded


def _module_knowledge_exclude_reason(path: str, doc: dict[str, Any]) -> str:
    route = str(doc.get("route") or "")
    if path == "derived/selected_manuals.md":
        return "已选手册只保留索引；正文应通过 manual_search 检索，避免把长手册目录混入工程生成上下文。"
    if path.startswith("derived/"):
        return "派生文件不再回灌到模块知识，避免上下文循环。"
    if "visual_kimi" in route or int(doc.get("vision_pages") or 0) > 0:
        return "该文档包含原理图/视觉页，硬件事实应以 Kimi 解析后的 output/analysis 为准。"
    return ""


def _pdf_route_name(chunks: list[dict[str, Any]], vision: list[dict[str, Any]]) -> str:
    if chunks and vision:
        return "pdf_text_deepseek_plus_visual_kimi"
    if chunks:
        return "pdf_text_deepseek"
    if vision:
        return "pdf_visual_kimi"
    return "pdf_skipped"


def _query_tokens(query: str) -> set[str]:
    tokens = {token.lower() for token in re.findall(r"[A-Za-z0-9_+\-]{2,}", query)}
    tokens.update(token.lower() for token in ("uart", "usart", "i2c", "spi", "gpio", "adc", "pwm", "timer", "can", "usb") if token.lower() in query.lower())
    tokens.update(
        term
        for term in (
            "传感器",
            "温度",
            "地址",
            "寄存器",
            "时序",
            "引脚",
            "串口",
            "电机",
            "模块",
            "电源",
            "通信",
            "默认",
            "波特率",
            "命令",
            "指令",
            "透传",
            "复位",
            "下载",
            "烧录",
            "电压",
            "电流",
            "协议",
            "通信协议",
            "表格",
            "帧头",
            "帧格式",
            "帧长度",
            "包头",
            "功能字",
            "数据字段",
            "校验",
            "校验位",
            "小端",
            "大端",
            "加速度",
            "角速度",
            "角度",
            "输出频率",
            "频率",
            "原始数据",
        )
        if term in query
    )
    return tokens


def _score_text(haystack: str, tokens: set[str], raw_query: str) -> int:
    if not tokens and raw_query.strip():
        return 1 if raw_query.strip().lower() in haystack else 0
    return sum(1 for token in tokens if token in haystack)


def _has_any(text: str, keywords: tuple[str, ...]) -> bool:
    lower = text.lower()
    return any(keyword.lower() in lower for keyword in keywords)


def _looks_like_schematic_text(text: str) -> bool:
    lower = text.lower()
    net_hits = sum(1 for token in ("vcc", "gnd", "vdd", "vss", "scl", "sda", "miso", "mosi", "tx", "rx") if token in lower)
    pin_hits = len(re.findall(r"\bP[A-K][0-9]{1,2}\b", text.upper()))
    return net_hits >= 4 or pin_hits >= 6


def _title_from_text(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line:
            return line[:120]
    return ""


def _safe_id(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._-")[:80] or "doc"
