import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from embedded_driver_pipeline.manual_library import (
    list_manuals,
    parse_manual,
    save_manual_upload,
    sync_project_manuals,
)
from embedded_driver_pipeline.manual_parser_bridge import ManualParseResult
from embedded_driver_pipeline.project_workspace import create_project, list_project_files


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
                '{"chunk_id":"c1","page_start":8,"section_title":"AT Commands","text":"AT command table"}\n',
                encoding="utf-8",
            )
            result = ManualParseResult(
                output_dir=parsed_dir,
                chunks=({"id": "c1", "page": 8, "title": "AT Commands", "text": "AT command table"},),
                summary={"result": {"total_pages": 26}},
            )

            with patch("embedded_driver_pipeline.manual_library.parse_manual_pdf_to_dir", return_value=result):
                parsed = parse_manual(manual_root, manual["manual_id"])

            self.assertEqual(parsed["status"], "parsed")
            self.assertEqual(parsed["chunk_count"], 1)

            workspace = create_project(project_root, "demo")
            sync_project_manuals(workspace, manual_root, [manual["manual_id"]])
            selected = workspace.root / "derived" / "selected_manuals.md"

            self.assertTrue(selected.exists())
            self.assertIn("AT command table", selected.read_text(encoding="utf-8"))
            self.assertIn("derived/selected_manuals.md", [item["path"] for item in list_project_files(workspace)])


if __name__ == "__main__":
    unittest.main()
