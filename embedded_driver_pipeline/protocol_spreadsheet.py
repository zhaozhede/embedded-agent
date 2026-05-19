from __future__ import annotations

import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any
from xml.etree import ElementTree as ET

from .json_tools import dumps_pretty


SPREADSHEET_SUFFIXES = {".xlsx", ".xlsm", ".xltx"}
SCHEMA_VERSION = 3

PROTOCOL_HIGHLIGHT_KEYWORDS = (
    "数据帧基础格式",
    "帧格式",
    "帧头",
    "包头",
    "长度",
    "功能字",
    "校验",
    "校验位",
    "crc",
    "xor",
    "小端",
    "大端",
    "波特率",
    "输出频率",
    "频率",
    "默认返回频率",
    "加速度",
    "角速度",
    "角度",
    "原始数据",
    "imu",
    "uart",
    "串口",
    "i2c从机地址",
    "从机地址",
    "0x7e",
    "0x23",
    "黄色",
)

_NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
_REL_WORKSHEET = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"

_INDEXED_COLORS = {
    0: "000000",
    1: "FFFFFF",
    2: "FF0000",
    3: "00FF00",
    4: "0000FF",
    5: "FFFF00",
    6: "FF00FF",
    7: "00FFFF",
    8: "000000",
    9: "FFFFFF",
    10: "FF0000",
    11: "00FF00",
    12: "0000FF",
    13: "FFFF00",
    14: "FF00FF",
    15: "00FFFF",
    16: "800000",
    17: "008000",
    18: "000080",
    19: "808000",
    20: "800080",
    21: "008080",
    22: "C0C0C0",
    23: "808080",
}


@dataclass(frozen=True)
class SpreadsheetParseResult:
    markdown_path: Path
    manifest_path: Path
    manifest: dict[str, Any]
    markdown: str


def parse_protocol_spreadsheet_to_dir(source_path: Path, output_dir: Path) -> SpreadsheetParseResult:
    """Parse an OOXML spreadsheet into explicit protocol knowledge files.

    The parser intentionally uses only the Python standard library so project
    initialization does not need openpyxl/pandas or system-wide dependencies.
    """
    source_path = Path(source_path)
    if source_path.suffix.lower() not in SPREADSHEET_SUFFIXES:
        raise ValueError(f"unsupported spreadsheet: {source_path.name}")

    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = parse_protocol_spreadsheet(source_path)
    markdown = protocol_spreadsheet_markdown(manifest)

    stem = _safe_stem(source_path.stem)
    markdown_path = output_dir / f"{stem}.protocol.md"
    manifest_path = output_dir / f"{stem}.protocol.json"
    markdown_path.write_text(markdown, encoding="utf-8")
    manifest_path.write_text(dumps_pretty(manifest), encoding="utf-8")
    return SpreadsheetParseResult(
        markdown_path=markdown_path,
        manifest_path=manifest_path,
        manifest=manifest,
        markdown=markdown,
    )


def parse_protocol_spreadsheet(source_path: Path) -> dict[str, Any]:
    source_path = Path(source_path)
    with zipfile.ZipFile(source_path) as workbook:
        shared_strings = _read_shared_strings(workbook)
        style_fills = _read_style_fills(workbook)
        sheets = _read_workbook_sheets(workbook)
        color_ids: dict[str, str] = {}
        parsed_sheets = [
            _read_sheet(workbook, sheet, shared_strings=shared_strings, style_fills=style_fills, color_ids=color_ids)
            for sheet in sheets
        ]

    color_legend = _color_legend(parsed_sheets)
    protocol_highlights = _protocol_highlights(parsed_sheets)
    return {
        "schema_version": SCHEMA_VERSION,
        "source_filename": source_path.name,
        "parser": "embedded-agent protocol_spreadsheet",
        "notes": [
            "本文件由本地 Excel 解析器生成，保留单元格文本、位置、合并单元格和背景色。",
            "颜色只作为结构化事实记录；颜色业务含义以表格备注或需求对话中的确认说明为准。",
        ],
        "color_legend": color_legend,
        "protocol_highlights": protocol_highlights,
        "sheets": parsed_sheets,
    }


