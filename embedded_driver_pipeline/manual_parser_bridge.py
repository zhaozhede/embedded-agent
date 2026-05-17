from __future__ import annotations

import hashlib
import html as _html
import json
import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ManualParseResult:
    output_dir: Path
    chunks: tuple[dict[str, Any], ...]
    summary: dict[str, Any]
    html_path: str = ""


def _pdf_page_count(pdf_path: Path) -> int:
    try:
        result = subprocess.run(
            ["pdfinfo", str(pdf_path)],
            capture_output=True, text=True, timeout=15,
        )
        for line in result.stdout.splitlines():
            if line.lower().startswith("Pages:"):
                return int(line.split(":")[1].strip())
    except Exception:
        pass
    return 0


def parse_manual_pdf_to_dir(
    pdf_path: Path,
    output_dir: Path,
    data_dir: Path,
    *,
    force: bool = False,
    use_vision: bool = True,
    ocr_pages: tuple[int, ...] = (),
    timeout_seconds: int = 1800,
) -> ManualParseResult:
    parser_root = local_parser_root()
    if not parser_root.exists():
        raise FileNotFoundError(f"local manual parser not found: {parser_root}")

    python = manual_parser_python()

    env = os.environ.copy()
    env.setdefault("OPEN_BROWSER", "false")
    env["DATA_DIR"] = str(data_dir.resolve())
    if not env.get("MOONSHOT_API_KEY") and env.get("KIMI_API_KEY"):
        env["MOONSHOT_API_KEY"] = env["KIMI_API_KEY"]

    output_dir.mkdir(parents=True, exist_ok=True)
    command = [
        str(python),
        "-m",
        "app.cli",
        "parse",
        "--input",
        str(pdf_path.resolve()),
        "--out-dir",
        str(output_dir.resolve()),
    ]
    if force:
        command.append("--force")
    if not use_vision:
        command.append("--no-vision")
    if ocr_pages:
        command.extend(["--ocr-pages", ",".join(str(int(page)) for page in ocr_pages if int(page) > 0)])

    total_pages = _pdf_page_count(pdf_path)
    sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    doc_id = sha[:16]
    log_dir = data_dir / doc_id / "logs"
    progress_path = output_dir / ".parse_progress.json"
    env["MANUAL_PROGRESS_PATH"] = str(progress_path.resolve())

    def _write_progress(parsed: int, status: str, **extra: Any) -> None:
        current: dict[str, Any] = {}
        if progress_path.exists():
            try:
                current = json.loads(progress_path.read_text(encoding="utf-8"))
            except Exception:
                current = {}
        current.update({
            "total_pages": total_pages,
            "parsed_pages": parsed,
            "status": status,
            "doc_id": doc_id,
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            **extra,
        })
        progress_path.write_text(json.dumps(current, ensure_ascii=False), encoding="utf-8")

    _write_progress(0, "parsing", phase="starting", message="准备解析手册")

    stop_monitor = threading.Event()

    def _monitor_log() -> None:
        log_file = log_dir / "parse.log"
        last_count = 0
        while not stop_monitor.is_set():
            try:
                if log_file.exists():
                    text = log_file.read_text(encoding="utf-8", errors="ignore")
                    count = len(re.findall(r"Processing page \d+/\d+", text))
                    if count > last_count:
                        last_count = count
                        _write_progress(count, "parsing")
            except Exception:
                pass
            time.sleep(1.5)

    monitor_thread = threading.Thread(target=_monitor_log, daemon=True)
    monitor_thread.start()

    try:
        completed = subprocess.run(
            command,
            cwd=parser_root,
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout_seconds,
        )
        if completed.returncode != 0:
            _write_progress(0, "failed", phase="failed")
            detail = completed.stderr.strip() or completed.stdout.strip()
            raise RuntimeError(f"manual parser failed for {pdf_path.name}: {detail}")
    finally:
        stop_monitor.set()
        monitor_thread.join(timeout=3)

    result = read_manual_outputs(output_dir)
    parsed_count = len(result.chunks)
    report_path = output_dir / "parse_report.json"
    report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    final_total_pages = int(report.get("total_pages") or total_pages or 0)
    final_parsed_pages = int(report.get("parsed_pages") or final_total_pages or parsed_count)
    image_pages = report.get("image_pages", report.get("low_quality_pages", []))
    final_status = str(report.get("status") or "parsed")
    progress_status = "partial" if final_status == "partial" else "done"
    _write_progress(
        final_parsed_pages,
        progress_status,
        phase=progress_status,
        message="手册解析部分完成" if progress_status == "partial" else "手册解析完成",
        total_pages=final_total_pages,
        low_quality_pages=report.get("low_quality_pages", []),
        image_pages=image_pages,
        page_ocr_pages=report.get("page_ocr_pages", []),
        page_ocr_skipped_pages=report.get("page_ocr_skipped_pages", []),
        warnings=report.get("warnings", []),
    )
    html_path = _generate_manual_html(output_dir, pdf_path.name, result)
    return ManualParseResult(
        output_dir=result.output_dir,
        chunks=result.chunks,
        summary=result.summary,
        html_path=html_path,
    )


