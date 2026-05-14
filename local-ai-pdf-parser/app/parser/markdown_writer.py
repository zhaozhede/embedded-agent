import re
from typing import List, Dict, Any

from app.config import settings


class MarkdownWriter:
    """Generate both semantic Markdown and PDF-like Markdown."""

    def __init__(self, mode: str = None):
        self.mode = (mode or settings.MARKDOWN_MODE).lower()

    def _size_to_heading_level(self, size: float) -> int:
        """Map font size to Markdown heading level below the document title."""
        if size >= 20:
            return 2
        if size >= 14:
            return 3
        if size >= 11:
            return 4
        return 5

    def _is_heading(self, text: str, heading_candidates: List[Dict[str, Any]]) -> tuple[bool, int]:
        """Check if text matches a heading candidate. Returns (is_heading, level)."""
        heading, level, _body = self._heading_from_text(text, heading_candidates)
        return bool(heading), level

    def write_semantic(self, doc_meta: Dict[str, Any], pages: List[Dict[str, Any]]) -> str:
        """Semantic-first Markdown: clean headers, merge broken lines, remove repeated headers/footers."""
        lines: list[str] = []
        seen_headings: set[str] = set()
        title = doc_meta.get("document", {}).get("title", "Document")
        self._append_heading(lines, title, 1, seen_headings)

        for page in pages:
            page_type = page.get("page_type", "")
            if page_type == "blank":
                continue

            section = page.get("section", {})
            if section and section.get("title"):
                self._append_heading(
                    lines,
                    section.get("title", ""),
                    self._section_heading_level(section),
                    seen_headings,
                )

            heading_candidates = page.get("heading_candidates", [])
            for block in page.get("text_blocks", []):
                text = block.get("text", "").strip()
                if not text:
                    continue
                if settings.REMOVE_REPEATED_HEADERS and self._is_likely_header_footer(text, seen_headings):
                    continue

                heading, level, body = self._heading_from_text(text, heading_candidates)
                if heading:
                    self._append_heading(lines, heading, level, seen_headings)
                    self._append_text(lines, body)
                else:
                    self._append_text(lines, text)

            for table in page.get("tables", []):
                self._append_table(lines, table.get("rows", []))

            for code in page.get("code_blocks", []):
                self._append_code(lines, code.get("text", ""))

            for fig in page.get("figures", []):
                self._append_figure(lines, fig, keep_image=False)

        return self._finish(lines)

    def write_pdf_like(self, doc_meta: Dict[str, Any], pages: List[Dict[str, Any]]) -> str:
        """PDF-like Markdown: keep page order, page breaks, figure positions."""
        lines: list[str] = []
        title = doc_meta.get("document", {}).get("title", "Document")
        self._append_heading(lines, title, 1, set())

        for page in pages:
            page_no = page.get("page", 0)
            page_type = page.get("page_type", "")

            if settings.KEEP_PAGE_BREAKS:
                if page_no > 1:
                    self._append_raw_block(lines, "---")
                self._append_raw_block(lines, f"<!-- page: {page_no} -->")

            if page_type == "blank":
                self._append_text(lines, "*(blank page)*")
                continue

            section = page.get("section", {})
            if section and section.get("title"):
                self._append_heading(lines, section.get("title", ""), self._section_heading_level(section))

            heading_candidates = page.get("heading_candidates", [])
            for block in page.get("text_blocks", []):
                text = block.get("text", "").strip()
                if not text:
                    continue
                heading, level, body = self._heading_from_text(text, heading_candidates)
                if heading:
                    self._append_heading(lines, heading, level)
                    self._append_text(lines, body)
                else:
                    self._append_text(lines, text)

            for table in page.get("tables", []):
                self._append_table(lines, table.get("rows", []))

            for code in page.get("code_blocks", []):
                self._append_code(lines, code.get("text", ""))

            for fig in page.get("figures", []):
                self._append_figure(lines, fig, keep_image=settings.KEEP_FIGURE_IMAGES)

            for warning in page.get("warnings", []):
                self._append_raw_block(lines, f"<!-- WARNING: {warning} -->")
            if page.get("needs_review"):
                self._append_raw_block(lines, "<!-- NEEDS_REVIEW: 文本顺序可能混乱，建议人工复核 -->")

        return self._finish(lines)

    def write(self, doc_meta: Dict[str, Any], pages: List[Dict[str, Any]]) -> tuple[str, str]:
        """Return (semantic_md, pdf_like_md) based on mode."""
        if self.mode == "semantic":
            return self.write_semantic(doc_meta, pages), ""
        if self.mode == "faithful":
            return "", self.write_pdf_like(doc_meta, pages)
        return self.write_semantic(doc_meta, pages), self.write_pdf_like(doc_meta, pages)

    def _section_heading_level(self, section: Dict[str, Any]) -> int:
        raw_level = section.get("level")
        try:
            level = int(raw_level)
        except (TypeError, ValueError):
            level = 0
        if level > 0:
            return min(max(level + 1, 2), 5)

        section_id = str(section.get("id", "")).strip()
        parts = [part for part in re.split(r"[.\s/]+", section_id) if part]
        if parts:
            return min(max(len(parts) + 1, 2), 5)
        return 2

    def _heading_from_text(
        self,
        text: str,
        heading_candidates: List[Dict[str, Any]],
    ) -> tuple[str, int, str]:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if not lines:
            return "", 0, ""

        first_key = self._heading_key(lines[0])
        whole_key = self._heading_key(" ".join(lines))
        for cand in heading_candidates:
            cand_text = str(cand.get("text", "")).strip()
            cand_key = self._heading_key(cand_text)
            if not cand_key:
                continue
            level = self._size_to_heading_level(float(cand.get("size") or 0))
            if first_key == cand_key:
                return self._clean_heading(lines[0]), level, "\n".join(lines[1:])
            if whole_key == cand_key:
                return self._clean_heading(text), level, ""
        return "", 0, ""

    def _append_heading(
        self,
        lines: list[str],
        text: str,
        level: int,
        seen_headings: set[str] | None = None,
    ) -> None:
        heading = self._clean_heading(text)
        if not heading:
            return
        key = self._heading_key(heading)
        if seen_headings is not None:
            if key in seen_headings:
                return
            seen_headings.add(key)
        self._append_blank(lines)
        lines.append(f"{'#' * min(max(level, 1), 6)} {heading}")
        lines.append("")

    def _append_text(self, lines: list[str], text: str) -> None:
        formatted = self._format_text_block(text)
        if not formatted:
            return
        self._append_blank(lines)
        lines.append(formatted)
        lines.append("")

    def _append_table(self, lines: list[str], rows: List[List[str]]) -> None:
        normalized = self._normalize_table_rows(rows)
        if not normalized:
            return
        width = len(normalized[0])
        self._append_blank(lines)
        lines.append("| " + " | ".join(self._escape_table_cell(cell) for cell in normalized[0]) + " |")
        lines.append("| " + " | ".join(["---"] * width) + " |")
        for row in normalized[1:]:
            lines.append("| " + " | ".join(self._escape_table_cell(cell) for cell in row) + " |")
        lines.append("")

    def _append_code(self, lines: list[str], text: str) -> None:
        code = text.strip("\n")
        if not code.strip():
            return
        self._append_blank(lines)
        lines.append(f"```c\n{code}\n```")
        lines.append("")

    def _append_figure(self, lines: list[str], fig: Dict[str, Any], *, keep_image: bool) -> None:
        caption = str(fig.get("caption", "")).strip()
        img_path = str(fig.get("image_path", "")).strip()
        if keep_image and img_path:
            alt = caption or "figure"
            self._append_raw_block(lines, f"![{alt}](../{img_path})")
        if caption:
            self._append_raw_block(lines, f"**{caption}**")

        vision = fig.get("vision_result", {})
        if vision.get("semantic_description") or vision.get("key_values"):
            self._append_blank(lines)
            lines.append("> 图像语义解析：")
            desc = str(vision.get("semantic_description", "")).strip()
            if desc:
                lines.append("> ")
                for line in desc.splitlines():
                    lines.append(f"> {line.strip()}")
            for key, value in vision.get("key_values", {}).items():
                lines.append(f"> - {key}：{value}")
            lines.append("")

    def _append_raw_block(self, lines: list[str], text: str) -> None:
        raw = text.strip()
        if not raw:
            return
        self._append_blank(lines)
        lines.append(raw)
        lines.append("")

    def _append_blank(self, lines: list[str]) -> None:
        if lines and lines[-1] != "":
            lines.append("")

    def _finish(self, lines: list[str]) -> str:
        while lines and lines[-1] == "":
            lines.pop()
        return "\n".join(lines) + "\n" if lines else ""

    def _format_text_block(self, text: str) -> str:
        raw_lines = [line.strip() for line in text.splitlines() if line.strip()]
        if not raw_lines:
            return ""
        if self._looks_like_code_block(raw_lines):
            return "\n".join(raw_lines)
        toc = self._format_toc_lines(raw_lines)
        if toc:
            return toc

        output: list[str] = []
        paragraph = ""

        def flush_paragraph() -> None:
            nonlocal paragraph
            if paragraph:
                output.append(paragraph)
                paragraph = ""

        for raw_line in raw_lines:
            line = self._normalize_inline_ws(raw_line)
            if not line:
                continue
            if self._is_structural_line(line):
                flush_paragraph()
                output.append(line)
                continue
            if not paragraph:
                paragraph = line
                continue
            if self._starts_new_paragraph(line):
                flush_paragraph()
                paragraph = line
            else:
                paragraph += self._join_separator(paragraph, line) + line

        flush_paragraph()
        return "\n".join(output)

    def _format_toc_lines(self, raw_lines: list[str]) -> str:
        normalized_lines = [self._normalize_inline_ws(line) for line in raw_lines if self._normalize_inline_ws(line)]
        if not normalized_lines:
            return ""

        toc_like_count = sum(1 for line in normalized_lines if self._toc_dot_line(line))
        has_toc_title = normalized_lines[0] in {"目录", "目 录", "contents", "table of contents"}
        if toc_like_count < 2 and not (has_toc_title and toc_like_count >= 1):
            return ""

        output: list[str] = []
        pending_title = ""
        for line in normalized_lines:
            toc_line = self._toc_dot_line(line)
            if toc_line:
                title, page = toc_line
                if title:
                    if pending_title:
                        output.append(pending_title)
                        pending_title = ""
                    output.append(self._format_toc_entry(title, page))
                elif pending_title:
                    output.append(self._format_toc_entry(pending_title, page))
                    pending_title = ""
                continue

            if has_toc_title and not output and line == normalized_lines[0]:
                output.append(line)
                continue

            if pending_title:
                output.append(pending_title)
            pending_title = line

        if pending_title:
            output.append(pending_title)

        return "\n".join(output)

    def _toc_dot_line(self, line: str) -> tuple[str, str] | None:
        dot_run = r"[.\u2024\u2025\u2026\u22ef\u00b7\u30fb\u3002\uff0e]{3,}"
        page = r"([0-9]+|[ivxlcdmIVXLCDM]+)"
        match = re.match(rf"^(?P<title>.*?)\s*{dot_run}\s*(?P<page>{page})\s*$", line)
        if not match:
            return None
        title = self._normalize_inline_ws(match.group("title"))
        page_text = self._normalize_inline_ws(match.group("page"))
        return title, page_text

    def _format_toc_entry(self, title: str, page: str) -> str:
        title = self._normalize_inline_ws(title)
        page = self._normalize_inline_ws(page)
        if not title:
            return ""
        if page.isdigit():
            return f"{title}（第 {page} 页）"
        return f"{title}（页码 {page}）"

    def _normalize_table_rows(self, rows: List[List[str]]) -> List[List[str]]:
        cleaned = [
            [self._normalize_inline_ws(str(cell)) for cell in row]
            for row in rows
            if row and any(str(cell).strip() for cell in row)
        ]
        if not cleaned:
            return []
        width = max(len(row) for row in cleaned)
        if width < 2:
            return []
        return [row + [""] * (width - len(row)) for row in cleaned]

    def _escape_table_cell(self, text: str) -> str:
        return text.replace("\\", "\\\\").replace("|", "\\|")

    def _clean_heading(self, text: str) -> str:
        return self._normalize_inline_ws(" ".join(line.strip() for line in text.splitlines() if line.strip()))

    def _heading_key(self, text: str) -> str:
        return self._normalize_inline_ws(text).casefold()

    def _normalize_inline_ws(self, text: str) -> str:
        return re.sub(r"[ \t\u00a0]+", " ", str(text).strip())

    def _is_structural_line(self, line: str) -> bool:
        return bool(
            re.match(r"^([-*+]\s+|\d+[.)]\s+|#{1,6}\s+|>\s*)", line)
            or re.match(r"^\|.+\|$", line)
        )

    def _starts_new_paragraph(self, line: str) -> bool:
        return bool(re.match(r"^(\d+(\.\d+)+|[一二三四五六七八九十]+[、.])\s*\S+", line))

    def _looks_like_code_block(self, lines: list[str]) -> bool:
        code_patterns = (
            r"^#\s*(include|define|if|endif)",
            r"^(void|int|static|const|struct|enum|typedef)\b",
            r"^[{}]\s*$",
            r"^\s*(//|/\*|\*)",
        )
        hits = sum(1 for line in lines for pattern in code_patterns if re.search(pattern, line))
        return hits >= 3

    def _join_separator(self, left: str, right: str) -> str:
        if not left or not right:
            return ""
        if right[0] in "，。；：、！？,.!?;:)]}%" or left[-1] in "([{/":
            return ""
        if self._is_cjk(left[-1]) and self._is_cjk(right[0]):
            return ""
        return " "

    def _is_cjk(self, char: str) -> bool:
        return "\u4e00" <= char <= "\u9fff"

    def _is_likely_header_footer(self, text: str, seen_headers: set[str]) -> bool:
        """Simple heuristic to detect repeated short header/footer lines."""
        normalized = self._heading_key(text)
        return len(normalized) < 30 and normalized in seen_headers
