from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from embedded_driver_pipeline.document_router import build_document_index, summarize_document_index, _vision_reason


class DocumentRouterTest(unittest.TestCase):
    def test_long_text_manual_does_not_auto_route_visual_pages(self):
        text = "ESP8266 技术参考手册。引脚说明、GPIO 功能、寄存器说明、接口说明。"
        self.assertEqual(_vision_reason("uploads/esp8266-technical_reference_cn.pdf", text, page_count=36, filename_hint=False), "")

    def test_short_schematic_like_pdf_routes_to_vision(self):
        text = "VCC GND VDD VSS SCL SDA MISO MOSI TX RX PA0 PA1 PA2 PA3 PA4 PA5"
        self.assertEqual(_vision_reason("uploads/board.pdf", text, page_count=1, filename_hint=False), "短 PDF 且包含类似原理图的网络名")

    def test_module_knowledge_excludes_selected_manual_index_and_visual_docs(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "uploads").mkdir()
            (root / "derived").mkdir()
            module = root / "uploads" / "module.md"
            selected = root / "derived" / "selected_manuals.md"
            module.write_text("# EEPROM\nI2C address 0x50", encoding="utf-8")
            selected.write_text("# 已选手册\nAT+CIPSERVER", encoding="utf-8")
            files = [
                {
                    "path": "uploads/module.md",
                    "kind": "text",
                    "bytes": module.stat().st_size,
                    "sha256": "m",
                    "updated_at": int(module.stat().st_mtime),
                },
                {
                    "path": "derived/selected_manuals.md",
                    "kind": "text",
                    "bytes": selected.stat().st_size,
                    "sha256": "s",
                    "updated_at": int(selected.stat().st_mtime),
                },
            ]

            build_document_index(root, files)
            text = (root / "derived" / "module_knowledge.md").read_text(encoding="utf-8")

        self.assertIn("I2C address 0x50", text)
        self.assertIn("derived/selected_manuals.md", text)
        self.assertIn("manual_search", text)
        self.assertNotIn("AT+CIPSERVER", text)

    def test_xlsx_protocol_is_converted_to_text_chunks_with_colors(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            uploads = root / "uploads"
            uploads.mkdir()
            spreadsheet = uploads / "protocol.xlsx"
            _write_minimal_protocol_xlsx(spreadsheet)
            files = [
                {
                    "path": "uploads/protocol.xlsx",
                    "kind": "spreadsheet_protocol",
                    "bytes": spreadsheet.stat().st_size,
                    "sha256": "x",
                    "updated_at": int(spreadsheet.stat().st_mtime),
                }
            ]

            index = build_document_index(root, files)
            text = (root / "derived" / "module_knowledge.md").read_text(encoding="utf-8")

        self.assertEqual(index["documents"][0]["route"], "spreadsheet_protocol")
        self.assertTrue(index["documents"][0]["protocol_highlights"])
        summary = summarize_document_index(index)
        self.assertTrue(summary["protocol_highlights"])
        self.assertIn("Excel 通信协议解析", text)
        self.assertIn("## 协议要点", text)
        self.assertIn("黄色表示 MCU 发送", text)
        self.assertIn("#FFFF00", text)
        self.assertIn("0x7E", text)


def _write_minimal_protocol_xlsx(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>""",
        )
        archive.writestr(
            "xl/workbook.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets><sheet name="串口协议" sheetId="1" r:id="rId1"/></sheets>
</workbook>""",
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
</Relationships>""",
        )
        archive.writestr(
            "xl/sharedStrings.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="6" uniqueCount="6">
  <si><t>备注：黄色表示 MCU 发送</t></si>
  <si><t>字段</t></si>
  <si><t>帧头</t></si>
  <si><t>值</t></si>
  <si><t>0x7E</t></si>
  <si><t>长度</t></si>
</sst>""",
        )
        archive.writestr(
            "xl/styles.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fills count="3">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFFFF00"/></patternFill></fill>
  </fills>
  <cellXfs count="2">
    <xf fillId="0"/>
    <xf fillId="2" applyFill="1"/>
  </cellXfs>
</styleSheet>""",
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <dimension ref="A1:C3"/>
  <sheetData>
    <row r="1"><c r="A1" t="s"><v>0</v></c></row>
    <row r="2"><c r="A2" t="s"><v>1</v></c><c r="B2" t="s"><v>2</v></c><c r="C2" t="s"><v>3</v></c></row>
    <row r="3"><c r="A3" s="1" t="s"><v>5</v></c><c r="B3" s="1" t="s"><v>4</v></c></row>
  </sheetData>
  <mergeCells count="1"><mergeCell ref="A1:C1"/></mergeCells>
</worksheet>""",
        )


if __name__ == "__main__":
    unittest.main()
