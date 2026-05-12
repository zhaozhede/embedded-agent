from typing import Dict, Any
from app.parser.figure_detector import FigureDetector


class PageClassifier:
    def __init__(self):
        self.detector = FigureDetector()

    def classify(self, raw_text: str, image_count: int, table_count: int) -> Dict[str, Any]:
        text_len = len(raw_text.strip())
        code_keywords = ["#include", "#define", "void ", "int ", "static ", "struct ", "enum ", "typedef ", "{", "}"]
        code_score = sum(1 for kw in code_keywords if kw in raw_text)

        # blank
        if text_len == 0 and image_count == 0:
            return {"page_type": "blank", "needs_vision": False}

        # scanned
        if text_len < 50 and image_count > 0:
            return {"page_type": "scanned", "needs_vision": True}

        # figure
        if image_count > 0 and text_len < 200:
            return {"page_type": "figure", "needs_vision": True}

        # diagram
        if self.detector.is_diagram_page(raw_text):
            return {"page_type": "diagram", "needs_vision": True}

        # code
        if code_score >= 3:
            return {"page_type": "code", "needs_vision": False}

        # table
        if table_count > 0:
            return {"page_type": "table", "needs_vision": False}

        # mixed
        if image_count > 0 and text_len > 100:
            return {"page_type": "mixed", "needs_vision": True}

        # text
        if text_len > 100:
            return {"page_type": "text", "needs_vision": False}

        return {"page_type": "unknown", "needs_vision": False}
