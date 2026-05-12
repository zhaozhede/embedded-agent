import pytest
from pathlib import Path
from app.parser.pdf_analyzer import PDFAnalyzer

FIXTURES = Path(__file__).parent / "fixtures"


def test_pdf_analyzer_metadata():
    pdf_path = FIXTURES / "test.pdf"
    if not pdf_path.exists():
        pytest.skip("test.pdf not found")
    analyzer = PDFAnalyzer(pdf_path)
    count = analyzer.get_page_count()
    assert count > 0
    text = analyzer.get_page_text(0)
    assert "ESP8266" in text or len(text) > 0
    analyzer.close()
