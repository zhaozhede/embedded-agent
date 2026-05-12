import re
from typing import List, Dict, Any


class FigureDetector:
    def detect_figure_captions(self, text: str) -> List[Dict[str, Any]]:
        # Match Chinese figure captions like "图 4-6", "Figure 4-6", etc.
        patterns = [
            r"(图\s*\d+[-\.]?\d*\.?\s*[^\n]{0,80})",
            r"(Figure\s+\d+[-\.]?\d*\.?\s*[^\n]{0,80})",
            r"(Fig\.\s+\d+[-\.]?\d*\.?\s*[^\n]{0,80})",
        ]
        captions = []
        for pat in patterns:
            for m in re.finditer(pat, text, re.IGNORECASE):
                captions.append({
                    "caption": m.group(1).strip(),
                    "position": m.start(),
                })
        return captions

    def is_diagram_page(self, text: str) -> bool:
        keywords = [
            "时序", "波形", "框图", "原理图", "如下图",
            "timing", "waveform", "diagram", "block",
        ]
        lower = text.lower()
        return any(kw in lower or kw in text for kw in keywords)
