from app.parser.merger import Merger


def test_merge_document():
    merger = Merger()
    doc_meta = {
        "doc_id": "abc123",
        "source_file": {"filename": "test.pdf", "sha256": "", "size_bytes": 0, "page_count": 2},
        "document": {"title": "Test"},
    }
    pages = [
        {"page": 1, "section": {"id": "1", "title": "Intro"}, "markdown": "# Intro"},
        {"page": 2, "section": {"id": "1", "title": "Intro"}, "markdown": "Content"},
    ]
    figures = []
    result = merger.merge_document(doc_meta, pages, figures)
    assert result["doc_id"] == "abc123"
    assert len(result["pages"]) == 2