def protocol_spreadsheet_markdown(manifest: dict[str, Any]) -> str:
    lines = [
        "# Excel 通信协议解析",
        "",
        f"- 源文件: {manifest.get('source_filename', '-')}",
        f"- 解析器: {manifest.get('parser', '-')}",
        "- 说明: 背景色已转成显式颜色字段；代码生成时不得丢失颜色表示的数据段语义。",
        "- 规则: 如果颜色含义在表格备注中有说明，以备注为准；如果备注不完整，应在需求对话中确认。",
        "",
        "## 颜色图例",
        "",
    ]
    legend = manifest.get("color_legend") or []
    if legend:
        lines.extend(["| 颜色ID | RGB | 颜色名 | 单元格数 | 示例 |", "|---|---|---|---:|---|"])
        for item in legend:
            samples = "；".join(str(value) for value in item.get("samples", [])[:4])
            lines.append(
                f"| {item.get('id', '')} | {item.get('rgb', '')} | {item.get('name', '')} | {item.get('count', 0)} | {_md_cell(samples)} |"
            )
    else:
        lines.append("未发现带背景色的非空单元格。")
    lines.append("")

    highlights = manifest.get("protocol_highlights") or []
    lines.extend(["## 协议要点", ""])
    if highlights:
        lines.extend(["| 工作表 | 行 | 颜色 | 内容 |", "|---|---:|---|---|"])
        for item in highlights[:80]:
            lines.append(
                f"| {_md_cell(item.get('sheet', ''))} | {item.get('row', '')} | "
                f"{_md_cell('；'.join(str(value) for value in item.get('colors', [])))} | "
                f"{_md_cell(item.get('text', ''))} |"
            )
    else:
        lines.append("未自动识别协议关键行。")
    lines.append("")

    for sheet in manifest.get("sheets", []):
        lines.extend(_sheet_markdown(sheet))

    return "\n".join(lines).rstrip() + "\n"


def _protocol_highlights(sheets: list[dict[str, Any]], limit: int = 80) -> list[dict[str, Any]]:
    highlights: list[dict[str, Any]] = []
    seen: set[tuple[str, int, str]] = set()
    for sheet in sheets:
        sheet_name = str(sheet.get("name") or "")
        for row in sheet.get("rows", []):
            cells = row.get("cells", [])
            values = [str(cell.get("value") or "").strip() for cell in cells if str(cell.get("value") or "").strip()]
            if not values:
                continue
            row_text = " | ".join(values)
            lower = row_text.lower()
            if not any(keyword.lower() in lower for keyword in PROTOCOL_HIGHLIGHT_KEYWORDS):
                continue
            row_no = int(row.get("row") or 0)
            key = (sheet_name, row_no, row_text[:200])
            if key in seen:
                continue
            seen.add(key)
            colors = []
            refs = []
            for cell in cells:
                refs.append(str(cell.get("ref") or ""))
                color = cell.get("fill_color") or {}
                if color:
                    color_text = " ".join(str(color.get(name) or "") for name in ("id", "rgb", "name")).strip()
                    if color_text and color_text not in colors:
                        colors.append(color_text)
            highlights.append(
                {
                    "sheet": sheet_name,
                    "row": row_no,
                    "refs": [ref for ref in refs if ref],
                    "colors": colors,
                    "text": row_text[:1200],
                }
            )
            if len(highlights) >= limit:
                return highlights
    return highlights


