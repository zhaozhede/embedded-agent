#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from embedded_driver_pipeline.protocol_spreadsheet import manifest_preview, parse_protocol_spreadsheet_to_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="解析 Excel 通信协议表，保留单元格位置、合并单元格和背景色")
    parser.add_argument("excel", help="Excel 文件路径，支持 .xlsx/.xlsm/.xltx")
    parser.add_argument("--out", default="", help="输出目录，默认写到 ./out/protocol_excel_parse/<文件名>")
    args = parser.parse_args()

    source = Path(args.excel).expanduser().resolve()
    output_dir = Path(args.out).expanduser().resolve() if args.out else Path.cwd() / "out" / "protocol_excel_parse" / source.stem
    result = parse_protocol_spreadsheet_to_dir(source, output_dir)

    print(f"[Excel协议解析] Markdown: {result.markdown_path}")
    print(f"[Excel协议解析] JSON: {result.manifest_path}")
    print("[Excel协议解析] 摘要:")
    print(manifest_preview(result.manifest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
