import re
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
