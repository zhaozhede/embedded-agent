from typing import List, Dict, Any
from app.config import settings


class MarkdownWriter:
    """Generate both semantic Markdown and PDF-like Markdown."""

    def __init__(self, mode: str = None):
        self.mode = (mode or settings.MARKDOWN_MODE).lower()

    def _size_to_heading_level(self, size: float) -> int:
        """Map font size to Markdown heading level."""
        if size >= 20:
            return 1
        elif size >= 14:
            return 2
        elif size >= 11:
            return 3
        else:
            return 4

    def _is_heading(self, text: str, heading_candidates: List[Dict[str, Any]]) -> tuple[bool, int]:
        """Check if text matches or contains a heading candidate. Returns (is_heading, level)."""
        text_stripped = text.strip()
        for cand in heading_candidates:
            cand_text = cand["text"].strip()
            # Exact match or text starts with heading candidate
            if text_stripped == cand_text or text_stripped.startswith(cand_text + "\n"):
                return True, self._size_to_heading_level(cand["size"])
        return False, 0

    def write_semantic(self, doc_meta: Dict[str, Any], pages: List[Dict[str, Any]]) -> str:
        """Semantic-first Markdown: clean headers, merge broken lines, remove repeated headers/footers."""
        lines = []
        title = doc_meta.get("document", {}).get("title", "Document")
        lines.append(f"# {title}\n")

        seen_headers = set()
        for page in pages:
            page_type = page.get("page_type", "")
            if page_type == "blank":
                continue

            # Section heading if present
            section = page.get("section", {})
            if section and section.get("title"):
                sec_title = section.get("title", "")
                if sec_title and sec_title not in seen_headers:
                    seen_headers.add(sec_title)
                    level = min(2 + len(section.get("id", "").split(".")), 5)
                    prefix = "#" * level
                    lines.append(f"{prefix} {sec_title}\n")

            heading_candidates = page.get("heading_candidates", [])
            for block in page.get("text_blocks", []):
                text = block.get("text", "").strip()
                if not text:
                    continue
                # Simple repeated header/footer removal heuristic
                if settings.REMOVE_REPEATED_HEADERS and self._is_likely_header_footer(text, seen_headers):
                    continue
                # Check if this block is a heading candidate
                is_heading, level = self._is_heading(text, heading_candidates)
                if is_heading:
                    prefix = "#" * level
                    lines.append(f"{prefix} {text}\n")
                else:
                    lines.append(text)
                    lines.append("")

            for table in page.get("tables", []):
                rows = table.get("rows", [])
                if rows:
                    lines.append("| " + " | ".join(rows[0]) + " |")
                    lines.append("| " + " | ".join(["---"] * len(rows[0])) + " |")
                    for row in rows[1:]:
                        lines.append("| " + " | ".join(row) + " |")
                    lines.append("")

            for code in page.get("code_blocks", []):
                lines.append(f"```c\n{code.get('text', '')}\n```")
                lines.append("")

            for fig in page.get("figures", []):
                caption = fig.get("caption", "")
                if caption:
                    lines.append(f"**{caption}**")
                    lines.append("")
                # Add semantic description if available
                vision = fig.get("vision_result", {})
                desc = vision.get("semantic_description", "")
                if desc:
                    lines.append(f"> 图像语义：{desc}")
                    lines.append("")

        return "\n".join(lines)

    def write_pdf_like(self, doc_meta: Dict[str, Any], pages: List[Dict[str, Any]]) -> str:
        """PDF-like Markdown: keep page order, page breaks, figure positions."""
        lines = []
        title = doc_meta.get("document", {}).get("title", "Document")
        lines.append(f"# {title}\n")

        for page in pages:
            page_no = page.get("page", 0)
            page_type = page.get("page_type", "")

            if settings.KEEP_PAGE_BREAKS:
                if page_no > 1:
                    lines.append("---\n")
                lines.append(f"<!-- page: {page_no} -->\n")

            if page_type == "blank":
                lines.append("*(blank page)*\n")
                continue

            # Section heading
            section = page.get("section", {})
            if section and section.get("title"):
                level = min(2 + len(section.get("id", "").split(".")), 5)
                prefix = "#" * level
                lines.append(f"{prefix} {section.get('title', '')}\n")

            heading_candidates = page.get("heading_candidates", [])
            for block in page.get("text_blocks", []):
                text = block.get("text", "").strip()
                if not text:
                    continue
                is_heading, level = self._is_heading(text, heading_candidates)
                if is_heading:
                    prefix = "#" * level
                    lines.append(f"{prefix} {text}\n")
                else:
                    lines.append(text)
                    lines.append("")

            for table in page.get("tables", []):
                rows = table.get("rows", [])
                if rows:
                    lines.append("| " + " | ".join(rows[0]) + " |")
                    lines.append("| " + " | ".join(["---"] * len(rows[0])) + " |")
                    for row in rows[1:]:
                        lines.append("| " + " | ".join(row) + " |")
                    lines.append("")

            for code in page.get("code_blocks", []):
                lines.append(f"```c\n{code.get('text', '')}\n```")
                lines.append("")

            for fig in page.get("figures", []):
                caption = fig.get("caption", "")
                img_path = fig.get("image_path", "")
                if settings.KEEP_FIGURE_IMAGES and img_path:
                    lines.append(f"![{caption}](../{img_path})")
                    lines.append("")
                if caption:
                    lines.append(f"**{caption}**")
                    lines.append("")
                vision = fig.get("vision_result", {})
                if vision.get("semantic_description") or vision.get("key_values"):
                    lines.append("> 图像语义解析：")
                    if vision.get("semantic_description"):
                        lines.append("> ")
                        lines.append(f"> {vision['semantic_description']}")
                    for k, v in vision.get("key_values", {}).items():
                        lines.append(f"> - {k}：{v}")
                    lines.append("")

            # Add warnings as HTML comments
            for warning in page.get("warnings", []):
                lines.append(f"<!-- WARNING: {warning} -->")
            if page.get("needs_review"):
                lines.append("<!-- NEEDS_REVIEW: 文本顺序可能混乱，建议人工复核 -->")

        return "\n".join(lines)

    def write(self, doc_meta: Dict[str, Any], pages: List[Dict[str, Any]]) -> tuple[str, str]:
        """Return (semantic_md, pdf_like_md) based on mode."""
        if self.mode == "semantic":
            return self.write_semantic(doc_meta, pages), ""
        elif self.mode == "faithful":
            return "", self.write_pdf_like(doc_meta, pages)
        else:  # hybrid
            return self.write_semantic(doc_meta, pages), self.write_pdf_like(doc_meta, pages)

    def _is_likely_header_footer(self, text: str, seen_headers: set) -> bool:
        """Simple heuristic to detect repeated short header/footer lines."""
        if len(text) < 30 and text in seen_headers:
            return True
        return False
