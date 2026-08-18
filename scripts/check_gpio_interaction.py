#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


TEXT_SUFFIXES = {".c", ".h", ".cpp", ".hpp", ".cc", ".hh", ".mk", ".mak", ""}
SKIP_DIRS = {".git", "build", "Debug", "Release", ".embedded_agent_codegen", "__pycache__"}
VENDOR_DIRS = {"Drivers", "Middlewares", "ThirdParty", "CMSIS", "STM32Cube_FW"}
BUTTON_TOKENS = ("button", "key", "按键", "用户键", "KEY_PIN", "BUTTON_PIN", "[BUTTON]")
SCAN_CALLS = (
    "key_scan",
    "button_scan",
    "Button_Scan",
    "key_task",
    "button_task",
    "Button_Task",
    "key_tick",
    "button_tick",
    "Button_Tick",
)
BUTTON_EVENT_MARKERS = ("BUTTON_EVENT", "KEY_EVENT", "[BUTTON]", "event=press", "event=long")
BUTTON_BLOCKING_ACTION = re.compile(
    r"\b(?P<name>"
    r"HAL_Delay|"
    r"HAL_UART_(?:Transmit|Receive)\w*|"
    r"ESP8266_(?:Reset|Send|Connect|ExitTransparent)\w*|"
    r"WiFi_(?:Send|Connect|Reset|Start)\w*|"
    r"AT_(?:Send|Command)\w*|"
    r"OLED_(?:Refresh|Update)\w*|"
    r"SSD1306_UpdateScreen"
    r")\s*\("
)
REQUEST_ACTION_HINT = re.compile(r"(Request|Schedule|Post|Flag)", re.IGNORECASE)


def _iter_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        if any(part in VENDOR_DIRS for part in rel_parts):
            continue
        if path.is_file() and (path.suffix in TEXT_SUFFIXES or path.name == "Makefile"):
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


def _project_mentions_button(root: Path, files: list[Path], texts: dict[Path, str]) -> bool:
    for path in files:
        rel = path.relative_to(root).as_posix().lower()
        text = texts[path]
        if "button" in rel or re.search(r"(^|[/_-])key([._/-]|$)", rel):
            return True
        if any(token in text for token in BUTTON_TOKENS):
            return True
    return False


def _is_function_definition(line: str, name: str) -> bool:
    return bool(
        re.match(
            rf"\s*(?:extern\s+)?(?:static\s+)?(?:bool|void|int|uint8_t|uint32_t)\s+{re.escape(name)}\s*\([^)]*\)\s*(?:;|\{{|$)",
            line,
        )
    )


def _find_scan_call_sites(root: Path, files: list[Path], texts: dict[Path, str]) -> list[dict[str, Any]]:
    sites: list[dict[str, Any]] = []
    call_pattern = re.compile(r"\b(" + "|".join(re.escape(name) for name in SCAN_CALLS) + r")\s*\(")
    for path in files:
        if path.suffix not in {".c", ".cpp", ".cc"}:
            continue
        current_case = ""
        for line_no, line in enumerate(texts[path].splitlines(), start=1):
            case_match = re.match(r"\s*case\s+([^:]+):", line)
            if case_match:
                current_case = case_match.group(1).strip()
            elif re.match(r"\s*default\s*:", line):
                current_case = "default"
            for match in call_pattern.finditer(line):
                name = match.group(1)
                if _is_function_definition(line, name):
                    continue
                sites.append(
                    {
                        "path": path,
                        "line": line_no,
                        "name": name,
                        "case": current_case,
                        "snippet": line,
                    }
                )
    return sites


def _find_button_blocking_action_sites(files: list[Path], texts: dict[Path, str]) -> list[dict[str, Any]]:
    sites: list[dict[str, Any]] = []
    for path in files:
        if path.suffix not in {".c", ".cpp", ".cc"}:
            continue
        lines = texts[path].splitlines()
        for idx, line in enumerate(lines):
            if not any(marker in line for marker in BUTTON_EVENT_MARKERS):
                continue
            window = "\n".join(lines[idx : min(len(lines), idx + 12)])
            for match in BUTTON_BLOCKING_ACTION.finditer(window):
                name = match.group("name")
                if REQUEST_ACTION_HINT.search(name):
                    continue
                sites.append(
                    {
                        "path": path,
                        "line": idx + 1,
                        "name": name,
                        "snippet": line,
                    }
                )
                break
    return sites


