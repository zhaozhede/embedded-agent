#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


TEXT_SUFFIXES = {".c", ".h", ".cpp", ".hpp", ".cc", ".hh", ".s", ".S", ".ld", ".mk", ".mak", ""}
SKIP_DIRS = {".git", "build", "Debug", "Release", ".embedded_agent_codegen", "__pycache__"}
VENDOR_DIRS = {"Drivers", "Middlewares", "ThirdParty", "CMSIS", "STM32Cube_FW"}
CONTROL_WORDS = {"if", "for", "while", "switch", "return", "sizeof"}
DECLARATION_TYPES = {
    "bool",
    "char",
    "double",
    "float",
    "int",
    "int8_t",
    "int16_t",
    "int32_t",
    "int64_t",
    "long",
    "short",
    "size_t",
    "uint8_t",
    "uint16_t",
    "uint32_t",
    "uint64_t",
    "unsigned",
}


def _read_json(path: Path | None) -> dict[str, Any]:
    if not path or not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _iter_files(root: Path, *, include_vendor: bool = False) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        if not include_vendor and any(part in VENDOR_DIRS for part in rel_parts):
            continue
        if path.is_file() and (path.suffix in TEXT_SUFFIXES or path.name == "Makefile"):
            files.append(path)
    return sorted(files)


def _line_finding(path: Path, root: Path, line_no: int, kind: str, message: str, line: str) -> dict[str, Any]:
    return {
        "path": path.relative_to(root).as_posix(),
        "line": line_no,
        "kind": kind,
        "message": message,
        "snippet": line.strip()[:180],
    }


def _looks_like_vla_declaration(stripped: str) -> bool:
    """Return true for obvious local array declarations with runtime-sized bounds."""
    if "[" not in stripped or "]" not in stripped:
        return False
    if re.search(r"\b(?:if|for|while|switch|return|sizeof)\s*\(", stripped):
        return False
    match = re.search(
        r"(?:^|[;{}])\s*(?:static\s+)?(?:const\s+)?(?:volatile\s+)?"
        r"(?P<type>[A-Za-z_]\w*(?:\s*\*)?)\s+"
        r"(?P<name>[A-Za-z_]\w*)\s*\[(?P<size>[^\]]+)\]\s*(?:=|;|,)",
        stripped,
    )
    if not match:
        return False
    type_name = match.group("type").replace("*", "").strip()
    size_expr = match.group("size").strip()
    if type_name not in DECLARATION_TYPES and not type_name.endswith("_t"):
        return False
    if re.fullmatch(r"(?:0x[0-9A-Fa-f]+|\d+)", size_expr):
        return False
    if re.fullmatch(r"[A-Z][A-Z0-9_]*", size_expr):
        return False
    if "sizeof" in size_expr:
        return False
    return bool(re.search(r"\b[a-z_][A-Za-z0-9_]*\b", size_expr))


def _looks_like_blocking_wait(stripped: str, context_window: str) -> bool:
    if not re.search(r"\bwhile\s*\(", stripped):
        return False
    text = f"{stripped}\n{context_window}"
    if "__HAL_DMA_GET_COUNTER" in text:
        return True
    if re.search(r"\bHAL_GetTick\s*\(\s*\)\s*-\s*[A-Za-z_]\w*\s*[<>=]", text):
        return True
    if re.search(r"\b[A-Za-z_]\w*\s*-\s*HAL_GetTick\s*\(\s*\)", text):
        return True
    if re.search(r"\bHAL_(UART|I2C|SPI|DMA|FLASH|RCC)_(GetState|PollFor|Transmit|Receive)\b", text):
        return True
    if re.search(r"\b(__HAL_[A-Z0-9_]+_GET_FLAG|LL_[A-Z0-9_]+_IsActiveFlag|LL_[A-Z0-9_]+_IsReady)\b", text):
        return True
    return False


