import re
from collections import Counter
from typing import List, Dict, Any


class TextExtractor:
    def extract_blocks(
        self,
        raw_text: str,
        exclude_line_ranges: List[tuple[int, int]] | None = None,
    ) -> List[Dict[str, Any]]:
        lines = raw_text.splitlines()
        blocks = []
        current = []
        current_start = None
        excluded = self._excluded_lines(exclude_line_ranges)

        for index, line in enumerate(lines):
            if index in excluded:
                if current:
                    blocks.append(self._text_block(blocks, current, current_start, index - 1))
                    current = []
                    current_start = None
                continue

            stripped = line.strip()
            if stripped:
                if current_start is None:
                    current_start = index
                current.append(stripped)
            else:
                if current:
                    blocks.append(self._text_block(blocks, current, current_start, index - 1))
                    current = []
                    current_start = None
        if current:
            blocks.append(self._text_block(blocks, current, current_start, len(lines) - 1))
        return blocks

    def detect_code_blocks(self, raw_text: str) -> List[Dict[str, Any]]:
        code_indicators = [
            r"^\s*#\s*include",
            r"^\s*#\s*define",
            r"^\s*void\s+",
            r"^\s*int\s+",
            r"^\s*static\s+",
            r"^\s*const\s+",
            r"^\s*struct\s+",
            r"^\s*enum\s+",
            r"^\s*typedef\s+",
            r"\{\s*$",
            r"\}\s*$",
            r"^\s*\*/",
            r"^\s*\*",
            r"^\s*//",
        ]
        lines = raw_text.splitlines()
        code_blocks = []
        start = None
        count = 0
        for i, line in enumerate(lines):
            is_code = any(re.search(pat, line) for pat in code_indicators)
            if is_code:
                if start is None:
                    start = i
                count += 1
            else:
                if start is not None and count >= 3:
                    block_text = "\n".join(lines[start:i])
                    code_blocks.append({
                        "id": f"code_{len(code_blocks)+1:03d}",
                        "text": block_text,
                        "start_line": start,
                        "end_line": i - 1,
                    })
                start = None
                count = 0
        if start is not None and count >= 3:
            block_text = "\n".join(lines[start:])
            code_blocks.append({
                "id": f"code_{len(code_blocks)+1:03d}",
                "text": block_text,
                "start_line": start,
                "end_line": len(lines) - 1,
            })
        return code_blocks

    def detect_tables(self, raw_text: str) -> List[Dict[str, Any]]:
        # Conservative heuristic: only accept explicit pipe/tabs/multi-space columns.
        # A plain wrapped paragraph often has 3+ whitespace-separated words per line;
        # treating that as a table makes manual Markdown very noisy.
        lines = raw_text.splitlines()
        tables = []
        start = None
        rows = []
        for i, line in enumerate(lines):
            parts = self._split_table_row(line)
            if parts:
                if start is None:
                    start = i
                    rows = []
                rows.append(parts)
            else:
                if start is not None:
                    self._append_table_if_valid(tables, rows, start, i - 1)
                start = None
                rows = []
        if start is not None:
            self._append_table_if_valid(tables, rows, start, len(lines) - 1)
        return tables

    def remove_repeated_marginalia(
        self,
        pages: List[Dict[str, Any]],
        *,
        top_lines: int = 4,
        bottom_lines: int = 4,
    ) -> int:
        """Remove repeated page headers/footers before Markdown and chunks are generated."""
        if len(pages) < 2:
            return 0

        counter: Counter[str] = Counter()
        for page in pages:
            page_keys = {
                key
                for _line_no, line in self._marginal_text_lines(page, top_lines, bottom_lines)
                if (key := self._marginal_key(line))
            }
            counter.update(page_keys)

        min_hits = 2 if len(pages) <= 3 else max(2, int(len(pages) * 0.4))
        repeated = {key for key, count in counter.items() if count >= min_hits}
        if not repeated:
            return 0

        removed = 0
        for page in pages:
            raw_line_count = int(page.get("raw_line_count") or 0)
            filtered_blocks = []
            for block in page.get("text_blocks", []):
                start_line = int(block.get("start_line", 0) or 0)
                kept_lines = []
                for offset, line in enumerate(str(block.get("text", "")).splitlines()):
                    line_no = start_line + offset
                    key = self._marginal_key(line)
                    if key in repeated and self._is_margin_line(line_no, raw_line_count, top_lines, bottom_lines):
                        removed += 1
                        continue
                    kept_lines.append(line)
                if kept_lines:
                    next_block = dict(block)
                    next_block["text"] = "\n".join(kept_lines)
                    filtered_blocks.append(next_block)
            page["text_blocks"] = self._renumber_blocks(filtered_blocks)
        return removed

    def _text_block(
        self,
        blocks: List[Dict[str, Any]],
        lines: List[str],
        start_line: int | None,
        end_line: int,
    ) -> Dict[str, Any]:
        return {
            "id": f"text_{len(blocks)+1:03d}",
            "text": "\n".join(lines),
            "bbox": [0, 0, 0, 0],
            "start_line": start_line if start_line is not None else end_line,
            "end_line": end_line,
        }

    def _marginal_text_lines(
        self,
        page: Dict[str, Any],
        top_lines: int,
        bottom_lines: int,
    ) -> list[tuple[int, str]]:
        raw_line_count = int(page.get("raw_line_count") or 0)
        result: list[tuple[int, str]] = []
        for block in page.get("text_blocks", []):
            start_line = int(block.get("start_line", 0) or 0)
            for offset, line in enumerate(str(block.get("text", "")).splitlines()):
                line_no = start_line + offset
                if self._is_margin_line(line_no, raw_line_count, top_lines, bottom_lines):
                    result.append((line_no, line))
        return result

    def _is_margin_line(self, line_no: int, raw_line_count: int, top_lines: int, bottom_lines: int) -> bool:
        if raw_line_count <= 0:
            return False
        return line_no < top_lines or line_no >= max(0, raw_line_count - bottom_lines)

    def _marginal_key(self, text: str) -> str:
        normalized = re.sub(r"\s+", " ", str(text).strip()).casefold()
        if not normalized:
            return ""
        if len(normalized) > 120:
            return ""
        if normalized.startswith(("- ", "* ", "• ")):
            return ""
        # Page numbers differ from page to page; normalizing digits catches
        # variants such as "Page 3 of 20" and simple numeric footers.
        normalized = re.sub(r"\d+", "#", normalized)
        normalized = re.sub(r"[·•|_\-—–]+", " ", normalized)
        return re.sub(r"\s+", " ", normalized).strip(" .,:;，。；：")

    def _renumber_blocks(self, blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        renumbered = []
        for index, block in enumerate(blocks, start=1):
            next_block = dict(block)
            next_block["id"] = f"text_{index:03d}"
            renumbered.append(next_block)
        return renumbered

    def _excluded_lines(self, ranges: List[tuple[int, int]] | None) -> set[int]:
        excluded: set[int] = set()
        for start, end in ranges or []:
            if start is None or end is None:
                continue
            for line_no in range(max(0, int(start)), max(0, int(end)) + 1):
                excluded.add(line_no)
        return excluded

    def _split_table_row(self, line: str) -> List[str] | None:
        stripped = line.strip()
        if not stripped:
            return None

        if stripped.count("|") >= 2:
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            return cells if len(cells) >= 2 and any(cells) else None

        if "\t" in stripped or re.search(r"\S\s{2,}\S", stripped):
            cells = [cell.strip() for cell in re.split(r"\t+|\s{2,}", stripped) if cell.strip()]
            return cells if len(cells) >= 2 else None

        return None

    def _append_table_if_valid(
        self,
        tables: List[Dict[str, Any]],
        rows: List[List[str]],
        start_line: int,
        end_line: int,
    ) -> None:
        if len(rows) < 2:
            return
        widths = [len(row) for row in rows if row]
        if not widths:
            return
        common_width = max(set(widths), key=widths.count)
        similar_rows = sum(1 for width in widths if abs(width - common_width) <= 1)
        if similar_rows < 2:
            return
        tables.append({
            "id": f"table_{len(tables)+1:03d}",
            "rows": rows,
            "start_line": start_line,
            "end_line": end_line,
        })
