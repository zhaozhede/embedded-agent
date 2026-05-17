import json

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


def test_page_ocr_cleanup_drops_manual_headers_and_page_numbers():
    raw = "\n".join(
        [
            "ESP8266WIFI 模块",
            "超低功耗的UART-WiFi 模块SOC 模组",
            "www.vollgo.com",
            "22",
            "3.4.7 配置为服务器：",
            "",
            "如何使用 AT 指令与服务器交互",
            "服务器地址 iot.ai-thinker.com:5001",
        ]
    )

    cleaned = ParsePipeline._clean_page_ocr_text(raw)

    assert "ESP8266WIFI 模块" not in cleaned
    assert "www.vollgo.com" not in cleaned
    assert "\n22\n" not in f"\n{cleaned}\n"
    assert "3.4.7 配置为服务器：" in cleaned
    assert "iot.ai-thinker.com:5001" in cleaned


def test_existing_page_ocr_result_retries_failed_cache(tmp_path):
    page_json = tmp_path / "page_022.json"
    page_json.write_text(
        json.dumps(
            {
                "page": 22,
                "page_ocr_result": {
                    "status": "vision_failed",
                    "error": "Unterminated string starting at: line 3 column 20 (char 43)",
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    pipeline = object.__new__(ParsePipeline)
    pipeline.provider = type("Provider", (), {"PAGE_OCR_PROMPT_VERSION": "page-ocr-v1.1"})()

    assert pipeline._existing_page_ocr_result(page_json) == {}


def test_existing_page_ocr_result_reuses_current_parsed_cache(tmp_path):
    page_json = tmp_path / "page_023.json"
    page_json.write_text(
        json.dumps(
            {
                "page": 23,
                "page_ocr_result": {
                    "status": "parsed",
                    "prompt_version": "page-ocr-v1.1",
                    "text_markdown": "AT+CIPSERVER=<mode>[,<port>]",
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    pipeline = object.__new__(ParsePipeline)
    pipeline.provider = type("Provider", (), {"PAGE_OCR_PROMPT_VERSION": "page-ocr-v1.1"})()

    result = pipeline._existing_page_ocr_result(page_json)

    assert result["status"] == "parsed"
    assert "AT+CIPSERVER" in result["text_markdown"]
