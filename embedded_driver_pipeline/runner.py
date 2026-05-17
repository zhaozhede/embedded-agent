from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import time
from dataclasses import dataclass
import glob
from pathlib import Path

from .config import CommandConfig, SerialDebugConfig
from .json_tools import dumps_pretty
from .prompt_language import CHINESE_VISIBLE_REASONING_RULE


WARNING_RE = re.compile(r"(^|[\s:/\\])warning[:\s]", re.IGNORECASE)
ERROR_RE = re.compile(r"(^|[\s:/\\])error[:\s]", re.IGNORECASE)


@dataclass(frozen=True)
class CommandReport:
    path: Path
    status: str
    returncode: int
    warnings: int
    errors: int


@dataclass(frozen=True)
class SerialDebugReport:
    path: Path
    status: str
    port: str
    bytes_read: int


@dataclass(frozen=True)
class QualityGateReport:
    path: Path
    status: str
    findings: int


@dataclass(frozen=True)
class RuntimeLogGateReport:
    path: Path
    status: str
    missing: tuple[str, ...]
    forbidden: tuple[str, ...]


FORBIDDEN_PLACEHOLDER_RE = re.compile(r"\b(TODO|FIXME|stub|STUB|placeholder)\b|未实现|占位|糊弄", re.IGNORECASE)
VOID_ONLY_FUNCTION_RE = re.compile(
    r"\b(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*\([^;{}]*\)\s*\{(?P<body>[^{}]*)\}",
    re.DOTALL,
)
C_CONTROL_KEYWORDS = {"if", "for", "while", "switch"}
ALLOWED_EMPTY_RUNTIME_STUBS = {
    "Src/syscalls.c": {"_close", "_lseek", "_read"},
}


