import re
from typing import List, Dict, Any


class TextExtractor:
    def extract_blocks(self, raw_text: str) -> List[Dict[str, Any]]:
        lines = raw_text.splitlines()
        blocks = []
        current = []
        for line in lines:
            stripped = line.strip()
            if stripped:
                current.append(stripped)
            else:
                if current:
                    blocks.append({
                        "id": f"text_{len(blocks)+1:03d}",
                        "text": "\n".join(current),
                        "bbox": [0, 0, 0, 0]
                    })
                    current = []
        if current:
            blocks.append({
                "id": f"text_{len(blocks)+1:03d}",
                "text": "\n".join(current),
                "bbox": [0, 0, 0, 0]
            })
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
        # Simple heuristic: consecutive lines with multiple whitespace-separated columns
        lines = raw_text.splitlines()
        tables = []
        start = None
        for i, line in enumerate(lines):
            parts = line.strip().split()
            if len(parts) >= 3:
                if start is None:
                    start = i
            else:
                if start is not None and i - start >= 2:
                    tables.append({
                        "id": f"table_{len(tables)+1:03d}",
                        "rows": [lines[j].strip().split() for j in range(start, i)],
                    })
                start = None
        if start is not None and len(lines) - start >= 2:
            tables.append({
                "id": f"table_{len(tables)+1:03d}",
                "rows": [lines[j].strip().split() for j in range(start, len(lines))],
            })
        return tables
