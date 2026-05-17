from typing import Dict, Any
from app.parser.figure_detector import FigureDetector


class PageClassifier:
    def __init__(self):
        self.detector = FigureDetector()

    def classify(self, raw_text: str, image_count: int, table_count: int) -> Dict[str, Any]:
        text_len = len(raw_text.strip())
        useful_text_len = len(self._useful_text(raw_text))
        code_keywords = ["#include", "#define", "void ", "int ", "static ", "struct ", "enum ", "typedef ", "{", "}"]
        code_score = sum(1 for kw in code_keywords if kw in raw_text)
        needs_page_ocr = image_count > 0 and useful_text_len < 120 and code_score < 3
        ocr_reason = "页面包含图片，需要识别图片中的文字" if needs_page_ocr else ""

        # blank
        if text_len == 0 and image_count == 0:
            return {"page_type": "blank", "needs_vision": False, "needs_page_ocr": False, "ocr_reason": ""}

        # scanned
        if text_len < 50 and image_count > 0:
            return {
                "page_type": "scanned",
                "needs_vision": True,
                "needs_page_ocr": True,
                "ocr_reason": "页面包含图片，需要识别图片中的文字",
            }

        # figure
        if image_count > 0 and text_len < 200:
            return {
                "page_type": "figure",
                "needs_vision": True,
                "needs_page_ocr": needs_page_ocr,
                "ocr_reason": ocr_reason,
            }

        # diagram
        if self.detector.is_diagram_page(raw_text):
            return {
                "page_type": "diagram",
                "needs_vision": True,
                "needs_page_ocr": needs_page_ocr,
                "ocr_reason": ocr_reason,
            }

        # code
        if code_score >= 3:
            return {"page_type": "code", "needs_vision": False, "needs_page_ocr": False, "ocr_reason": ""}

        # table
        if table_count > 0:
            return {
                "page_type": "table",
                "needs_vision": False,
                "needs_page_ocr": needs_page_ocr,
                "ocr_reason": ocr_reason,
            }

        # mixed
        if image_count > 0 and text_len > 100:
            return {
                "page_type": "mixed",
                "needs_vision": True,
                "needs_page_ocr": needs_page_ocr,
                "ocr_reason": ocr_reason,
            }

        # text
        if text_len > 100:
            return {"page_type": "text", "needs_vision": False, "needs_page_ocr": False, "ocr_reason": ""}

        return {
            "page_type": "unknown",
            "needs_vision": False,
            "needs_page_ocr": needs_page_ocr,
            "ocr_reason": ocr_reason,
        }

    def _useful_text(self, raw_text: str) -> str:
        lines = []
        for line in raw_text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            lowered = stripped.lower()
            if lowered.startswith("www.") or lowered.endswith(".com"):
                continue
            if stripped.isdigit():
                continue
            if "模块" in stripped and len(stripped) < 24:
                continue
            lines.append(stripped)
        return "\n".join(lines)
