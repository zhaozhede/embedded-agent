from app.parser.markdown_writer import MarkdownWriter


def test_semantic_markdown_deduplicates_headings_and_repairs_wrapped_text():
    writer = MarkdownWriter("semantic")
    doc_meta = {"document": {"title": "ESP8266 手册"}}
    pages = [
        {
            "page": 1,
            "page_type": "text",
            "section": {"id": "", "title": "AT 指令", "level": 1},
            "heading_candidates": [{"text": "AT 指令", "size": 16}],
            "text_blocks": [
                {"text": "AT 指令\n这是中文说明\n继续说明。"},
            ],
            "tables": [
                {"rows": [["命令", "说明"], ["AT+CWSAP", "设置 SSID|密码"]]},
            ],
            "code_blocks": [],
            "figures": [],
        }
    ]

    md = writer.write_semantic(doc_meta, pages)

    assert md.startswith("# ESP8266 手册\n\n## AT 指令\n")
    assert md.count("## AT 指令") == 1
    assert "这是中文说明继续说明。" in md
    assert "| AT+CWSAP | 设置 SSID\\|密码 |" in md


def test_pdf_like_markdown_keeps_page_markers_without_empty_section_level_bug():
    writer = MarkdownWriter("faithful")
    doc_meta = {"document": {"title": "Manual"}}
    pages = [
        {
            "page": 1,
            "page_type": "text",
            "section": {"id": "", "title": "Overview", "level": 0},
            "heading_candidates": [],
            "text_blocks": [{"text": "Line one\nline two"}],
            "tables": [],
            "code_blocks": [],
            "figures": [],
        }
    ]

    md = writer.write_pdf_like(doc_meta, pages)

    assert "## Overview" in md
    assert "### Overview" not in md
    assert "<!-- page: 1 -->" in md
    assert "Line one line two" in md


def test_toc_dot_leaders_are_compacted():
    writer = MarkdownWriter("semantic")
    text = "\n".join(
        [
            "目录",
            "概述",
            "..................................................................................................................................1",
            "1.1. 通用输入／输出接口（GPIO）",
            "............................................................................................1",
            "1.3.1. 通用 SPI（主机／从机） ........................................................................................1",
        ]
    )
    pages = [
        {
            "page": 1,
            "page_type": "text",
            "section": {},
            "heading_candidates": [],
            "text_blocks": [{"text": text}],
            "tables": [],
            "code_blocks": [],
            "figures": [],
        }
    ]

    md = writer.write_semantic({"document": {"title": "ESP8266 手册"}}, pages)

    assert "概述（第 1 页）" in md
    assert "1.1. 通用输入／输出接口（GPIO）（第 1 页）" in md
    assert "1.3.1. 通用 SPI（主机／从机）（第 1 页）" in md
    assert "................................................................" not in md
