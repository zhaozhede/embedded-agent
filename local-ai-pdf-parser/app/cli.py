from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path

from app.database import get_db, init_db
from app.parser.markdown_writer import MarkdownWriter
from app.parser.pipeline import ParsePipeline
from app.utils.hashing import sha256_file
from app.utils.paths import ensure_doc_dirs, get_outputs_dir, get_source_pdf


def parse_pdf(
    input_pdf: Path,
    out_dir: Path,
    force: bool,
    use_vision: bool,
    markdown_mode: str,
    ocr_pages: set[int] | None = None,
) -> dict[str, object]:
    if not input_pdf.exists():
        raise FileNotFoundError(input_pdf)
    if input_pdf.suffix.lower() != ".pdf":
        raise ValueError(f"only PDF files are supported: {input_pdf}")

    init_db()
    sha = sha256_file(input_pdf)
    doc_id = sha[:16]
    ensure_doc_dirs(doc_id)
    source_path = get_source_pdf(doc_id)
    source_path.parent.mkdir(parents=True, exist_ok=True)
    if force or not source_path.exists() or sha256_file(source_path) != sha:
        shutil.copy2(input_pdf, source_path)

    now = datetime.now().isoformat()
    conn = get_db()
    existing = conn.execute("SELECT doc_id FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
    if existing:
        conn.execute(
            "UPDATE documents SET filename = ?, sha256 = ?, size_bytes = ?, status = ?, updated_at = ?, source_path = ? WHERE doc_id = ?",
            (input_pdf.name, sha, source_path.stat().st_size, "uploaded", now, str(source_path), doc_id),
        )
    else:
        conn.execute(
            "INSERT INTO documents (doc_id, filename, sha256, size_bytes, page_count, status, created_at, updated_at, source_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (doc_id, input_pdf.name, sha, source_path.stat().st_size, None, "uploaded", now, now, str(source_path)),
        )
    conn.commit()
    conn.close()

    pipeline = ParsePipeline(doc_id)
    pipeline.md_writer = MarkdownWriter(markdown_mode)
    result = pipeline.run(force=force, use_vision=use_vision, ocr_pages=ocr_pages)

    out_dir.mkdir(parents=True, exist_ok=True)
    outputs_dir = get_outputs_dir(doc_id)
    copied: dict[str, str] = {}
    for path in sorted(outputs_dir.glob("*")):
        if path.is_file():
            target = out_dir / path.name
            shutil.copy2(path, target)
            copied[path.name] = str(target)

    summary = {
        "doc_id": doc_id,
        "source_pdf": str(input_pdf),
        "sha256": sha,
        "result": result,
        "outputs": copied,
    }
    (out_dir / "manual_parse_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(prog="local-ai-pdf-parser")
    subparsers = parser.add_subparsers(dest="command", required=True)
    parse_cmd = subparsers.add_parser("parse", help="parse a technical manual PDF into AI-readable outputs")
    parse_cmd.add_argument("--input", required=True, help="input PDF path")
    parse_cmd.add_argument("--out-dir", required=True, help="directory for copied outputs")
    parse_cmd.add_argument("--force", action="store_true")
    parse_cmd.add_argument("--no-vision", action="store_true")
    parse_cmd.add_argument(
        "--ocr-pages",
        default="",
        help="逗号分隔的 1-based 页码；用于 manual_search 发现残缺页后的按需 OCR 修复",
    )
    parse_cmd.add_argument("--markdown-mode", default="hybrid", choices=("semantic", "faithful", "hybrid"))
    args = parser.parse_args()

    if args.command == "parse":
        parse_pdf(
            input_pdf=Path(args.input).resolve(),
            out_dir=Path(args.out_dir).resolve(),
            force=args.force,
            use_vision=not args.no_vision,
            markdown_mode=args.markdown_mode,
            ocr_pages=_parse_pages(args.ocr_pages),
        )
        return 0
    return 1


def _parse_pages(raw: str) -> set[int]:
    pages: set[int] = set()
    for part in str(raw or "").split(","):
        item = part.strip()
        if not item:
            continue
        pages.add(int(item))
    return pages


if __name__ == "__main__":
    raise SystemExit(main())