def _sheet_markdown(sheet: dict[str, Any]) -> list[str]:
    lines = [
        f"## 工作表：{sheet.get('name', '-')}",
        "",
        f"- 尺寸: {sheet.get('dimension') or '-'}",
        f"- 有效单元格: {sheet.get('cell_count', 0)}",
        "",
    ]
    merges = sheet.get("merges") or []
    if merges:
        lines.extend(["### 合并单元格", ""])
        for item in merges[:120]:
            lines.append(f"- {item}")
        if len(merges) > 120:
            lines.append(f"- ... 其余 {len(merges) - 120} 项已省略")
        lines.append("")

    rows = sheet.get("rows") or []
    lines.extend(["### 逐行协议内容", ""])
    if not rows:
        lines.extend(["未发现可解析的非空单元格。", ""])
        return lines

    for row in rows:
        lines.append(f"#### 第 {row.get('row')} 行")
        lines.append("")
        lines.extend(["| 单元格 | 颜色 | 内容 |", "|---|---|---|"])
        for cell in row.get("cells", []):
            color = cell.get("fill_color") or {}
            color_text = "-"
            if color:
                color_text = f"{color.get('id', '')} {color.get('rgb', '')} {color.get('name', '')}".strip()
            value = str(cell.get("value", ""))
            if cell.get("merge_range"):
                value = f"{value}\n\n合并范围: {cell['merge_range']}".strip()
            lines.append(f"| {cell.get('ref', '')} | {_md_cell(color_text)} | {_md_cell(value)} |")
        lines.append("")
    return lines


def _read_workbook_sheets(workbook: zipfile.ZipFile) -> list[dict[str, str]]:
    root = _xml_root(workbook.read("xl/workbook.xml"))
    rels = _workbook_relationships(workbook)
    sheets = []
    for sheet in root.findall(f".//{{{_NS_MAIN}}}sheet"):
        rel_id = sheet.attrib.get(f"{{{_NS_REL}}}id", "")
        target = rels.get(rel_id, "")
        if not target:
            continue
        target_path = _xl_target_path(target)
        sheets.append(
            {
                "name": sheet.attrib.get("name", f"sheet{len(sheets) + 1}"),
                "sheet_id": sheet.attrib.get("sheetId", ""),
                "path": target_path,
            }
        )
    return sheets


def _workbook_relationships(workbook: zipfile.ZipFile) -> dict[str, str]:
    try:
        root = _xml_root(workbook.read("xl/_rels/workbook.xml.rels"))
    except KeyError:
        return {}
    rels = {}
    for rel in root.findall(f".//{{{_NS_PKG_REL}}}Relationship"):
        if rel.attrib.get("Type") == _REL_WORKSHEET:
            rels[rel.attrib.get("Id", "")] = rel.attrib.get("Target", "")
    return rels


def _xl_target_path(target: str) -> str:
    value = target.lstrip("/")
    if value.startswith("xl/"):
        return value
    return str(PurePosixPath("xl") / value)


def _read_shared_strings(workbook: zipfile.ZipFile) -> list[str]:
    try:
        root = _xml_root(workbook.read("xl/sharedStrings.xml"))
    except KeyError:
        return []
    values = []
    for item in root.findall(f".//{{{_NS_MAIN}}}si"):
        parts = [node.text or "" for node in item.findall(f".//{{{_NS_MAIN}}}t")]
        values.append("".join(parts))
    return values


def _read_style_fills(workbook: zipfile.ZipFile) -> dict[int, dict[str, str]]:
    try:
        root = _xml_root(workbook.read("xl/styles.xml"))
    except KeyError:
        return {}

    fills: list[dict[str, str]] = []
    fills_root = root.find(f"{{{_NS_MAIN}}}fills")
    if fills_root is not None:
        for fill in fills_root.findall(f"{{{_NS_MAIN}}}fill"):
            fills.append(_fill_color(fill))

    style_fills: dict[int, dict[str, str]] = {}
    cell_xfs = root.find(f"{{{_NS_MAIN}}}cellXfs")
    if cell_xfs is not None:
        for style_index, xf in enumerate(cell_xfs.findall(f"{{{_NS_MAIN}}}xf")):
            fill_id = _int_or_none(xf.attrib.get("fillId"))
            if fill_id is None or fill_id >= len(fills):
                continue
            color = fills[fill_id]
            if color:
                style_fills[style_index] = color
    return style_fills


def _fill_color(fill: ET.Element) -> dict[str, str]:
    pattern = fill.find(f"{{{_NS_MAIN}}}patternFill")
    if pattern is None:
        return {}
    pattern_type = pattern.attrib.get("patternType", "")
    if pattern_type in {"none", "gray125"}:
        return {}
    for tag_name in ("fgColor", "bgColor"):
        color = pattern.find(f"{{{_NS_MAIN}}}{tag_name}")
        rgb = _color_rgb(color)
        if rgb:
            return {"rgb": rgb, "name": _color_name(rgb)}
    return {}


