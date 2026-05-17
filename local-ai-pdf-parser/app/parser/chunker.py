import json
from typing import List, Dict, Any


class Chunker:
    def chunk_document(self, doc_id: str, source_file: str, pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        chunks = []
        chunk_idx = 0
        for page in pages:
            page_no = page.get("page", 0)
            section = page.get("section", {})
            section_id = section.get("id", "")
            section_title = section.get("title", "")

            # Chunk text blocks
            for block in page.get("text_blocks", []):
                text = block.get("text", "")
                if not text:
                    continue
                chunk_idx += 1
                chunks.append({
                    "chunk_id": f"{doc_id}_p{page_no:03d}_c{chunk_idx:03d}",
                    "doc_id": doc_id,
                    "source_file": source_file,
                    "page_start": page_no,
                    "page_end": page_no,
                    "section_id": section_id,
                    "section_title": section_title,
                    "chunk_type": "text",
                    "text": text,
                    "metadata": {
                        "source": block.get("source", "text_layer"),
                        "needs_page_ocr": bool(page.get("needs_page_ocr")),
                        "page_ocr_status": (page.get("page_ocr_result") or {}).get("status", ""),
                    },
                })

            # Chunk figures
            for fig in page.get("figures", []):
                chunk_idx += 1
                chunks.append({
                    "chunk_id": f"{doc_id}_p{page_no:03d}_c{chunk_idx:03d}",
                    "doc_id": doc_id,
                    "source_file": source_file,
                    "page_start": page_no,
                    "page_end": page_no,
                    "section_id": section_id,
                    "section_title": section_title,
                    "chunk_type": "figure_explanation",
                    "text": fig.get("caption", ""),
                    "metadata": {
                        "figure_id": fig.get("figure_id", ""),
                    },
                })

            # Chunk tables
            for table in page.get("tables", []):
                chunk_idx += 1
                rows = table.get("rows", [])
                text = "\n".join([" | ".join(row) for row in rows])
                chunks.append({
                    "chunk_id": f"{doc_id}_p{page_no:03d}_c{chunk_idx:03d}",
                    "doc_id": doc_id,
                    "source_file": source_file,
                    "page_start": page_no,
                    "page_end": page_no,
                    "section_id": section_id,
                    "section_title": section_title,
                    "chunk_type": "table",
                    "text": text,
                    "metadata": {},
                })

            # Chunk code blocks
            for code in page.get("code_blocks", []):
                chunk_idx += 1
                chunks.append({
                    "chunk_id": f"{doc_id}_p{page_no:03d}_c{chunk_idx:03d}",
                    "doc_id": doc_id,
                    "source_file": source_file,
                    "page_start": page_no,
                    "page_end": page_no,
                    "section_id": section_id,
                    "section_title": section_title,
                    "chunk_type": "code",
                    "text": code.get("text", ""),
                    "metadata": {},
                })

        return chunks

    def write_jsonl(self, chunks: List[Dict[str, Any]], path: str):
        with open(path, "w", encoding="utf-8") as f:
            for chunk in chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