def read_manual_outputs(output_dir: Path) -> ManualParseResult:
    chunks: list[dict[str, Any]] = []
    chunks_path = output_dir / "chunks.jsonl"
    if chunks_path.exists():
        for index, line in enumerate(chunks_path.read_text(encoding="utf-8", errors="ignore").splitlines()):
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = str(raw.get("text", "")).strip()
            if not text:
                continue
            chunks.append(
                {
                    "id": raw.get("chunk_id") or f"manual:chunk:{index}",
                    "page": raw.get("page_start"),
                    "title": raw.get("section_title") or _title_from_text(text),
                    "text": text,
                    "chunk_type": raw.get("chunk_type", "text"),
                    "metadata": raw.get("metadata", {}),
                }
            )

    summary_path = output_dir / "manual_parse_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
    return ManualParseResult(output_dir=output_dir, chunks=tuple(chunks), summary=summary)


def local_parser_root() -> Path:
    return Path(__file__).resolve().parents[1] / "local-ai-pdf-parser"


def manual_parser_python() -> Path:
    repo_root = Path(__file__).resolve().parents[1]
    root_venv_python = repo_root / ".venv" / "bin" / "python"
    if root_venv_python.exists():
        return root_venv_python
    return Path(sys.executable)


def _title_from_text(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line:
            return line[:120]
    return ""


def _generate_manual_html(output_dir: Path, filename: str, result: ManualParseResult) -> str:
    md_path = output_dir / "document.md"
    html_path = output_dir / "document.html"

    if md_path.exists():
        md_text = md_path.read_text(encoding="utf-8", errors="ignore")
        body_html = _md_to_html(md_text)
    else:
        body_parts = []
        for chunk in result.chunks:
            title = chunk.get("title", "")
            text = chunk.get("text", "")
            page = chunk.get("page", "")
            header = f"## {_html.escape(title)}" if title else ""
            page_label = f'<em class="page-label">页 {page}</em>' if page else ""
            body_parts.append(f'<section class="chunk">{page_label}{header}<pre>{_html.escape(text)}</pre></section>')
        body_html = "\n".join(body_parts) if body_parts else "<p>(无内容)</p>"

    stats = result.summary.get("result", {}) or result.summary
    total = stats.get("total_pages", len(result.chunks))
    figures = stats.get("figures", 0)

    page_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_html.escape(filename)} - 解析手册</title>