def _color_rgb(color: ET.Element | None) -> str:
    if color is None:
        return ""
    rgb = color.attrib.get("rgb", "").strip().upper()
    if rgb:
        rgb = re.sub(r"[^0-9A-F]", "", rgb)
        if len(rgb) == 8:
            rgb = rgb[2:]
        if len(rgb) == 6:
            return f"#{rgb}"
    indexed = _int_or_none(color.attrib.get("indexed"))
    if indexed is not None and indexed in _INDEXED_COLORS:
        return f"#{_INDEXED_COLORS[indexed]}"
    theme = color.attrib.get("theme")
    if theme is not None:
        tint = color.attrib.get("tint")
        return f"theme:{theme}{':' + tint if tint else ''}"
    return ""


def _read_sheet(
    workbook: zipfile.ZipFile,
    sheet: dict[str, str],
    *,
    shared_strings: list[str],
    style_fills: dict[int, dict[str, str]],
    color_ids: dict[str, str],
) -> dict[str, Any]:
    root = _xml_root(workbook.read(sheet["path"]))
    merges = [node.attrib.get("ref", "") for node in root.findall(f".//{{{_NS_MAIN}}}mergeCell") if node.attrib.get("ref")]
    merge_by_ref = _merge_lookup(merges)
    rows: list[dict[str, Any]] = []
    cell_count = 0

    for row in root.findall(f".//{{{_NS_MAIN}}}row"):
        row_cells: list[dict[str, Any]] = []
        for cell in row.findall(f"{{{_NS_MAIN}}}c"):
            ref = cell.attrib.get("r", "")
            value = _cell_value(cell, shared_strings)
            style_id = _int_or_none(cell.attrib.get("s"))
            fill = style_fills.get(style_id, {}) if style_id is not None else {}
            merge_range = merge_by_ref.get(ref, "")
            merge_anchor = merge_range.split(":", 1)[0] if merge_range else ""
            if not value and not fill:
                continue
            if not value and merge_anchor and ref != merge_anchor:
                continue
            fill_color = {}
            if fill:
                rgb = fill.get("rgb", "")
                color_id = color_ids.get(rgb)
                if not color_id:
                    color_id = f"C{len(color_ids) + 1}"
                    color_ids[rgb] = color_id
                fill_color = {"id": color_id, **fill}
            row_cells.append(
                {
                    "ref": ref,
                    "row": _cell_row(ref),
                    "column": _cell_col(ref),
                    "value": value,
                    "style_id": style_id,
                    "fill_color": fill_color,
                    "merge_range": merge_range,
                }
            )
            cell_count += 1
        if row_cells:
            rows.append({"row": _int_or_none(row.attrib.get("r")) or _cell_row(row_cells[0]["ref"]), "cells": row_cells})

    return {
        "name": sheet.get("name", ""),
        "sheet_id": sheet.get("sheet_id", ""),
        "path": sheet.get("path", ""),
        "dimension": _dimension(root),
        "merges": merges,
        "rows": rows,
        "cell_count": cell_count,
    }


def _cell_value(cell: ET.Element, shared_strings: list[str]) -> str:
    cell_type = cell.attrib.get("t", "")
    if cell_type == "inlineStr":
        return "".join(node.text or "" for node in cell.findall(f".//{{{_NS_MAIN}}}t")).strip()
    value_node = cell.find(f"{{{_NS_MAIN}}}v")
    formula_node = cell.find(f"{{{_NS_MAIN}}}f")
    raw = value_node.text if value_node is not None else ""
    raw = raw or ""
    if cell_type == "s":
        index = _int_or_none(raw)
        if index is not None and 0 <= index < len(shared_strings):
            return shared_strings[index].strip()
        return raw.strip()
    if cell_type == "b":
        return "TRUE" if raw == "1" else "FALSE"
    if raw:
        return raw.strip()
    if formula_node is not None and formula_node.text:
        return f"={formula_node.text.strip()}"
    return ""


