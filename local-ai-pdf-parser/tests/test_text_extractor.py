from app.parser.text_extractor import TextExtractor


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
