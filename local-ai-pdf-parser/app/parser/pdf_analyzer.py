import fitz  # PyMuPDF
from pathlib import Path
from typing import List, Dict, Any


class PDFAnalyzer:
    def __init__(self, pdf_path: Path):
        self.pdf_path = pdf_path
        self.doc = fitz.open(str(pdf_path))

    def get_metadata(self) -> Dict[str, Any]:
        meta = self.doc.metadata
        return {
            "title": meta.get("title", ""),
            "author": meta.get("author", ""),
            "subject": meta.get("subject", ""),
            "creator": meta.get("creator", ""),
            "producer": meta.get("producer", ""),
            "creation_date": meta.get("creationDate", ""),
            "mod_date": meta.get("modDate", ""),
        }

    def get_toc(self) -> List[List[Any]]:
        return self.doc.get_toc()

    def get_page_count(self) -> int:
        return len(self.doc)

    def get_page_text(self, page_no: int) -> str:
        page = self.doc.load_page(page_no)
        return page.get_text()

    def get_page_text_with_style(self, page_no: int) -> List[Dict[str, Any]]:
        """Extract text blocks with font size and style info."""
        page = self.doc.load_page(page_no)
        blocks = []
        text_dict = page.get_text("dict")
        for block in text_dict.get("blocks", []):
            if block.get("type") != 0:  # skip images
                continue
            for line in block.get("lines", []):
                line_text = ""
                max_size = 0
                is_bold = False
                for span in line.get("spans", []):
                    line_text += span.get("text", "")
                    size = span.get("size", 0)
                    if size > max_size:
                        max_size = size
                    flags = span.get("flags", 0)
                    # flags bit 4 (16) indicates bold
                    if flags & 16:
                        is_bold = True
                if line_text.strip():
                    blocks.append({
                        "text": line_text.strip(),
                        "size": max_size,
                        "is_bold": is_bold,
                        "bbox": line.get("bbox", [0, 0, 0, 0]),
                    })
        return blocks

    def get_page_images(self, page_no: int) -> List[Dict[str, Any]]:
        page = self.doc.load_page(page_no)
        imgs = []
        for img in page.get_images(full=True):
            xref = img[0]
            pix = fitz.Pixmap(self.doc, xref)
            if pix.n > 4:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            imgs.append({"xref": xref, "width": pix.width, "height": pix.height})
        return imgs

    def render_page(self, page_no: int, dpi: int = 200) -> bytes:
        page = self.doc.load_page(page_no)
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat)
        return pix.tobytes("png")

    def close(self):
        self.doc.close()