def _scan_file(path: Path, root: Path, budget: dict[str, Any]) -> list[dict[str, Any]]:
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return []
    findings: list[dict[str, Any]] = []
    malloc_allowed = bool(budget.get("malloc_allowed", False))
    scanf_allowed = bool(budget.get("scanf_allowed", False))
    printf_float_allowed = bool(budget.get("printf_float_allowed", False))
    recursion_allowed = bool(budget.get("recursion_allowed", False))
    vla_allowed = bool(budget.get("vla_allowed", False))
    context = ""
    brace_depth = 0
    function_name = ""
    function_calls: dict[str, list[int]] = {}
    function_defs: dict[str, int] = {}

    for idx, line in enumerate(lines, start=1):
        stripped = re.sub(r"//.*", "", line)
        context_window = "\n".join(re.sub(r"//.*", "", item) for item in lines[idx : min(len(lines), idx + 8)])
        is_definition_line = False
        if re.match(r"\s*(?:static\s+)?(?:inline\s+)?(?:[A-Za-z_]\w*[\s\*]+)+([A-Za-z_]\w*)\s*\([^;]*\)\s*\{", stripped):
            match = re.match(r"\s*(?:static\s+)?(?:inline\s+)?(?:[A-Za-z_]\w*[\s\*]+)+([A-Za-z_]\w*)\s*\([^;]*\)\s*\{", stripped)
            function_name = match.group(1) if match else ""
            if function_name in CONTROL_WORDS:
                function_name = ""
                continue
            function_defs[function_name] = idx
            context = "isr" if ("IRQHandler" in function_name or "Callback" in function_name) else "function"
            brace_depth = stripped.count("{") - stripped.count("}")
            is_definition_line = True
        elif brace_depth > 0:
            brace_depth += stripped.count("{") - stripped.count("}")
            if brace_depth <= 0:
                context = ""
                function_name = ""

        for called in re.findall(r"\b([A-Za-z_]\w*)\s*\(", stripped):
            if called not in CONTROL_WORDS and function_name:
                if is_definition_line and called == function_name:
                    continue
                function_calls.setdefault(function_name, []).append(idx)

        if not malloc_allowed and re.search(r"\b(malloc|calloc|realloc|free)\s*\(", stripped):
            findings.append(_line_finding(path, root, idx, "dynamic_memory", "默认禁止动态内存", line))
        if not scanf_allowed and re.search(r"\b(f?scanf|sscanf)\s*\(", stripped):
            findings.append(_line_finding(path, root, idx, "scanf", "默认禁止 scanf 系列函数", line))
        if not printf_float_allowed and "_printf_float" in stripped:
            findings.append(_line_finding(path, root, idx, "printf_float", "默认禁止 printf float 支持", line))
        if re.search(r"\b(HAL_Delay)\s*\(", stripped):
            findings.append(_line_finding(path, root, idx, "blocking_delay", "禁止在生成工程中保留阻塞式 HAL_Delay", line))
        if _looks_like_blocking_wait(stripped, context_window):
            findings.append(_line_finding(path, root, idx, "blocking_wait", "禁止在业务路径中用 while 忙等外设、DMA、tick 超时或 HAL 状态；应改为状态机分步推进", line))
        if re.search(r"\b(TODO|FIXME|stub|fake success|假成功|空实现)\b", stripped, re.IGNORECASE):
            findings.append(_line_finding(path, root, idx, "placeholder", "禁止 TODO/FIXME/空实现/假成功占位", line))
        if re.search(r"\b(sprintf|strcpy|strcat|gets)\s*\(", stripped):
            findings.append(_line_finding(path, root, idx, "unsafe_string", "禁止无界字符串函数", line))
        if context == "isr" and re.search(r"\b(printf|HAL_UART_Transmit)\s*\(", stripped):
            findings.append(_line_finding(path, root, idx, "blocking_in_isr", "ISR/callback 中禁止 printf 或阻塞 UART", line))
        if context == "isr" and re.search(r"\b[A-Za-z_]\w*Callback\s*\(", stripped):
            findings.append(_line_finding(path, root, idx, "manual_callback_in_isr", "IRQ handler 中不要手动调用业务/HAL callback，应交给 HAL_xxx_IRQHandler 或只投递事件", line))
        if not vla_allowed and path.suffix in {".c", ".cpp", ".cc"} and _looks_like_vla_declaration(stripped):
            findings.append(_line_finding(path, root, idx, "vla_candidate", "疑似 VLA，默认禁止可变长数组", line))

    if not recursion_allowed:
        for name, def_line in function_defs.items():
            if name in function_calls:
                findings.append(_line_finding(path, root, def_line, "recursion_candidate", f"疑似递归调用：{name}", lines[def_line - 1]))
    return findings


def _scan_project_consistency(root: Path, files: list[Path]) -> list[dict[str, Any]]:
    snippets: list[tuple[Path, str]] = []
    for path in files:
        try:
            snippets.append((path, path.read_text(encoding="utf-8", errors="ignore")))
        except OSError:
            continue
    combined = "\n".join(text for _, text in snippets)
    if "HAL_UARTEx_ReceiveToIdle" not in combined:
        return []
    anchor = next((path for path, text in snippets if "HAL_UARTEx_ReceiveToIdle" in text), files[0] if files else root)
    findings: list[dict[str, Any]] = []
    if "HAL_UARTEx_RxEventCallback" not in combined:
        findings.append(_line_finding(anchor, root, 1, "missing_rx_event_callback", "使用 ReceiveToIdle 后应实现 HAL_UARTEx_RxEventCallback 并在其中重新 arm 接收", "HAL_UARTEx_ReceiveToIdle..."))
    if "HAL_UART_IRQHandler" not in combined:
        findings.append(_line_finding(anchor, root, 1, "missing_uart_irq_handler", "使用 ReceiveToIdle 后应在 USART IRQHandler 中调用 HAL_UART_IRQHandler", "HAL_UARTEx_ReceiveToIdle..."))
    if "HAL_NVIC_EnableIRQ(USART" not in combined and "HAL_NVIC_SetPriority(USART" not in combined:
        findings.append(_line_finding(anchor, root, 1, "missing_usart_nvic", "使用 ReceiveToIdle/USART 空闲中断时应确认 USART IRQ/NVIC 已启用", "HAL_UARTEx_ReceiveToIdle..."))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 STM32 工程中常见危险 C 用法")
    parser.add_argument("project", nargs="?", default=".", help="STM32 工程目录")
    parser.add_argument("--budget", help="resource_budget.json 路径")
    parser.add_argument("--out", help="报告输出路径")
    parser.add_argument("--include-vendor", action="store_true", help="同时扫描 Drivers/Middlewares/ThirdParty 等厂商代码")
    args = parser.parse_args()

    root = Path(args.project).resolve()
    budget_path = Path(args.budget).resolve() if args.budget else root / ".embedded_agent_codegen" / "context" / "resource_budget.json"
    budget = _read_json(budget_path)
    files = _iter_files(root, include_vendor=args.include_vendor)
    findings: list[dict[str, Any]] = []
    for path in files:
        findings.extend(_scan_file(path, root, budget))
    findings.extend(_scan_project_consistency(root, files))

    report = {
        "ok": not findings,
        "project": str(root),
        "budget_path": str(budget_path) if budget_path.exists() else "",
        "finding_count": len(findings),
        "include_vendor": bool(args.include_vendor),
        "skipped_vendor_dirs": [] if args.include_vendor else sorted(VENDOR_DIRS),
        "findings": findings,
    }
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
