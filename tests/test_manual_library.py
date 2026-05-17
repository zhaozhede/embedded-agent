import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from embedded_driver_pipeline.manual_library import (
    list_manuals,
    parse_manual,
    save_manual_upload,
    search_manual_chunks,
    search_project_manuals,
    selected_manual_catalog_for_project,
    sync_project_manuals,
)
from embedded_driver_pipeline.manual_parser_bridge import ManualParseResult
from embedded_driver_pipeline.project_workspace import create_project, list_project_files, update_metadata


class ManualLibraryTest(unittest.TestCase):
    def test_manual_upload_parse_and_project_selection(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            manual_root = root / "manual_library"
            project_root = root / "user_file"

            manual = save_manual_upload(manual_root, "esp8266 manual.pdf", b"%PDF manual")
            self.assertEqual(manual["status"], "uploaded")
            self.assertEqual(len(list_manuals(manual_root)), 1)

            parsed_dir = manual_root / manual["manual_id"] / "parsed"
            parsed_dir.mkdir(parents=True)
            (parsed_dir / "chunks.jsonl").write_text(
                '{"chunk_id":"c1","page_start":8,"section_title":"AT Commands","text":"AT command table"}\n'
                '{"chunk_id":"c2","page_start":25,"section_title":"设置波特率：AT+CIOBAUD","text":"AT+CIOBAUD=<rate> 默认波特率是9600"}\n',
                encoding="utf-8",
            )
            result = ManualParseResult(
                output_dir=parsed_dir,
                chunks=(
                    {"id": "c1", "page": 8, "title": "AT Commands", "text": "AT command table"},
                    {"id": "c2", "page": 25, "title": "设置波特率：AT+CIOBAUD", "text": "AT+CIOBAUD=<rate> 默认波特率是9600"},
                ),
                summary={"result": {"total_pages": 26}},
            )

            with patch("embedded_driver_pipeline.manual_library.parse_manual_pdf_to_dir", return_value=result):
                parsed = parse_manual(manual_root, manual["manual_id"])

            self.assertEqual(parsed["status"], "parsed")
            self.assertEqual(parsed["chunk_count"], 2)

            workspace = create_project(project_root, "demo")
            update_metadata(workspace, {"manual_ids": [manual["manual_id"]]})
            sync_project_manuals(workspace, manual_root, [manual["manual_id"]])
            selected = workspace.root / "derived" / "selected_manuals.md"

            self.assertTrue(selected.exists())
            selected_text = selected.read_text(encoding="utf-8")
            self.assertIn("已选手册索引", selected_text)
            self.assertIn("设置波特率：AT+CIOBAUD", selected_text)
            self.assertNotIn("默认波特率是9600", selected_text)
            self.assertIn("derived/selected_manuals.md", [item["path"] for item in list_project_files(workspace)])
            catalog = selected_manual_catalog_for_project(workspace, manual_root)
            self.assertIn("设置波特率：AT+CIOBAUD", "\n".join(catalog[0]["topics"]))
            hits = search_project_manuals(workspace, manual_root, "ESP8266 默认波特率 AT+CIOBAUD")
            self.assertTrue(hits)
            self.assertIn("默认波特率是9600", hits[0]["text"])

    def test_manual_search_repairs_low_quality_page_with_page_ocr(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            manual_root = root / "manual_library"
            manual = save_manual_upload(manual_root, "esp8266 manual.pdf", b"%PDF manual")
            manual_dir = manual_root / manual["manual_id"]
            parsed_dir = manual_dir / "parsed"
            parsed_dir.mkdir(parents=True)
            (parsed_dir / "parse_report.json").write_text(
                '{"status":"parsed","total_pages":26,"parsed_pages":26,"low_quality_pages":[22]}\n',
                encoding="utf-8",
            )
            (parsed_dir / "chunks.jsonl").write_text(
                '{"chunk_id":"c22","page_start":22,"section_title":"配置为服务器：","text":"ESP8266WIFI 模块 22 3.4.7 配置为服务器："}\n',
                encoding="utf-8",
            )
            initial = ManualParseResult(
                output_dir=parsed_dir,
                chunks=({"id": "c22", "page": 22, "title": "配置为服务器：", "text": "ESP8266WIFI 模块 22"},),
                summary={},
            )
            with patch("embedded_driver_pipeline.manual_library.parse_manual_pdf_to_dir", return_value=initial):
                parse_manual(manual_root, manual["manual_id"])

            doc_id = manual["sha256"][:16]
            pages_dir = manual_root / ".parser_data" / "library" / doc_id / "pages"
            pages_dir.mkdir(parents=True)
            page_json = pages_dir / "page_022.json"
            page_json.write_text(
                '{"page":22,"needs_vision":true,"needs_page_ocr":true,"markdown":"ESP8266WIFI 模块 22","figures":[]}\n',
                encoding="utf-8",
            )

            def repair_side_effect(*args, **kwargs):
                self.assertEqual(kwargs.get("ocr_pages"), (22,))
                (parsed_dir / "chunks.jsonl").write_text(
                    '{"chunk_id":"c22","page_start":22,"section_title":"配置为服务器：","text":"AT+CIPSERVER=<mode>[,<port>] 开启 TCP 服务器"}\n',
                    encoding="utf-8",
                )
                page_json.write_text(
                    '{"page":22,"needs_vision":true,"needs_page_ocr":true,"markdown":"AT+CIPSERVER=<mode>[,<port>]","figures":[],"page_ocr_result":{"status":"parsed","text_markdown":"AT+CIPSERVER=<mode>[,<port>]"}}\n',
                    encoding="utf-8",
                )
                return ManualParseResult(
                    output_dir=parsed_dir,
                    chunks=(
                        {
                            "id": "c22",
                            "page": 22,
                            "title": "配置为服务器：",
                            "text": "AT+CIPSERVER=<mode>[,<port>] 开启 TCP 服务器",
                        },
                    ),
                    summary={},
                )

            with patch("embedded_driver_pipeline.manual_library.parse_manual_pdf_to_dir", side_effect=repair_side_effect) as repair:
                hits = search_manual_chunks(manual_root, [manual["manual_id"]], "AT+CIPSERVER 服务器", limit=3)

            self.assertTrue(repair.called)
            self.assertTrue(hits)
            self.assertIn("AT+CIPSERVER", hits[0]["text"])


if __name__ == "__main__":
    unittest.main()