def _extract_pin_macros(text: str) -> list[str]:
    pins: list[str] = []
    for macro in ("KEY_PIN", "BUTTON_PIN", "USER_KEY_PIN", "USER_BUTTON_PIN"):
        match = re.search(rf"#define\s+{macro}\s+(GPIO_PIN_\d+)", text)
        if match and match.group(1) not in pins:
            pins.append(match.group(1))
    return pins


def _has_gpio_input_init(pin: str, texts: dict[Path, str]) -> bool:
    pin_line = re.compile(rf"GPIO_InitStruct\.Pin\s*=\s*{re.escape(pin)}\s*;")
    mode_line = re.compile(r"GPIO_InitStruct\.Mode\s*=\s*(GPIO_MODE_INPUT|GPIO_MODE_IT_[A-Z_]+)\s*;")
    for text in texts.values():
        lines = text.splitlines()
        for idx, line in enumerate(lines):
            if not pin_line.search(line):
                continue
            window = "\n".join(lines[idx : min(len(lines), idx + 8)])
            if mode_line.search(window):
                return True
    return False


def _scan(root: Path) -> dict[str, Any]:
    files = _iter_files(root)
    texts = {path: _read_text(path) for path in files}
    findings: list[dict[str, Any]] = []

    if not _project_mentions_button(root, files, texts):
        return {
            "ok": True,
            "project": str(root),
            "enabled": False,
            "finding_count": 0,
            "findings": [],
        }

    combined = "\n".join(texts.values())
    first_file = next(iter(files), root)

    if "[BUTTON]" not in combined:
        findings.append(
            _finding(
                first_file,
                root,
                1,
                "missing_button_log",
                "需求包含按键/GPIO 输入交互时，按键事件必须输出稳定 `[BUTTON]` 日志，便于自动交互验证",
                "button/key interaction",
            )
        )

    main_candidates = [root / "Core" / "Src" / "main.c", root / "Src" / "main.c"]
    main_text = "\n".join(_read_text(path) for path in main_candidates if path.exists())
    if "Driver_Tick(" in combined and "Driver_Tick(" not in main_text:
        findings.append(
            _finding(
                next((path for path in main_candidates if path.exists()), first_file),
                root,
                1,
                "driver_tick_not_in_main_loop",
                "存在 Driver_Tick 入口但 main 主循环未调用，按键轮询和业务状态机可能不会运行",
                "Driver_Tick",
            )
        )

    sites = _find_scan_call_sites(root, files, texts)
    if not sites:
        findings.append(
            _finding(
                first_file,
                root,
                1,
                "missing_button_scan_call",
                "需求包含按键/GPIO 输入交互，但未发现按键扫描/任务函数调用",
                "key_scan/button_scan",
            )
        )
    else:
        gated_sites = [
            site
            for site in sites
            if site["case"] and re.search(r"(RUNNING|CONNECTED|ACTIVE|LINKED)", site["case"], re.IGNORECASE)
        ]
        ungated_sites = [site for site in sites if not site["case"]]
        stateful_waiting = bool(re.search(r"(WAIT|INIT|CONNECT|CLIENT)", combined, re.IGNORECASE))
        if sites and gated_sites and not ungated_sites and stateful_waiting:
            site = gated_sites[0]
            findings.append(
                _finding(
                    site["path"],
                    root,
                    site["line"],
                    "button_scan_state_gated",
                    "按键扫描被放在运行/连接态分支内；本地 GPIO 输入应在主循环每轮或统一 tick 中持续扫描，不能被网络/协议状态阻塞",
                    site["snippet"],
                )
            )

    blocking_action_sites = _find_button_blocking_action_sites(files, texts)
    if blocking_action_sites:
        site = blocking_action_sites[0]
        findings.append(
            _finding(
                site["path"],
                root,
                site["line"],
                "button_event_calls_blocking_flow",
                f"按键事件附近直接调用了可能阻塞的 {site['name']}；按键路径只应投递请求或更新状态，耗时动作交给独立状态机",
                site["snippet"],
            )
        )

    board_config_text = "\n".join(texts[path] for path in files if path.name == "board_config.h")
    for pin in _extract_pin_macros(board_config_text):
        if not _has_gpio_input_init(pin, texts):
            findings.append(
                _finding(
                    first_file,
                    root,
                    1,
                    "missing_gpio_input_init",
                    f"发现按键宏 {pin}，但未在工程中找到对应 GPIO 输入或 EXTI 初始化",
                    pin,
                )
            )

    return {
        "ok": not findings,
        "project": str(root),
        "enabled": True,
        "finding_count": len(findings),
        "findings": findings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="检查按键/GPIO 输入交互是否可靠接入主循环和日志")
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
