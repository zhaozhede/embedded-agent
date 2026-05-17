import json
import hashlib
import os
import re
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
        raw_progress_path = os.environ.get("MANUAL_PROGRESS_PATH", "").strip()
        self.progress_path = Path(raw_progress_path) if raw_progress_path else None

    def run(
        self,
        force: bool = False,
        use_vision: bool = True,
        ocr_pages: set[int] | None = None,
    ):
        pdf_path = get_source_pdf(self.doc_id)
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {pdf_path}")
        ocr_pages = {int(page) for page in (ocr_pages or set()) if int(page) > 0}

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
        page_ocr_pages = []
        page_ocr_skipped_pages = []
        low_quality_pages = []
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
            page_number = page_no + 1
            self.logger.info(f"Processing page {page_number}/{page_count}")
            self._write_progress(
                status="parsing",
                phase="page",
                parsed_pages=page_number,
                total_pages=page_count,
                current_page=page_number,
                message=f"正在解析第 {page_number}/{page_count} 页",
                low_quality_pages=sorted(set(low_quality_pages)),
                page_ocr_pages=sorted(set(page_ocr_pages)),
                page_ocr_skipped_pages=sorted(set(page_ocr_skipped_pages)),
                image_pages=sorted(set(low_quality_pages)),
            )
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
            needs_page_ocr = bool(cls.get("needs_page_ocr"))
            forced_page_ocr = page_number in ocr_pages
            page_ocr_reason = str(cls.get("ocr_reason") or "")
            if needs_page_ocr:
                low_quality_pages.append(page_number)
                self._write_progress(
                    status="parsing",
                    phase="low_quality_page",
                    parsed_pages=page_number,
                    total_pages=page_count,
                    current_page=page_number,
                    message=f"第 {page_number} 页包含图片，正在准备识别图片中的文字",
                    low_quality_pages=sorted(set(low_quality_pages)),
                    image_pages=sorted(set(low_quality_pages)),
                    page_ocr_pages=sorted(set(page_ocr_pages)),
                    page_ocr_skipped_pages=sorted(set(page_ocr_skipped_pages)),
                )

            # Update current section from TOC
            if page_number in section_map:
                current_section = section_map[page_number]

            text_blocks = self.extractor.extract_blocks(raw_text, exclude_line_ranges=excluded_ranges)
            original_text_blocks = [dict(block) for block in text_blocks]

            page_img_path = get_page_images_dir(self.doc_id) / f"page_{page_number:03d}.png"
            if not page_img_path.exists() or force:
                page_bytes = analyzer.render_page(page_no, dpi=150)
                page_img_path.write_bytes(page_bytes)

            page_json_path = get_pages_dir(self.doc_id) / f"page_{page_number:03d}.json"
            page_warnings: list[str] = []
            page_ocr_result: dict[str, Any] = {}
            ocr_attempted = False
            if use_vision and (needs_page_ocr or forced_page_ocr):
                page_ocr_result = self._existing_page_ocr_result(page_json_path) if not force else {}
                if not page_ocr_result:
                    ocr_attempted = True
                    self.logger.info(f"Running page OCR for page {page_number}: {page_ocr_reason or 'explicit request'}")
                    self._write_progress(
                        status="parsing",
                        phase="page_ocr",
                        parsed_pages=page_number,
                        total_pages=page_count,
                        current_page=page_number,
                        message=f"正在对第 {page_number} 页执行页面 OCR",
                        low_quality_pages=sorted(set(low_quality_pages)),
                        image_pages=sorted(set(low_quality_pages)),
                        page_ocr_pages=sorted(set(page_ocr_pages)),
                        page_ocr_skipped_pages=sorted(set(page_ocr_skipped_pages)),
                    )
                    context = {
                        "doc_title": doc_meta["document"]["title"],
                        "page": page_number,
                        "section": current_section,
                        "reason": page_ocr_reason or "manual_search 按需补 OCR",
                        "text_layer_excerpt": raw_text[:1200],
                    }
                    page_ocr_result = self.provider.parse_page_text(str(page_img_path), context)

                ocr_text = self._page_ocr_text(page_ocr_result)
                if ocr_text:
                    text_blocks = [
                        {
                            "id": f"page_ocr_{page_number:03d}",
                            "start_line": 0,
                            "end_line": len(ocr_text.splitlines()),
                            "text": ocr_text,
                            "source": "page_ocr",
                        }
                    ]
                    page_ocr_pages.append(page_number)
                    self._write_progress(
                        status="parsing",
                        phase="page_ocr_done",
                        parsed_pages=page_number,
                        total_pages=page_count,
                        current_page=page_number,
                        message=f"第 {page_number} 页 OCR 已写入缓存",
                        low_quality_pages=sorted(set(low_quality_pages)),
                        image_pages=sorted(set(low_quality_pages)),
                        page_ocr_pages=sorted(set(page_ocr_pages)),
                        page_ocr_skipped_pages=sorted(set(page_ocr_skipped_pages)),
                    )
                elif page_ocr_result:
                    status = str(page_ocr_result.get("status", "unknown"))
                    message = str(page_ocr_result.get("error") or "页面 OCR 未产生可用正文")
                    page_ocr_skipped_pages.append(page_number)
                    page_warnings.append(f"页面 OCR 未完成：{status}，{message}")
                    if ocr_attempted:
                        warnings.append(f"第 {page_number} 页页面 OCR 未完成：{status}，{message}")
                    self._write_progress(
                        status="parsing",
                        phase="page_ocr_skipped",
                        parsed_pages=page_number,
                        total_pages=page_count,
                        current_page=page_number,
                        message=f"第 {page_number} 页 OCR 未完成：{status}",
                        low_quality_pages=sorted(set(low_quality_pages)),
                        image_pages=sorted(set(low_quality_pages)),
                        page_ocr_pages=sorted(set(page_ocr_pages)),
                        page_ocr_skipped_pages=sorted(set(page_ocr_skipped_pages)),
                        warnings=warnings[-5:],
                    )

            # Detect figures and captions
            captions = self.detector.detect_figure_captions(raw_text)
            figures_on_page = []
            for idx, cap in enumerate(captions):
                fig_id = f"{self.doc_id}_figure_{page_number:03d}_{idx+1:03d}"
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
                    "page_no": page_number,
                    "caption": cap["caption"],
                    "image_path": str(img_path),
                    "json_path": str(get_figure_json_dir(self.doc_id) / f"{fig_id}.json"),
                })
                db_conn.execute(
                    "INSERT INTO figures (figure_id, doc_id, page_no, figure_type, image_path, json_path, confidence, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (fig_id, self.doc_id, page_number, None, str(img_path), str(get_figure_json_dir(self.doc_id) / f"{fig_id}.json"), None, "parsed"),
                )

            # Vision parsing for figures
            for fig in figures_on_page:
                context = {
                    "doc_title": doc_meta["document"]["title"],
                    "page": page_number,
                    "section": "",
                    "nearby_text_before": "",
                    "nearby_text_after": "",
                    "caption": fig["caption"],
                    "image_path": fig["image_path"],
                }
                fig_json_path = get_figure_json_dir(self.doc_id) / f"{fig['figure_id']}.json"
                if not fig_json_path.exists() or force:
                    if needs_vision and use_vision:
                        vision_pages.append(page_number)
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
                    (figure_type, confidence, status, fig["figure_id"]),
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
                "page": page_number,
                "page_label": f"{page_number}/{page_count}",
                "section": {
                    "id": "",
                    "title": current_section.get("title", ""),
                    "path": current_section.get("path", []),
                    "level": current_section.get("level", 0),
                },
                "page_type": page_type,
                "needs_vision": needs_vision,
                "needs_page_ocr": needs_page_ocr,
                "page_ocr_reason": page_ocr_reason,
                "page_ocr_result": page_ocr_result,
                "raw_line_count": raw_line_count,
                "text_blocks": text_blocks,
                "text_layer_blocks": original_text_blocks if page_ocr_result else [],
                "styled_blocks": styled_blocks,
                "heading_candidates": heading_candidates,
                "tables": tables,
                "code_blocks": code_blocks,
                "figures": figures_on_page,
                "markdown": "\n".join(md_lines),
                "warnings": page_warnings,
                "needs_review": bool(page_warnings),
            }

            page_json_path.write_text(json.dumps(page_data, ensure_ascii=False, indent=2), encoding="utf-8")
            all_pages.append(page_data)

            db_conn.execute(
                "INSERT INTO pages (doc_id, page_no, page_type, needs_vision, status, json_path, warning_count) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (self.doc_id, page_number, page_type, 1 if needs_vision else 0, "parsed", str(page_json_path), len(page_data.get("warnings", []))),
            )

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
                "page_ocr_pages": len(set(page_ocr_pages)),
                "low_quality_pages": len(set(low_quality_pages)),
                "image_pages": len(set(low_quality_pages)),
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
            page_ocr_pages=list(set(page_ocr_pages)),
            page_ocr_skipped_pages=list(set(page_ocr_skipped_pages)),
            low_quality_pages=list(set(low_quality_pages)),
            warnings=warnings,
            cleanup=cleanup,
        )
        (get_outputs_dir(self.doc_id) / "parse_report.json").write_text(
            json.dumps(parse_report, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        final_progress_status = parse_report.get("status") or "parsed"
        progress_status = "partial" if final_progress_status == "partial" else "done"
        progress_message = "手册解析部分完成" if progress_status == "partial" else "手册解析完成"
        self.logger.info("Pipeline completed")
        self._write_progress(
            status=progress_status,
            phase=progress_status,
            parsed_pages=len(all_pages),
            total_pages=page_count,
            message=progress_message,
            low_quality_pages=sorted(set(low_quality_pages)),
            image_pages=sorted(set(low_quality_pages)),
            page_ocr_pages=sorted(set(page_ocr_pages)),
            page_ocr_skipped_pages=sorted(set(page_ocr_skipped_pages)),
            warnings=warnings,
        )
        return {
            "total_pages": page_count,
            "parsed_pages": len(all_pages),
            "vision_pages": len(vision_pages),
            "page_ocr_pages": len(set(page_ocr_pages)),
            "figures": len(all_figures),
        }

    def _write_progress(self, **payload: Any) -> None:
        if not self.progress_path:
            return
        try:
            current: dict[str, Any] = {}
            if self.progress_path.exists():
                current = json.loads(self.progress_path.read_text(encoding="utf-8"))
            current.update(payload)
            current["doc_id"] = self.doc_id
            current["updated_at"] = datetime.now().isoformat()
            self.progress_path.parent.mkdir(parents=True, exist_ok=True)
            self.progress_path.write_text(json.dumps(current, ensure_ascii=False), encoding="utf-8")
        except Exception:
            return

    def _existing_page_ocr_result(self, page_json_path: Path) -> dict[str, Any]:
        if not page_json_path.exists():
            return {}
        try:
            page_data = json.loads(page_json_path.read_text(encoding="utf-8"))
        except Exception:
            return {}
        result = page_data.get("page_ocr_result")
        if not isinstance(result, dict):
            return {}
        if result.get("status") != "parsed":
            return {}
        expected_version = getattr(self.provider, "PAGE_OCR_PROMPT_VERSION", "")
        if expected_version and result.get("prompt_version") != expected_version:
            return {}
        return result

    def _page_ocr_text(self, result: dict[str, Any]) -> str:
        if not result or str(result.get("status")) != "parsed":
            return ""
        text = str(result.get("text_markdown") or "").strip()
        if text:
            return self._clean_page_ocr_text(text)
        visible = result.get("raw_visible_text")
        if isinstance(visible, list):
            return self._clean_page_ocr_text("\n".join(str(item).strip() for item in visible if str(item).strip()))
        return ""

    @staticmethod
    def _clean_page_ocr_text(text: str) -> str:
        cleaned_lines: list[str] = []
        for raw_line in str(text or "").replace("\r\n", "\n").replace("\r", "\n").splitlines():
            line = raw_line.strip()
            if not line:
                if cleaned_lines and cleaned_lines[-1] != "":
                    cleaned_lines.append("")
                continue
            if ParsePipeline._is_ocr_marginalia_line(line):
                continue
            cleaned_lines.append(line)
        while cleaned_lines and cleaned_lines[0] == "":
            cleaned_lines.pop(0)
        while cleaned_lines and cleaned_lines[-1] == "":
            cleaned_lines.pop()
        return "\n".join(cleaned_lines)

    @staticmethod
    def _is_ocr_marginalia_line(line: str) -> bool:
        normalized = re.sub(r"\s+", "", line).lower()
        if not normalized:
            return True
        marginalia_patterns = (
            r"^esp8266wifi模块$",
            r"^esp8266wi-fi模块$",
            r"^超低功耗的uart-?wi-?fi模块soc模组$",
            r"^www\.[a-z0-9.-]+\.[a-z]{2,}$",
            r"^\d{1,4}$",
            r"^第\d{1,4}页$",
            r"^page\d{1,4}$",
        )
        return any(re.fullmatch(pattern, normalized) for pattern in marginalia_patterns)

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
        page_ocr_pages: list[int] | None = None,
        page_ocr_skipped_pages: list[int] | None = None,
        low_quality_pages: list[int] | None = None,
        warnings: list[str],
        cleanup: Dict[str, Any],
    ) -> Dict[str, Any]:
        page_ocr_pages = sorted(set(page_ocr_pages or []))
        page_ocr_skipped_pages = sorted(set(page_ocr_skipped_pages or []))
        low_quality_pages = sorted(set(low_quality_pages or []))
        figure_vision_pages = sorted(set(vision_pages))
        vision_used_pages = sorted(set([*figure_vision_pages, *page_ocr_pages]))
        status = "parsed"
        if failed_pages or parsed_pages < total_pages or warnings:
            status = "partial"
        return {
            "status": status,
            "total_pages": total_pages,
            "parsed_pages": parsed_pages,
            "failed_pages": failed_pages,
            "vision_used_pages": vision_used_pages,
            "figure_vision_pages": figure_vision_pages,
            "page_ocr_pages": page_ocr_pages,
            "page_ocr_skipped_pages": page_ocr_skipped_pages,
            "low_quality_pages": low_quality_pages,
            "image_pages": low_quality_pages,
            "warnings": warnings,
            "cleanup": cleanup,
            "cost": {
                "vision_calls": len(figure_vision_pages) + len(page_ocr_pages),
                "figure_vision_calls": len(figure_vision_pages),
                "page_ocr_calls": len(page_ocr_pages),
                "text_model_calls": 0,
                "estimated_tokens": 0,
            },
            "duration_seconds": 0,
        }
