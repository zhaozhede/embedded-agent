from app.parser.text_extractor import TextExtractor
from app.parser.pipeline import ParsePipeline


def test_detect_tables_ignores_plain_wrapped_paragraphs():
    extractor = TextExtractor()
    raw_text = "\n".join(
        [
            "This is a normal wrapped paragraph",
            "with several words on every line",
            "",
            "Name  Value  Note",
            "GPIO  PA1    LED",
        ]
    )

    tables = extractor.detect_tables(raw_text)

    assert len(tables) == 1
    assert tables[0]["rows"] == [["Name", "Value", "Note"], ["GPIO", "PA1", "LED"]]
    assert tables[0]["start_line"] == 3
    assert tables[0]["end_line"] == 4


def test_extract_blocks_can_exclude_table_and_code_ranges():
    extractor = TextExtractor()
    raw_text = "\n".join(
        [
            "Intro text",
            "",
            "Name  Value",
            "GPIO  PA1",
            "",
            "#define LED_PIN 1",
            "void main(void) {",
            "}",
            "",
            "Tail text",
        ]
    )

    tables = extractor.detect_tables(raw_text)
    code_blocks = extractor.detect_code_blocks(raw_text)
    ranges = [(item["start_line"], item["end_line"]) for item in [*tables, *code_blocks]]
    blocks = extractor.extract_blocks(raw_text, exclude_line_ranges=ranges)

    assert [block["text"] for block in blocks] == ["Intro text", "Tail text"]


def test_remove_repeated_marginalia_drops_headers_and_footers_only():
    extractor = TextExtractor()
    pages = [
        {
            "raw_line_count": 4,
            "text_blocks": [
                {"id": "text_001", "start_line": 0, "end_line": 3, "text": "ACME Manual\nImportant content\nShared body phrase\nPage 1 of 2"},
            ],
        },
        {
            "raw_line_count": 4,
            "text_blocks": [
                {"id": "text_001", "start_line": 0, "end_line": 3, "text": "ACME Manual\nOther content\nShared body phrase\nPage 2 of 2"},
            ],
        },
    ]

    removed = extractor.remove_repeated_marginalia(pages, top_lines=1, bottom_lines=1)

    assert removed == 4
    assert pages[0]["text_blocks"][0]["text"] == "Important content\nShared body phrase"
    assert pages[1]["text_blocks"][0]["text"] == "Other content\nShared body phrase"


def test_page_header_footer_cleanup_is_reported_without_warning():
    report = ParsePipeline._parse_report(
        total_pages=2,
        parsed_pages=2,
        failed_pages=[],
        vision_pages=[],
        warnings=[],
        cleanup={"removed_repeated_marginalia_lines": 4},
    )

    assert report["status"] == "parsed"
    assert report["cleanup"]["removed_repeated_marginalia_lines"] == 4
