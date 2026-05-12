from typing import List, Dict, Any


class Merger:
    def merge_document(self, doc_meta: Dict[str, Any], pages: List[Dict[str, Any]], figures: List[Dict[str, Any]]) -> Dict[str, Any]:
        sections = []
        current_section = None
        for page in pages:
            sec = page.get("section", {})
            if sec and sec.get("id"):
                if current_section is None or current_section.get("id") != sec.get("id"):
                    current_section = {
                        "id": sec.get("id", ""),
                        "title": sec.get("title", ""),
                        "page_start": page["page"],
                        "page_end": page["page"],
                        "summary": "",
                        "blocks": [],
                    }
                    sections.append(current_section)
                else:
                    current_section["page_end"] = page["page"]

        return {
            "doc_id": doc_meta["doc_id"],
            "source_file": doc_meta["source_file"],
            "document": doc_meta.get("document", {}),
            "sections": sections,
            "pages": [{"page": p["page"], "json_path": f"pages/page_{p['page']:03d}.json"} for p in pages],
            "figures": [{"figure_id": f["figure_id"], "json_path": f"json_path"} for f in figures],
            "warnings": [],
        }

    def generate_markdown(self, doc_meta: Dict[str, Any], pages: List[Dict[str, Any]]) -> str:
        lines = []
        title = doc_meta.get("document", {}).get("title", "Document")
        lines.append(f"# {title}\n")
        for page in pages:
            md = page.get("markdown", "")
            if md:
                lines.append(md)
                lines.append("")
        return "\n".join(lines)
