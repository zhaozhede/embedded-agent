from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from embedded_driver_pipeline.document_router import build_document_index, _vision_reason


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


if __name__ == "__main__":
    unittest.main()