def _merge_lookup(merges: list[str]) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for merge in merges:
        start, end = _split_range(merge)
        if not start or not end:
            continue
        start_col, start_row = _coord_parts(start)
        end_col, end_row = _coord_parts(end)
        for row in range(start_row, end_row + 1):
            for col_num in range(_col_to_num(start_col), _col_to_num(end_col) + 1):
                lookup[f"{_num_to_col(col_num)}{row}"] = merge
    return lookup


def _color_legend(sheets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_rgb: dict[str, dict[str, Any]] = {}
    for sheet in sheets:
        for row in sheet.get("rows", []):
            for cell in row.get("cells", []):
                color = cell.get("fill_color") or {}
                rgb = color.get("rgb")
                if not rgb:
                    continue
                item = by_rgb.setdefault(
                    rgb,
                    {
                        "id": color.get("id", ""),
                        "rgb": rgb,
                        "name": color.get("name", ""),
                        "count": 0,
                        "samples": [],
                    },
                )
                item["count"] += 1
                value = str(cell.get("value", "")).strip()
                if value and len(item["samples"]) < 6:
                    item["samples"].append(value[:80])
    return sorted(by_rgb.values(), key=lambda item: item.get("id", ""))


def _dimension(root: ET.Element) -> str:
    node = root.find(f"{{{_NS_MAIN}}}dimension")
    return node.attrib.get("ref", "") if node is not None else ""


def _xml_root(data: bytes) -> ET.Element:
    return ET.fromstring(data)


def _split_range(value: str) -> tuple[str, str]:
    parts = value.split(":", 1)
    if len(parts) == 1:
        return parts[0], parts[0]
    return parts[0], parts[1]


def _coord_parts(ref: str) -> tuple[str, int]:
    match = re.match(r"^([A-Z]+)([0-9]+)$", ref.upper())
    if not match:
        return "", 0
    return match.group(1), int(match.group(2))


def _cell_col(ref: str) -> str:
    return _coord_parts(ref)[0]


def _cell_row(ref: str) -> int:
    return _coord_parts(ref)[1]


def _col_to_num(col: str) -> int:
    total = 0
    for char in col:
        total = total * 26 + ord(char.upper()) - ord("A") + 1
    return total


def _num_to_col(value: int) -> str:
    chars = []
    while value:
        value, rem = divmod(value - 1, 26)
        chars.append(chr(ord("A") + rem))
    return "".join(reversed(chars))


def _int_or_none(value: str | None) -> int | None:
    try:
        return int(str(value)) if value is not None and str(value).strip() else None
    except ValueError:
        return None


def _color_name(rgb: str) -> str:
    value = rgb.upper().lstrip("#")
    if not re.fullmatch(r"[0-9A-F]{6}", value):
        return rgb
    r, g, b = int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
    if r > 220 and g > 220 and b < 120:
        return "黄色"
    if r > 200 and g < 140 and b < 140:
        return "红色"
    if r < 150 and g > 180 and b < 150:
        return "绿色"
    if r < 150 and g < 180 and b > 200:
        return "蓝色"
    if r > 200 and g > 200 and b > 200:
        return "浅色"
    if abs(r - g) < 18 and abs(g - b) < 18:
        return "灰色"
    if r > 200 and g > 150 and b < 120:
        return "橙色"
    if r > 180 and b > 180 and g < 160:
        return "紫色"
    return "其他颜色"


def _md_cell(value: Any) -> str:
    text = str(value if value is not None else "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("|", "\\|")
    return "<br>".join(line.strip() for line in text.split("\n"))


def _safe_stem(value: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._-")
    return stem[:80] or "protocol_spreadsheet"


def manifest_preview(manifest: dict[str, Any], *, max_rows: int = 3) -> str:
    payload = {
        "source_filename": manifest.get("source_filename"),
        "color_legend": manifest.get("color_legend", []),
        "sheets": [
            {
                "name": sheet.get("name"),
                "dimension": sheet.get("dimension"),
                "cell_count": sheet.get("cell_count"),
                "sample_rows": sheet.get("rows", [])[:max_rows],
            }
            for sheet in manifest.get("sheets", [])
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)