<style>
  :root {{ color-scheme: light dark; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
    max-width: 960px; margin: 0 auto; padding: 24px;
    line-height: 1.7; color: #1d1d1f;
  }}
  @media (prefers-color-scheme: dark) {{
    body {{ background: #0d0d0f; color: #f5f5f7; }}
  }}
  h1 {{ font-size: 1.4em; border-bottom: 2px solid #e5e5ea; padding-bottom: 8px; }}
  h2 {{ font-size: 1.2em; margin-top: 28px; }}
  h3 {{ font-size: 1.05em; margin-top: 20px; color: #6e6e73; }}
  pre {{ background: #f5f5f7; padding: 16px; border-radius: 8px; overflow-x: auto; font-size: 13px; line-height: 1.5; }}
  @media (prefers-color-scheme: dark) {{ pre {{ background: #1c1c1e; }} }}
  table {{ border-collapse: collapse; width: 100%; margin: 12px 0; }}
  th, td {{ border: 1px solid #e5e5ea; padding: 8px 12px; text-align: left; font-size: 13px; }}
  th {{ background: #f9fafb; font-weight: 600; }}
  .chunk {{ margin-bottom: 24px; padding: 12px 16px; border-left: 3px solid #0071e3; background: #fafbfc; border-radius: 0 8px 8px 0; }}
  .page-label {{ font-size: 12px; color: #86868b; display: block; margin-bottom: 4px; }}
  .stats {{ font-size: 13px; color: #86868b; margin-bottom: 20px; }}
  @media (prefers-color-scheme: dark) {{
    h1 {{ border-color: #2c2c2e; }}
    h3 {{ color: #c7c7cc; }}
    th, td {{ border-color: #3a3a3c; }}
    th {{ background: #1c1c1e; }}
    .chunk {{ background: #171719; }}
  }}
</style>
</head>
<body>
<h1>{_html.escape(filename)}</h1>
<p class="stats">总页数: {total} &middot; 图表: {figures} &middot; 文本块: {len(result.chunks)}</p>
{body_html}
</body>
</html>"""

    html_path.write_text(page_html, encoding="utf-8")
    return str(html_path)


def _md_to_html(md: str) -> str:
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    in_code = False
    in_table = False
    table_rows: list[str] = []
    list_tag = ""
    list_items: list[str] = []

    def flush_table() -> None:
        nonlocal table_rows, in_table
        if not table_rows:
            return
        parsed_rows = [_split_md_table_row(row) for row in table_rows if not _is_table_separator(row)]
        parsed_rows = [row for row in parsed_rows if row and any(cell.strip() for cell in row)]
        if parsed_rows:
            width = max(len(row) for row in parsed_rows)
            out.append("<table>")
            for ri, row in enumerate(parsed_rows):
                tag = "th" if ri == 0 else "td"
                padded = row + [""] * (width - len(row))
                cells = "".join(f"<{tag}>{_html.escape(c.strip())}</{tag}>" for c in padded)
                out.append(f"<tr>{cells}</tr>")
            out.append("</table>")
        table_rows.clear()
        in_table = False

    def flush_list() -> None:
        nonlocal list_tag, list_items
        if not list_tag or not list_items:
            return
        out.append(f"<{list_tag}>")
        for item in list_items:
            out.append(f"<li>{_html.escape(item)}</li>")
        out.append(f"</{list_tag}>")
        list_tag = ""
        list_items = []

    def _split_md_table_row(row: str) -> list[str]:
        text = row.strip()
        if text.startswith("|"):
            text = text[1:]
        if text.endswith("|"):
            text = text[:-1]
        cells: list[str] = []
        buf: list[str] = []
        escaped = False
        for char in text:
            if escaped:
                buf.append(char)
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == "|":
                cells.append("".join(buf).strip())
                buf = []
            else:
                buf.append(char)
        if escaped:
            buf.append("\\")
        cells.append("".join(buf).strip())
        return cells

    def _is_table_separator(row: str) -> bool:
        cells = _split_md_table_row(row)
        return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell.strip()) for cell in cells if cell.strip())

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            if in_code:
                out.append("")
            elif in_table:
                flush_table()
            else:
                flush_list()
            i += 1
            continue

        if stripped.startswith("```"):
            if in_code:
                out.append("</code></pre>")
                in_code = False
            else:
                flush_table()
                flush_list()
                lang = stripped[3:].strip()
                out.append(f'<pre><code class="language-{_html.escape(lang)}">')
                in_code = True
            i += 1
            continue

        if in_code:
            out.append(_html.escape(line))
            i += 1
            continue

        if stripped.startswith("#"):
            flush_table()
            flush_list()
            level = len(stripped) - len(stripped.lstrip("#"))
            text = stripped[level:].strip()
            level = min(max(level, 1), 6)
            out.append(f"<h{level}>{_html.escape(text)}</h{level}>")
            i += 1
            continue

        if re.match(r"^\|.+\|$", stripped):
            flush_list()
            if _is_table_separator(stripped):
                i += 1
                continue
            if not in_table:
                flush_table()
                in_table = True
            table_rows.append(stripped)
            i += 1
            continue

        if stripped.startswith("- ") or stripped.startswith("* "):
            flush_table()
            if list_tag != "ul":
                flush_list()
                list_tag = "ul"
            text = stripped[2:].strip()
            list_items.append(text)
            i += 1
            continue

        if re.match(r"^\d+\.\s", stripped):
            flush_table()
            if list_tag != "ol":
                flush_list()
                list_tag = "ol"
            text = re.sub(r"^\d+\.\s", "", stripped)
            list_items.append(text)
            i += 1
            continue

        flush_table()
        flush_list()
        out.append(f"<p>{_html.escape(stripped)}</p>")
        i += 1

    if in_code:
        out.append("</code></pre>")
    if in_table:
        flush_table()
    flush_list()

    return "\n".join(out)
