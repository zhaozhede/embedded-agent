#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


TEXT_SUFFIXES = {".c", ".h", ".cpp", ".hpp", ".cc", ".hh"}
SKIP_DIRS = {".git", "build", "Debug", "Release", ".embedded_agent_codegen", "__pycache__"}
VENDOR_DIRS = {"Drivers", "Middlewares", "ThirdParty", "CMSIS", "STM32Cube_FW"}


def _iter_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        if any(part in VENDOR_DIRS for part in rel_parts):
            continue
        if path.is_file() and path.suffix in TEXT_SUFFIXES:
            files.append(path)
    return sorted(files)


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _finding(path: Path, root: Path, line_no: int, kind: str, message: str, snippet: str) -> dict[str, Any]:
    return {
        "path": path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path),
        "line": line_no,
        "kind": kind,
        "message": message,
        "snippet": snippet.strip()[:180],
    }


def _line_of(text: str, pattern: str) -> tuple[int, str]:
    regex = re.compile(pattern, re.MULTILINE | re.DOTALL)
    match = regex.search(text)
    if not match:
        return 1, ""
    line_no = text[: match.start()].count("\n") + 1
    line = text.splitlines()[line_no - 1] if text.splitlines() and line_no <= len(text.splitlines()) else match.group(0)
    return line_no, line


def _scan(root: Path) -> dict[str, Any]:
    files = _iter_files(root)
    texts = {path: _read_text(path) for path in files}
    combined = "\n".join(texts.values())
    findings: list[dict[str, Any]] = []

    uses_ipd = "+IPD" in combined or "AT_RESP_IPD_PREFIX" in combined
    uses_tcp_multi_link = "AT+CIPMUX=1" in combined or "CIPMUX=1" in combined or "AT+CIPSERVER" in combined
    if not (uses_ipd or uses_tcp_multi_link):
        return {
            "ok": True,
            "project": str(root),
            "enabled": False,
            "finding_count": 0,
            "findings": [],
        }

    for path, text in texts.items():
        if uses_ipd and _looks_line_based_ipd_parser(text):
            line_no, line = _line_of(text, r"\+IPD|AT_RESP_IPD_PREFIX|line_starts_with\s*\([^)]*IPD")
            findings.append(
                _finding(
                    path,
                    root,
                    line_no,
                    "ipd_line_based_parser",
                    "ESP8266 `+IPD,<link>,<len>:<payload>` 是长度前缀字节流，不能等待 `\\n` 后再按文本行解析；否则第一包可能停在行缓冲里，表现为连续发送两次才生效。",
                    line or "+IPD",
                )
            )
            break

    for path, text in texts.items():
        if (uses_tcp_multi_link or uses_ipd) and _uses_zero_as_no_link(text):
            line_no, line = _line_of(text, r"(0\s*[=)]\s*无连接|无连接|link\s*>\s*0|client_link_id\s*==\s*0|client_link_id\s*=\s*0)")
            findings.append(
                _finding(
                    path,
                    root,
                    line_no,
                    "link_id_zero_sentinel",
                    "ESP8266 多连接模式合法 link_id 包含 0，不能用 0 表示无连接；应使用 0xFF/负值/valid 标志，否则首个客户端或通知发送会被误判。",
                    line,
                )
            )
            break

    for path, text in texts.items():
        if uses_ipd and _ipd_callback_drops_non_running_state(text):
            line_no, line = _line_of(text, r"esp_on_ipd_frame|g_app_state\s*!=\s*[A-Za-z0-9_]*RUNNING|return\s*;")
            findings.append(
                _finding(
                    path,
                    root,
                    line_no,
                    "ipd_first_frame_state_gate",
                    "收到首个 `+IPD` 时必须同时记录客户端并处理该 payload，不能因为当前仍是 WAIT_CLIENT/未进入 RUNNING 就直接丢弃首帧。",
                    line,
                )
            )
            break

    return {
        "ok": not findings,
        "project": str(root),
        "enabled": True,
        "finding_count": len(findings),
        "findings": findings,
    }


def _looks_line_based_ipd_parser(text: str) -> bool:
    if "+IPD" not in text and "AT_RESP_IPD_PREFIX" not in text:
        return False
    newline_parser = bool(re.search(r"ch\s*==\s*'\\n'|\\n['\"]", text))
    line_buffer = bool(re.search(r"line|g_at_line|AT_LINE_BUF|strstr\s*\(", text, re.IGNORECASE))
    ipd_checked_from_line = bool(
        re.search(r"line_starts_with\s*\([^)]*(?:IPD|AT_RESP_IPD_PREFIX)|strstr\s*\([^)]*(?:\+IPD|AT_RESP_IPD_PREFIX)", text)
    )
    return newline_parser and line_buffer and ipd_checked_from_line


def _uses_zero_as_no_link(text: str) -> bool:
    if "link" not in text.lower() and "client" not in text.lower():
        return False
    return bool(
        re.search(r"(?:link_id|client_link_id|current_link_id)\s*=\s*0\s*;", text)
        and re.search(r"0\s*(?:表示|=)\s*无连接|无连接|link\s*>\s*0|(?:link_id|client_link_id)\s*==\s*0", text)
    )


def _ipd_callback_drops_non_running_state(text: str) -> bool:
    if "esp_on_ipd_frame" not in text and "ipd" not in text.lower():
        return False
    return bool(re.search(r"g_app_state\s*!=\s*[A-Za-z0-9_]*RUNNING\s*\)\s*return\s*;", text))


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 AT/串口长度前缀协议的常见首帧丢失问题")
    parser.add_argument("project", nargs="?", default=".", help="STM32 工程目录")
    parser.add_argument("--out", help="报告输出路径")
    args = parser.parse_args()

    root = Path(args.project).resolve()
    report = _scan(root)
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
