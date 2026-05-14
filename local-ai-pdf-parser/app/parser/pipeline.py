import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

from app.parser.pdf_analyzer import PDFAnalyzer
from app.parser.text_extractor import TextExtractor
from app.parser.figure_detector import FigureDetector
from app.parser.page_classifier import PageClassifier
from app.parser.merger import Merger
from app.parser.chunker import Chunker
from app.parser.markdown_writer import MarkdownWriter
from app.providers.kimi import KimiProvider
from app.utils.paths import (
    ensure_doc_dirs, get_source_pdf, get_pages_dir, get_page_images_dir,
    get_figure_images_dir, get_figure_json_dir, get_outputs_dir, get_logs_dir,
    get_metadata_dir,
)
from app.utils.logging import get_logger
from app.config import settings
from app.database import get_db

logger = get_logger("pipeline")


class ParsePipeline:
    def __init__(self, doc_id: str):
        self.doc_id = doc_id
        ensure_doc_dirs(doc_id)
        self.log_path = get_logs_dir(doc_id) / "parse.log"
        self.vision_log_path = get_logs_dir(doc_id) / "vision.log"
        self.logger = get_logger(f"pipeline.{doc_id}", self.log_path)
        self.extractor = TextExtractor()
        self.detector = FigureDetector()
        self.classifier = PageClassifier()
        self.merger = Merger()
        self.chunker = Chunker()
        self.md_writer = MarkdownWriter()
        self.provider = KimiProvider()

    def run(self, force: bool = False, use_vision: bool = True):
        pdf_path = get_source_pdf(self.doc_id)
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {pdf_path}")

        analyzer = PDFAnalyzer(pdf_path)
        page_count = analyzer.get_page_count()
        meta = analyzer.get_metadata()
        toc = analyzer.get_toc()

        # Build TOC-based section map: page -> section info
        # toc format: [[level, title, page], ...]
        section_map = {}
        current_sections = []
        for toc_item in toc:
            level, title, toc_page = toc_item[0], toc_item[1], toc_item[2]
            # Adjust level to 0-based for list indexing
            while len(current_sections) < level:
                current_sections.append("")
            current_sections[level - 1] = title
            # Trim deeper levels
            current_sections = current_sections[:level]
            section_map[toc_page] = {
                "id": "",
                "title": title,
                "path": list(current_sections),
                "level": level,
            }

        # Save metadata
        doc_meta = {
            "doc_id": self.doc_id,
            "source_file": {
                "filename": pdf_path.name,
                "sha256": "",
                "size_bytes": pdf_path.stat().st_size,
                "page_count": page_count,
            },
            "document": {
                "title": meta.get("title", pdf_path.stem),
                "version": "",
                "vendor": "",
                "language": "zh-CN",
            },
        }
        (get_metadata_dir(self.doc_id) / "document_meta.json").write_text(
            json.dumps(doc_meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        all_pages = []
        all_figures = []
        vision_pages = []
        warnings = []
        cleanup = {
            "removed_repeated_marginalia_lines": 0,
        }

        db_conn = get_db()
        db_conn.execute("DELETE FROM pages WHERE doc_id = ?", (self.doc_id,))
        db_conn.execute("DELETE FROM figures WHERE doc_id = ?", (self.doc_id,))
        db_conn.commit()

        # Track current section across pages
        current_section = {"id": "", "title": "", "path": [], "level": 0}

        for page_no in range(page_count):
            self.logger.info(f"Processing page {page_no + 1}/{page_count}")
            raw_text = analyzer.get_page_text(page_no)
            raw_line_count = len(raw_text.splitlines())
            styled_blocks = analyzer.get_page_text_with_style(page_no)
            images = analyzer.get_page_images(page_no)
            code_blocks = self.extractor.detect_code_blocks(raw_text)
            tables = self.extractor.detect_tables(raw_text)
            excluded_ranges = [
                (int(block["start_line"]), int(block["end_line"]))
                for block in [*code_blocks, *tables]
                if "start_line" in block and "end_line" in block
            ]

            cls = self.classifier.classify(raw_text, len(images), len(tables))
            page_type = cls["page_type"]
            needs_vision = cls["needs_vision"] and use_vision

            # Update current section from TOC
            if (page_no + 1) in section_map:
                current_section = section_map[page_no + 1]

            text_blocks = self.extractor.extract_blocks(raw_text, exclude_line_ranges=excluded_ranges)

            # Detect figures and captions
            captions = self.detector.detect_figure_captions(raw_text)
            figures_on_page = []
            for idx, cap in enumerate(captions):
                fig_id = f"{self.doc_id}_figure_{page_no+1:03d}_{idx+1:03d}"
                img_path = get_figure_images_dir(self.doc_id) / f"{fig_id}.png"
                # Render page and save figure image (simplified: save whole page for now)
                if not img_path.exists() or force:
                    page_bytes = analyzer.render_page(page_no, dpi=200)
                    img_path.write_bytes(page_bytes)
                figures_on_page.append({
                    "figure_id": fig_id,
                    "caption": cap["caption"],
                    "image_path": f"figures/images/{fig_id}.png",
                    "json_path": f"figures/json/{fig_id}.json",
                })
                all_figures.append({
                    "figure_id": fig_id,
                    "doc_id": self.doc_id,
                    "page_no": page_no + 1,
                    "caption": cap["caption"],
                    "image_path": str(img_path),
                    "json_path": str(get_figure_json_dir(self.doc_id) / f"{fig_id}.json"),
                })
                db_conn.execute(
                    "INSERT INTO figures (figure_id, doc_id, page_no, figure_type, image_path, json_path, confidence, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (fig_id, self.doc_id, page_no + 1, None, str(img_path), str(get_figure_json_dir(self.doc_id) / f"{fig_id}.json"), None, "parsed"),
                )

            # Vision parsing for figures
            for fig in figures_on_page:
                context = {
                    "doc_title": doc_meta["document"]["title"],
                    "page": page_no + 1,
                    "section": "",
                    "nearby_text_before": "",
                    "nearby_text_after": "",
                    "caption": fig["caption"],
                    "image_path": fig["image_path"],
                }
                fig_json_path = get_figure_json_dir(self.doc_id) / f"{fig['figure_id']}.json"
                if not fig_json_path.exists() or force:
                    if needs_vision and use_vision:
                        vision_pages.append(page_no + 1)
                        result = self.provider.parse_figure(str(get_figure_images_dir(self.doc_id) / f"{fig['figure_id']}.png"), context)
                    else:
                        result = {
                            "figure_id": fig["figure_id"],
                            "figure_type": "other",
                            "title": fig["caption"],
                            "status": "vision_skipped" if needs_vision else "parsed",
                            "semantic_description": "",
                        }
                    fig_json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
                else:
                    result = json.loads(fig_json_path.read_text(encoding="utf-8"))
                fig["vision_result"] = result
                # Update figure record with vision result
                figure_type = result.get("figure_type")
                confidence = result.get("confidence")
                status = result.get("status", "parsed")
                db_conn.execute(
                    "UPDATE figures SET figure_type = ?, confidence = ?, status = ? WHERE figure_id = ?",
                    (figure_type, confidence, status, fig_id),
                )

            # Build page markdown
            md_lines = []
            for tb in text_blocks:
                md_lines.append(tb["text"])
                md_lines.append("")
            for t in tables:
                md_lines.append("| " + " | ".join(t["rows"][0]) + " |")
                md_lines.append("| " + " | ".join(["---"] * len(t["rows"][0])) + " |")
                for row in t["rows"][1:]:
                    md_lines.append("| " + " | ".join(row) + " |")
                md_lines.append("")
            for c in code_blocks:
                md_lines.append(f"```c\n{c['text']}\n```")
                md_lines.append("")
            for f in figures_on_page:
                md_lines.append(f"#### {f['caption']}")
                md_lines.append("")

            # Detect heading candidates from styled blocks (font size + bold)
            heading_candidates = []
            if styled_blocks:
                sizes = [b["size"] for b in styled_blocks if b["size"] > 0]
                if sizes:
                    avg_size = sum(sizes) / len(sizes)
                    for blk in styled_blocks:
                        # Heading heuristic: significantly larger than average or bold short text
                        if blk["size"] > avg_size * 1.3 or (blk["is_bold"] and len(blk["text"]) < 80 and blk["size"] >= avg_size * 1.1):
                            heading_candidates.append({
                                "text": blk["text"],
                                "size": blk["size"],
                                "is_bold": blk["is_bold"],
                                "bbox": blk["bbox"],
                            })

            page_data = {
                "doc_id": self.doc_id,
                "page": page_no + 1,
                "page_label": f"{page_no + 1}/{page_count}",
                "section": {
                    "id": "",
                    "title": current_section.get("title", ""),
                    "path": current_section.get("path", []),
                    "level": current_section.get("level", 0),
                },
                "page_type": page_type,
                "needs_vision": needs_vision,
                "raw_line_count": raw_line_count,
                "text_blocks": text_blocks,
                "styled_blocks": styled_blocks,
                "heading_candidates": heading_candidates,
                "tables": tables,
                "code_blocks": code_blocks,
                "figures": figures_on_page,
                "markdown": "\n".join(md_lines),
                "warnings": [],
                "needs_review": False,
            }

            page_json_path = get_pages_dir(self.doc_id) / f"page_{page_no+1:03d}.json"
            page_json_path.write_text(json.dumps(page_data, ensure_ascii=False, indent=2), encoding="utf-8")
            all_pages.append(page_data)

            db_conn.execute(
                "INSERT INTO pages (doc_id, page_no, page_type, needs_vision, status, json_path, warning_count) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (self.doc_id, page_no + 1, page_type, 1 if needs_vision else 0, "parsed", str(page_json_path), len(page_data.get("warnings", []))),
            )

            # Save page image
            page_img_path = get_page_images_dir(self.doc_id) / f"page_{page_no+1:03d}.png"
            if not page_img_path.exists() or force:
                page_bytes = analyzer.render_page(page_no, dpi=150)
                page_img_path.write_bytes(page_bytes)

        analyzer.close()
        db_conn.commit()
        db_conn.close()

        removed_marginalia = self.extractor.remove_repeated_marginalia(all_pages)
        if removed_marginalia:
            cleanup["removed_repeated_marginalia_lines"] = removed_marginalia
            for page in all_pages:
                page["markdown"] = self._build_page_markdown(page)
                page_json_path = get_pages_dir(self.doc_id) / f"page_{page['page']:03d}.json"
                page_json_path.write_text(json.dumps(page, ensure_ascii=False, indent=2), encoding="utf-8")

        # Generate outputs
        document_json = self.merger.merge_document(doc_meta, all_pages, all_figures)
        document_json["warnings"] = warnings
        (get_outputs_dir(self.doc_id) / "document.json").write_text(
            json.dumps(document_json, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        semantic_md, pdf_like_md = self.md_writer.write(doc_meta, all_pages)
        if semantic_md:
            (get_outputs_dir(self.doc_id) / "document.md").write_text(semantic_md, encoding="utf-8")
        if pdf_like_md:
            (get_outputs_dir(self.doc_id) / "document.pdf_like.md").write_text(pdf_like_md, encoding="utf-8")

        chunks = self.chunker.chunk_document(self.doc_id, doc_meta["source_file"]["filename"], all_pages)
        self.chunker.write_jsonl(chunks, str(get_outputs_dir(self.doc_id) / "chunks.jsonl"))

        # Manifest
        manifest = {
            "doc_id": self.doc_id,
            "created_at": datetime.now().isoformat(),
            "parser_version": "1.1.0",
            "source": doc_meta["source_file"],
            "outputs": {
                "markdown": "outputs/document.md",
                "pdf_like_markdown": "outputs/document.pdf_like.md",
                "json": "outputs/document.json",
                "chunks": "outputs/chunks.jsonl",
                "report": "outputs/parse_report.json",
            },
            "stats": {
                "total_pages": page_count,
                "text_pages": sum(1 for p in all_pages if p["page_type"] == "text"),
                "mixed_pages": sum(1 for p in all_pages if p["page_type"] == "mixed"),
                "diagram_pages": sum(1 for p in all_pages if p["page_type"] == "diagram"),
                "scanned_pages": sum(1 for p in all_pages if p["page_type"] == "scanned"),
                "blank_pages": sum(1 for p in all_pages if p["page_type"] == "blank"),
                "figures": len(all_figures),
                "tables": sum(len(p["tables"]) for p in all_pages),
                "code_blocks": sum(len(p["code_blocks"]) for p in all_pages),
            },
        }
        (get_outputs_dir(self.doc_id) / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        # Parse report
        parse_report = self._parse_report(
            total_pages=page_count,
            parsed_pages=len(all_pages),
            failed_pages=[],
            vision_pages=list(set(vision_pages)),
            warnings=warnings,
            cleanup=cleanup,
        )
        (get_outputs_dir(self.doc_id) / "parse_report.json").write_text(
            json.dumps(parse_report, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        self.logger.info("Pipeline completed")
        return {
            "total_pages": page_count,
            "parsed_pages": len(all_pages),
            "vision_pages": len(vision_pages),
            "figures": len(all_figures),
        }

    def _build_page_markdown(self, page: Dict[str, Any]) -> str:
        md_lines = []
        for tb in page.get("text_blocks", []):
            md_lines.append(tb["text"])
            md_lines.append("")
        for t in page.get("tables", []):
            rows = t.get("rows", [])
            if not rows:
                continue
            md_lines.append("| " + " | ".join(rows[0]) + " |")
            md_lines.append("| " + " | ".join(["---"] * len(rows[0])) + " |")
            for row in rows[1:]:
                md_lines.append("| " + " | ".join(row) + " |")
            md_lines.append("")
        for c in page.get("code_blocks", []):
            md_lines.append(f"```c\n{c.get('text', '')}\n```")
            md_lines.append("")
        for f in page.get("figures", []):
            md_lines.append(f"#### {f.get('caption', '')}")
            md_lines.append("")
        return "\n".join(md_lines)

    @staticmethod
    def _parse_report(
        *,
        total_pages: int,
        parsed_pages: int,
        failed_pages: list[int],
        vision_pages: list[int],
        warnings: list[str],
        cleanup: Dict[str, Any],
    ) -> Dict[str, Any]:
        status = "parsed"
        if failed_pages or parsed_pages < total_pages or warnings:
            status = "partial"
        return {
            "status": status,
            "total_pages": total_pages,
            "parsed_pages": parsed_pages,
            "failed_pages": failed_pages,
            "vision_used_pages": vision_pages,
            "warnings": warnings,
            "cleanup": cleanup,
            "cost": {
                "vision_calls": len(vision_pages),
                "text_model_calls": 0,
                "estimated_tokens": 0,
            },
            "duration_seconds": 0,
        }