def run_make_target(name: str, command: CommandConfig, cwd: Path, report_path: Path) -> CommandReport:
    started = time.time()
    try:
        completed = subprocess.run(
            command.command,
            cwd=cwd,
            shell=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=command.timeout_seconds,
        )
        stdout = completed.stdout
        stderr = completed.stderr
        returncode = completed.returncode
    except subprocess.TimeoutExpired as exc:
        stdout = _as_text(exc.stdout)
        stderr = _as_text(exc.stderr) + f"\ncommand timed out after {command.timeout_seconds}s"
        returncode = 124
    elapsed = time.time() - started
    combined = f"{stdout}\n{stderr}"
    warnings = len(WARNING_RE.findall(combined))
    errors = len(ERROR_RE.findall(combined))
    status = "passed" if returncode == 0 and warnings == 0 and errors == 0 else "failed"
    report = {
        "target": name,
        "command": command.command,
        "cwd": str(cwd),
        "status": status,
        "returncode": returncode,
        "warnings": warnings,
        "errors": errors,
        "elapsed_seconds": round(elapsed, 3),
        "stdout": stdout,
        "stderr": stderr,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(dumps_pretty(report), encoding="utf-8")
    return CommandReport(
        path=report_path,
        status=status,
        returncode=returncode,
        warnings=warnings,
        errors=errors,
    )


def make_repair_context(project_dir: Path, reports: list[Path], output_path: Path) -> Path:
    report_payloads = [json.loads(path.read_text(encoding="utf-8")) for path in reports if path.exists()]
    focus_files = _repair_focus_files(project_dir, report_payloads)
    payload = {
        "project_dir": str(project_dir),
        "reports": report_payloads,
        "focus_files": focus_files,
        "read_strategy": [
            "先看 reports、focus_files 和 .embedded_agent_codegen/state/project_state.json 的文件摘要。",
            "如果 project_state 已能确定问题位置，不要重新扫描全工程。",
            "只在准备修改、报告信息不足或文件摘要不足以判断时读取 focus_files 中的相关文件。",
            "允许按需读取 ThirdParty/STM32Cube 中的头文件、源码和示例以确认 HAL/CMSIS 接口；禁止修改 ThirdParty。",
            "不要读取 build、.git 或无关模块源码。",
        ],
        "instruction": (
            "请在现有本地 STM32 工程中增量修改。修复轮严禁返回完整 file block，必须先读取相关文件，"
            "再通过 apply_patch 本地工具提交最小 diff。"
            "除非报告证明相关文件参与了错误，否则保留已经工作的文件。"
            "如果 reports 中包含 target=serial_debug 的串口捕获报告，必须结合串口输出判断固件运行行为。"
            "优先根据 focus_files 和 project_state 理解上下文；不确定、需要修改或需要确认 SDK 接口时才读取具体文件。"
            "默认使用中文说明；代码、路径、宏名等技术标识符保持原样。"
            f"{CHINESE_VISIBLE_REASONING_RULE}"
        ),
    }
    output_path.write_text(dumps_pretty(payload), encoding="utf-8")
    return output_path


def _repair_focus_files(project_dir: Path, reports: list[dict[str, object]]) -> list[str]:
    report_text = json.dumps(reports, ensure_ascii=False)
    candidates: set[str] = {"Makefile"}
    for match in re.finditer(r"\b(?:Src|Inc|Linker|scripts|ThirdParty)/[A-Za-z0-9_./+-]+\.(?:c|h|ld|s|S|sh)\b", report_text):
        candidates.add(match.group(0).strip())
    for match in re.finditer(r"\bbuild/(Src/[A-Za-z0-9_./+-]+)\.o\b", report_text):
        candidates.add(match.group(1) + ".c")
    if any(_report_target_is(report, {"serial_debug", "runtime_log_gate", "verify"}) for report in reports):
        candidates.update(
            (
                "Inc/board_config.h",
                "Inc/debug_log.h",
                "Src/debug_log.c",
                "Inc/driver_api.h",
                "Src/driver_api.c",
                "Src/main.c",
            )
        )

    expanded: set[str] = set()
    for item in candidates:
        expanded.add(item)
        path = Path(item)
        if len(path.parts) == 2 and path.parts[0] == "Src" and path.suffix == ".c":
            expanded.add(f"Inc/{path.stem}.h")
        if len(path.parts) == 2 and path.parts[0] == "Inc" and path.suffix == ".h":
            expanded.add(f"Src/{path.stem}.c")

    ordered: list[str] = []
    for item in sorted(expanded, key=lambda value: (value != "Makefile", value)):
        rel = Path(item)
        if rel.is_absolute() or ".." in rel.parts:
            continue
        if rel.parts and rel.parts[0] in {"build", ".git", ".embedded_agent_codegen"}:
            continue
        if (project_dir / rel).exists() or item in candidates:
            ordered.append(rel.as_posix())
    return ordered[:20]


def _report_target_is(report: dict[str, object], targets: set[str]) -> bool:
    target = str(report.get("target") or "")
    return target in targets


def run_static_quality_gate(project_dir: Path, report_path: Path) -> QualityGateReport:
    findings: list[dict[str, object]] = []
    for path in _iter_quality_files(project_dir):
        relative = path.relative_to(project_dir)
        if path.suffix.lower() not in {".c", ".h", ".cpp", ".hpp", ".md"} and path.name not in {"Makefile"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for line_no, line in enumerate(text.splitlines(), start=1):
            if FORBIDDEN_PLACEHOLDER_RE.search(line):
                findings.append(
                    {
                        "kind": "placeholder_text",
                        "path": relative.as_posix(),
                        "line": line_no,
                        "text": line.strip()[:240],
                    }
                )
        if path.suffix.lower() in {".c", ".cpp"}:
            findings.extend(_empty_or_void_only_functions(relative, text))
            findings.extend(_protocol_stream_parser_findings(relative, text))
    status = "passed" if not findings else "failed"
    report = {
        "target": "static_quality",
        "cwd": str(project_dir),
        "status": status,
        "findings": findings,
        "finding_count": len(findings),
        "instruction": "禁止 TODO/占位/空函数/仅 (void)param 的伪实现进入 passed。",
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(dumps_pretty(report), encoding="utf-8")
    return QualityGateReport(path=report_path, status=status, findings=len(findings))


def _iter_quality_files(project_dir: Path) -> list[Path]:
    files: list[Path] = []
    if not project_dir.exists():
        return files
    for root, dirnames, filenames in os.walk(project_dir):
        dirnames[:] = [
            name
            for name in dirnames
            if name not in {".git", "build", "ThirdParty", "__pycache__", ".opencode", ".embedded_agent_codegen"}
        ]
        root_path = Path(root)
        for filename in sorted(filenames):
            if filename == "AGENTS.md":
                continue
            files.append(root_path / filename)
    return files


def _protocol_stream_parser_findings(relative: Path, text: str) -> list[dict[str, object]]:
    """Catch common generated UART/AT protocol bugs before board debugging."""

    if not _looks_like_stream_protocol_source(relative, text):
        return []

    findings: list[dict[str, object]] = []
    compact = re.sub(r"\s+", " ", text)

    destructive_match = re.search(
        r"line_pos\s*=\s*0\s*;.{0,1800}while\s*\(\s*[A-Za-z_][A-Za-z0-9_]*ring_pop\s*\([^)]*\)\s*\).{0,1800}return\s+0\s*;",
        compact,
        re.IGNORECASE,
    )
    if destructive_match and _contains_all(text, ("ring_pop", "line_pos", "return 0")):
        findings.append(
            {
                "kind": "destructive_uart_line_parser",
                "path": relative.as_posix(),
                "line": _line_number_match(text, r"(?m)^\s*line_pos\s*=\s*0\s*;"),
                "text": "串口/AT 行解析在未形成完整帧时会 pop 环形缓冲并清空累积位置，容易丢半包。",
                "suggestion": "改为持久化字节流解析缓冲；没有完整行、完整长度帧或提示符前不得丢弃已收到字节。",
            }
        )

    if "+IPD" in text and re.search(r"strlen\s*\(\s*(data_start|payload|p)\s*\)", text):
        findings.append(
            {
                "kind": "length_prefixed_payload_uses_strlen",
                "path": relative.as_posix(),
                "line": _line_number_match(text, r"strlen\s*\("),
                "text": "+IPD/长度前缀 payload 使用 strlen 推断有效长度，遇到半包或二进制数据会误判。",
                "suggestion": "先解析声明长度，只有缓冲区已包含完整 payload 后才按声明长度回调。",
            }
        )

    if "CIPSEND" in text and re.search(r"\[\s*0\s*\]\s*==\s*'>'", text) and "line_buffer" in text:
        findings.append(
            {
                "kind": "cipsend_prompt_line_only_parser",
                "path": relative.as_posix(),
                "line": _line_number_match(text, r"\[\s*0\s*\]\s*==\s*'>'"),
                "text": "ESP8266 CIPSEND 的 '>' 提示符可能没有换行，按行解析会漏掉提示符。",
                "suggestion": "在字节流状态机中单独识别 '>'，确认进入数据接收阶段后再发送业务 payload。",
            }
        )

    if re.search(r"send_data_ptr\s*=\s*data\s*;", text):
        findings.append(
            {
                "kind": "async_send_uses_external_payload_pointer",
                "path": relative.as_posix(),
                "line": _line_number_match(text, r"send_data_ptr\s*=\s*data\s*;"),
                "text": "异步发送流程保存调用者传入的 payload 指针，后续发送阶段可能引用失效或被覆盖的数据。",
                "suggestion": "esp_send 内部复制 payload 到模块私有发送缓冲区，再等待提示符发送。",
            }
        )

    literal_length = _literal_send_length_mismatch(relative, text)
    if literal_length:
        findings.append(literal_length)

    return findings


def _looks_like_stream_protocol_source(relative: Path, text: str) -> bool:
    path_text = relative.as_posix().lower()
    lowered = text.lower()
    return any(
        token in path_text or token in lowered
        for token in (
            "esp8266",
            "at+",
            "+ipd",
            "cipsend",
            "uart",
            "usart",
            "serial",
            "esp_send",
        )
    )


def _contains_all(text: str, tokens: tuple[str, ...]) -> bool:
    return all(token in text for token in tokens)


def _line_number(text: str, needle: str) -> int:
    index = text.find(needle)
    if index < 0:
        return 1
    return text.count("\n", 0, index) + 1


def _line_number_match(text: str, pattern: str) -> int:
    match = re.search(pattern, text)
    if not match:
        return 1
    return text.count("\n", 0, match.start()) + 1


def _literal_send_length_mismatch(relative: Path, text: str) -> dict[str, object] | None:
    if not re.search(r'esp_send\s*\([^;]*,\s*msg\s*,\s*7\s*\)', text, re.DOTALL):
        return None
    if '"LED_ON"' not in text:
        return None
    return {
        "kind": "literal_payload_length_mismatch",
        "path": relative.as_posix(),
        "line": _line_number(text, "esp_send"),
        "text": "固定发送长度 7 与字符串 LED_ON 的业务长度不一致，会把结尾 NUL 一起发送。",
        "suggestion": "按 strlen(msg) 或 sizeof(\"LED_ON\") - 1 / sizeof(\"LED_OFF\") - 1 计算真实 payload 长度。",
    }


def run_runtime_log_gate(
    serial_report_path: Path,
    report_path: Path,
    *,
    required_events: tuple[str, ...],
    forbidden_events: tuple[str, ...] = ("[ERROR]", "[FAIL]", "[TIMEOUT]"),
) -> RuntimeLogGateReport:
    serial = json.loads(serial_report_path.read_text(encoding="utf-8")) if serial_report_path.exists() else {}
    stdout = str(serial.get("stdout") or "")
    status = str(serial.get("status") or "missing")
    missing = [event for event in required_events if event and event not in stdout]
    forbidden = [event for event in forbidden_events if event and event.lower() in stdout.lower()]
    passed = status == "captured" and not missing and not forbidden
    report = {
        "target": "runtime_log_gate",
        "status": "passed" if passed else "failed",
        "serial_status": status,
        "serial_report": str(serial_report_path),
        "required_events": list(required_events),
        "missing_events": missing,
        "forbidden_events": forbidden,
        "stdout_excerpt": stdout[-8000:],
        "instruction": "串口必须有实际日志，且日志事件必须和当前模块/业务逻辑对得上。",
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(dumps_pretty(report), encoding="utf-8")
    return RuntimeLogGateReport(
        path=report_path,
        status=str(report["status"]),
        missing=tuple(missing),
        forbidden=tuple(forbidden),
    )


def _empty_or_void_only_functions(relative: Path, text: str) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    for match in VOID_ONLY_FUNCTION_RE.finditer(text):
        name = match.group("name")
        if name in C_CONTROL_KEYWORDS:
            continue
        if name in ALLOWED_EMPTY_RUNTIME_STUBS.get(relative.as_posix(), set()):
            continue
        body = match.group("body")
        meaningful = _strip_c_comments(body)
        meaningful = re.sub(r"\(void\)\s*[A-Za-z_][A-Za-z0-9_]*\s*;", "", meaningful)
        meaningful = re.sub(r"\s+", "", meaningful)
        if meaningful in {"", "return;", "return0;", "returnfalse;", "returnNULL;"}:
            line_no = text.count("\n", 0, match.start()) + 1
            findings.append(
                {
                    "kind": "empty_or_void_only_function",
                    "path": relative.as_posix(),
                    "line": line_no,
                    "function": name,
                }
            )
    return findings


def _strip_c_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r"//.*", "", text)
    return text


def capture_serial_debug(config: SerialDebugConfig, cwd: Path, report_path: Path) -> SerialDebugReport:
    started = time.time()
    port = config.port if config.port and config.port != "auto" else _auto_serial_port()
    report: dict[str, object] = {
        "target": "serial_debug",
        "cwd": str(cwd),
        "status": "skipped",
        "port": port or "",
        "baud": config.baud,
        "capture_seconds": config.capture_seconds,
        "max_bytes": config.max_bytes,
        "elapsed_seconds": 0,
        "stdout": "",
        "stderr": "",
    }
    if not config.enabled:
        report["stderr"] = "serial debug disabled"
        return _write_serial_report(report_path, report, started)
    if not port:
        report["status"] = "missing"
        report["stderr"] = "no usable serial port detected"
        return _write_serial_report(report_path, report, started)
    try:
        import serial  # type: ignore
    except Exception as exc:
        return _capture_serial_with_shell(config, cwd, report_path, report, started, f"pyserial unavailable: {exc}")

    chunks: list[bytes] = []
    stderr = ""
    status = "no_data"
    try:
        with serial.Serial(port, baudrate=config.baud, timeout=0.2) as handle:  # type: ignore[attr-defined]
            try:
                handle.reset_input_buffer()
            except Exception:
                pass
            deadline = time.time() + max(0.1, config.capture_seconds)
            remaining = max(1, config.max_bytes)
            while time.time() < deadline and remaining > 0:
                waiting = int(getattr(handle, "in_waiting", 0) or 0)
                size = max(1, min(remaining, waiting or 256))
                data = handle.read(size)
                if data:
                    chunks.append(data)
                    remaining -= len(data)
                else:
                    time.sleep(0.05)
        status = "captured" if chunks else "no_data"
    except Exception as exc:
        status = "failed"
        stderr = str(exc)
    raw = b"".join(chunks)
    report["status"] = status
    report["stdout"] = raw.decode("utf-8", errors="replace")
    report["stderr"] = stderr
    report["bytes_read"] = len(raw)
    return _write_serial_report(report_path, report, started)


def capture_serial_debug_after_reset(
    config: SerialDebugConfig,
    cwd: Path,
    report_path: Path,
    *,
    reset_command: CommandConfig | None = None,
) -> SerialDebugReport:
    """Open the serial port first, reset the board, then capture boot/runtime logs."""

    started = time.time()
    port = config.port if config.port and config.port != "auto" else _auto_serial_port()
    report: dict[str, object] = {
        "target": "serial_debug",
        "mode": "reset_then_capture",
        "cwd": str(cwd),
        "status": "skipped",
        "port": port or "",
        "baud": config.baud,
        "capture_seconds": config.capture_seconds,
        "max_bytes": config.max_bytes,
        "elapsed_seconds": 0,
        "stdout": "",
        "stderr": "",
        "reset": {"status": "skipped", "command": reset_command.command if reset_command else ""},
    }
    if not config.enabled:
        report["stderr"] = "serial debug disabled"
        return _write_serial_report(report_path, report, started)
    if not port:
        report["status"] = "missing"
        report["stderr"] = "no usable serial port detected"
        report["reset"] = _run_reset_command(reset_command, cwd) if reset_command else report["reset"]
        return _write_serial_report(report_path, report, started)
    try:
        import serial  # type: ignore
    except Exception as exc:
        if reset_command:
            report["reset"] = _run_reset_command(reset_command, cwd)
        return _capture_serial_with_shell(config, cwd, report_path, report, started, f"pyserial unavailable: {exc}")

    chunks: list[bytes] = []
    stderr = ""
    status = "no_data"
    try:
        with serial.Serial(port, baudrate=config.baud, timeout=0.2) as handle:  # type: ignore[attr-defined]
            try:
                handle.reset_input_buffer()
            except Exception:
                pass
            if reset_command:
                report["reset"] = _run_reset_command(reset_command, cwd)
            deadline = time.time() + max(0.1, config.capture_seconds)
            remaining = max(1, config.max_bytes)
            while time.time() < deadline and remaining > 0:
                waiting = int(getattr(handle, "in_waiting", 0) or 0)
                size = max(1, min(remaining, waiting or 256))
                data = handle.read(size)
                if data:
                    chunks.append(data)
                    remaining -= len(data)
                else:
                    time.sleep(0.05)
        status = "captured" if chunks else "no_data"
    except Exception as exc:
        status = "failed"
        stderr = str(exc)
    raw = b"".join(chunks)
    report["status"] = status
    report["stdout"] = raw.decode("utf-8", errors="replace")
    report["stderr"] = stderr
    report["bytes_read"] = len(raw)
    return _write_serial_report(report_path, report, started)


def _run_reset_command(command: CommandConfig | None, cwd: Path) -> dict[str, object]:
    if command is None or not command.command.strip():
        return {"status": "skipped", "command": ""}
    started = time.time()
    try:
        completed = subprocess.run(
            command.command,
            cwd=cwd,
            shell=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=command.timeout_seconds,
        )
        return {
            "status": "passed" if completed.returncode == 0 else "failed",
            "command": command.command,
            "returncode": completed.returncode,
            "elapsed_seconds": round(time.time() - started, 3),
            "stdout": completed.stdout[-8000:],
            "stderr": completed.stderr[-8000:],
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "status": "timeout",
            "command": command.command,
            "returncode": 124,
            "elapsed_seconds": round(time.time() - started, 3),
            "stdout": _as_text(exc.stdout)[-8000:],
            "stderr": (_as_text(exc.stderr) + f"\ncommand timed out after {command.timeout_seconds}s")[-8000:],
        }
    except Exception as exc:
        return {
            "status": "failed",
            "command": command.command,
            "returncode": 1,
            "elapsed_seconds": round(time.time() - started, 3),
            "stdout": "",
            "stderr": str(exc),
        }


def _capture_serial_with_shell(
    config: SerialDebugConfig,
    cwd: Path,
    report_path: Path,
    report: dict[str, object],
    started: float,
    reason: str,
) -> SerialDebugReport:
    port = str(report.get("port") or "")
    timeout = max(1, int(config.capture_seconds))
    command = (
        f"stty -F {shlex.quote(port)} {int(config.baud)} cs8 -cstopb -parenb -ixon -ixoff -echo "
        f"&& timeout {timeout}s cat {shlex.quote(port)}"
    )
    report["command"] = command
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            shell=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout + 2,
        )
        stdout = completed.stdout[-config.max_bytes :]
        stderr = completed.stderr
        report["stdout"] = stdout
        report["stderr"] = stderr if stderr else reason
        report["status"] = "captured" if stdout else "no_data" if completed.returncode in {0, 124} else "failed"
        report["returncode"] = completed.returncode
        report["bytes_read"] = len(stdout.encode("utf-8", errors="replace"))
    except Exception as exc:
        report["status"] = "unavailable"
        report["stderr"] = f"{reason}; shell fallback failed: {exc}"
    return _write_serial_report(report_path, report, started)


def _write_serial_report(report_path: Path, report: dict[str, object], started: float) -> SerialDebugReport:
    report["elapsed_seconds"] = round(time.time() - started, 3)
    report.setdefault("bytes_read", len(str(report.get("stdout") or "").encode("utf-8")))
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(dumps_pretty(report), encoding="utf-8")
    return SerialDebugReport(
        path=report_path,
        status=str(report.get("status") or "skipped"),
        port=str(report.get("port") or ""),
        bytes_read=int(report.get("bytes_read") or 0),
    )


def _auto_serial_port() -> str:
    candidates: dict[str, str] = {}
    for pattern in ("/dev/serial/by-id/*", "/dev/ttyACM*", "/dev/ttyUSB*", "/dev/cu.usb*", "/dev/tty.usb*"):
        for path in sorted(glob.glob(pattern)):
            if not _looks_like_external_serial(path):
                continue
            identity = _serial_identity(path)
            existing = candidates.get(identity)
            if not existing or (path.startswith("/dev/serial/by-id/") and not existing.startswith("/dev/serial/by-id/")):
                candidates[identity] = path
    return next(iter(candidates.values()), "")


def _serial_identity(path: str) -> str:
    try:
        return str(Path(path).resolve())
    except OSError:
        return path


def _looks_like_external_serial(path: str) -> bool:
    return path.startswith(("/dev/serial/by-id/", "/dev/ttyACM", "/dev/ttyUSB", "/dev/cu.usb", "/dev/tty.usb"))


def _as_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value
