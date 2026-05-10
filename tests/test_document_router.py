import unittest

from embedded_driver_pipeline.document_router import _vision_reason


class DocumentRouterTest(unittest.TestCase):
    def test_long_text_manual_does_not_auto_route_visual_pages(self):
        text = "ESP8266 技术参考手册。引脚说明、GPIO 功能、寄存器说明、接口说明。"
        self.assertEqual(_vision_reason("uploads/esp8266-technical_reference_cn.pdf", text, page_count=36, filename_hint=False), "")

    def test_short_schematic_like_pdf_routes_to_vision(self):
        text = "VCC GND VDD VSS SCL SDA MISO MOSI TX RX PA0 PA1 PA2 PA3 PA4 PA5"
        self.assertEqual(_vision_reason("uploads/board.pdf", text, page_count=1, filename_hint=False), "short PDF with schematic-like nets")


if __name__ == "__main__":
    unittest.main()
