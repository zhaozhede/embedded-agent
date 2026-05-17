from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from .json_tools import dumps_pretty
from .output_layout import repair_dir
from .project_workspace import ProjectWorkspace, read_metadata, read_repair_chat
from .prompt_language import CHINESE_VISIBLE_REASONING_RULE


REPAIR_CONTEXT_SCHEMA_VERSION = 1
MAX_REPORTS = 24
MAX_CHAT_TAIL = 12
MAX_REPORT_TEXT = 6000
BASE_FOCUS_FILES = (
    "Makefile",
    "Inc/board_config.h",
    "Inc/debug_log.h",
    "Src/debug_log.c",
    "Inc/driver_api.h",
    "Src/driver_api.c",
    "Inc/main.h",
    "Src/main.c",
)


def build_manual_repair_context(
    workspace: ProjectWorkspace,
    user_observation: str,
    *,
    manual_serial_log: str = "",
    output_path: Path | None = None,
    chat_limit: int = MAX_CHAT_TAIL,
) -> Path:
    """Write an incremental repair context for an OpenCode repair session."""

    project_dir = workspace.output_dir / "stm32_project"
    if not project_dir.exists():
        raise FileNotFoundError("还没有可调试修复的 STM32 工程，请先生成工程。")
    output = output_path or _next_repair_context_path(workspace)
    output.parent.mkdir(parents=True, exist_ok=True)
    reports = _latest_reports(workspace.output_dir)
    report_payloads = [_summarize_report(path) for path in reports]
    project_state = _read_project_state(project_dir)
    serial_log = manual_serial_log.strip()
    focus_files = _focus_files(project_dir, "\n".join((user_observation, serial_log)), report_payloads, project_state)
    protocol_hints = _protocol_repair_hints("\n".join((user_observation, serial_log, json.dumps(report_payloads, ensure_ascii=False))))
    payload = {
        "schema_version": REPAIR_CONTEXT_SCHEMA_VERSION,
        "kind": "manual_debug_repair",
        "generated_at": _now(),
        "project": {
            "name": workspace.name,
            "root": str(workspace.root),
            "project_dir": str(project_dir),
            "metadata": _compact_metadata(read_metadata(workspace)),
        },
        "diagnosis_mode": {
            "mode": "symptom_driven_incremental_repair",
            "user_can_be_brief": True,
            "instruction": (
                "用户可能只描述板上现象，不会指出具体文件或根因。"
                "请先综合串口框、最近报告、工程状态、需求文档和硬件事实自行定位问题，"
                "再按最小 diff 修复。"
            ),
        },
        "user_observation": user_observation,
        "manual_serial_log": {
            "source": "web_repair_dialog",
            "bytes": len(serial_log.encode("utf-8")),
            "text_tail": serial_log[-12000:],
        } if serial_log else None,
        "repair_chat_tail": _compact_chat(read_repair_chat(workspace, limit=chat_limit)),
        "latest_reports": report_payloads,
        "project_state": _compact_project_state(project_state),
        "focus_files": focus_files,
        "read_strategy": [
            "先基于 user_observation、manual_serial_log、latest_reports、project_state.source_files 和 recent_writes 判断根因范围。",
            "用户描述可能很粗略，不能要求用户先定位到模块；需要你自己用报告、串口和代码上下文做诊断。",
            "如果 latest_reports 里已有 static_quality findings，优先按 finding 的 path/line/kind 定点修复；不要重复做宽泛分析。",
            "必须先输出根因假设，再列出计划读取的文件；不要一上来扫描全工程。",
            "当前是实际修复任务，不是只做分析；若定位为软件问题，给出根因假设后必须继续做最小 diff。",
            "单次修复最多读取 8 个项目文件，优先读取 focus_files；同一文件不要重复读取。",
            "只有不确定、准备修改或需要确认 SDK/HAL/CMSIS 接口时才读取具体文件。",
            "允许按需读取 ThirdParty/STM32Cube 中的相关接口文件；禁止修改 ThirdParty。",
            "优先读取 focus_files 中与本次现象直接相关的文件；不要重复读取与本次现象无关、且 project_state 已有摘要的文件。",
            "如果不能判断是硬件问题还是软件问题，先给出硬件核查项并说明需要用户确认，不要直接乱改代码。",
        ],
        "repair_execution_contract": [
            "先说明根因假设和准备读取的文件。",
            "读取必要文件后，如果是软件问题，必须直接修改文件，不要停在诊断文本。",
            "只改与本次现象直接相关的文件；不重写全工程。",
            "修改后运行构建验证；构建失败时围绕失败信息继续小范围修复一次。",
            "如果信息不足以改代码，输出硬件核查项和下一次需要采集的串口现象。",
        ],
        "protocol_repair_hints": protocol_hints,
        "hard_rules": [
            "不允许重新生成整个工程。",
            "不允许修改无关模块。",
            "必须使用最小 diff 修复。",
            "必须给出验证步骤；能本地验证时运行 build_project。",
            "不能确定硬件状态时，优先列硬件核查项，不要把硬件现象伪装成软件修复。",
            "默认使用中文说明；代码、路径、宏名等技术标识符保持原样。",
            CHINESE_VISIBLE_REASONING_RULE,
        ],
        "hardware_check_items": [
            "核查 pin_map.json 与真实原理图、跳线、模块插接方向一致。",
            "核查供电、电平、复位/使能脚、串口交叉 TX/RX、波特率和共地。",
            "核查烧录器、目标芯片、串口设备是否连接到当前工程配置的端口。",
            "如果串口日志缺失，先确认固件是否真的复位运行、串口是否打开过晚、调试宏是否被关闭。",
        ],
    }
    output.write_text(dumps_pretty(payload), encoding="utf-8")
    return output


def _protocol_repair_hints(text: str) -> list[str]:
    lowered = text.lower()
    serial_keywords = (
        "uart",
        "usart",
        "serial",
        "串口",
        "at+",
        "+ipd",
        "cipsend",
        "cipserver",
        "tcp",
        "udp",
        "payload",
        "丢包",
        "半包",
    )
    if not any(keyword in lowered for keyword in serial_keywords):
        return []
    return [
        "该现象涉及串口/网络/命令协议时，优先检查接收解析是否按字节流处理，而不是简单按行处理。",
        "环形缓冲区读取必须保留未完成帧；没有形成完整帧前，不应丢弃已经读出的半包。",
        "命令提示符、回显、响应行、长度前缀 payload 要分状态处理，不能混在同一个按行回调里。",
        "长度前缀数据必须按声明长度取 payload；不要用 strlen 或换行作为 payload 完整性的依据。",
        "发送命令和发送业务数据必须分阶段；确认设备进入数据接收阶段后再发送 payload。",
    ]


def _next_repair_context_path(workspace: ProjectWorkspace) -> Path:
    return repair_dir(workspace.output_dir) / f"manual_repair_context_{time.strftime('%Y%m%d_%H%M%S')}.json"


def _latest_reports(output_dir: Path) -> list[Path]:
    candidates: list[Path] = []
    report_root = output_dir / "reports"
    if report_root.exists():
        candidates.extend(path for path in report_root.rglob("*.json") if path.is_file())
    candidates.extend(path for path in output_dir.glob("*_report*.json") if path.is_file())
    unique = {path.resolve(): path for path in candidates}
    return sorted(unique.values(), key=lambda path: path.stat().st_mtime, reverse=True)[:MAX_REPORTS]


def _summarize_report(path: Path) -> dict[str, Any]:
    summary: dict[str, Any] = {"path": str(path)}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
        summary.update({"status": "unparsed", "text_tail": text[-MAX_REPORT_TEXT:]})
        return summary
    for key in (
        "target",
        "status",
        "returncode",
        "warnings",
        "errors",
        "finding_count",
        "missing",
        "missing_events",
        "forbidden",
        "forbidden_events",
        "required_events",
        "serial_status",
        "bytes_read",
        "port",
        "elapsed_seconds",
    ):
        if key in data:
            summary[key] = data[key]
    findings = data.get("findings")
    if isinstance(findings, list):
        summary["findings"] = findings[:12]
    for key in ("stdout", "stderr", "log", "raw", "excerpt"):
        value = data.get(key)
        if isinstance(value, str) and value:
            summary[f"{key}_tail"] = value[-MAX_REPORT_TEXT:]
        elif isinstance(value, dict):
            summary[key] = _tail_strings(value)
    return summary


def _tail_strings(value: dict[str, Any]) -> dict[str, Any]:
    compact: dict[str, Any] = {}
    for key, item in value.items():
        compact[key] = item[-MAX_REPORT_TEXT:] if isinstance(item, str) else item
    return compact


def _read_project_state(project_dir: Path) -> dict[str, Any]:
    path = project_dir / ".embedded_agent_codegen" / "state" / "project_state.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"unparsed_path": str(path)}


def _focus_files(
    project_dir: Path,
    user_observation: str,
    reports: list[dict[str, Any]],
    project_state: dict[str, Any],
) -> list[str]:
    candidates: set[str] = set(BASE_FOCUS_FILES)
    text = "\n".join((user_observation, json.dumps(reports, ensure_ascii=False), json.dumps(project_state, ensure_ascii=False)))
    for match in re.finditer(r"\b(?:Src|Inc|Linker|scripts|ThirdParty)/[A-Za-z0-9_./+-]+\.(?:c|h|ld|s|S|sh)\b", text):
        candidates.add(match.group(0).strip())
    lowered = text.lower()
    keyword_files = {
        ("esp8266", "wifi", "at+", "cip", "+ipd", "热点", "服务器", "tcp", "udp"): (
            "Inc/modules/esp8266_at.h",
            "Src/modules/esp8266_at.c",
        ),
        ("led", "灯", "闪烁"): (
            "Inc/modules/led_control.h",
            "Src/modules/led_control.c",
        ),
        ("button", "key", "按键"): (
            "Inc/modules/key_input.h",
            "Src/modules/key_input.c",
        ),
        ("usart", "uart", "serial", "串口", "日志", "printf", "debug"): (
            "Inc/debug_log.h",
            "Src/debug_log.c",
            "Inc/board_config.h",
            "Src/main.c",
        ),
    }
    for keywords, files in keyword_files.items():
        if any(keyword in lowered for keyword in keywords):
            candidates.update(files)
    for record in project_state.get("recent_writes") or []:
        path = str(record.get("path") or "")
        if path:
            candidates.add(path)
    source_paths = {str(item.get("path") or "") for item in project_state.get("source_files") or []}
    existing: list[str] = []
    for path in sorted(candidates):
        if path in source_paths or (project_dir / path).exists() or path.startswith("ThirdParty/"):
            existing.append(path)
    return existing[:80]


def _compact_project_state(state: dict[str, Any]) -> dict[str, Any]:
    if not state:
        return {}
    return {
        "schema_version": state.get("schema_version"),
        "project": state.get("project"),
        "current_module": state.get("current_module"),
        "completed_modules": state.get("completed_modules", [])[-8:],
        "remaining_modules": state.get("remaining_modules", [])[:12],
        "recent_writes": state.get("recent_writes", [])[-40:],
        "source_files": state.get("source_files", [])[:200],
    }


def _compact_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    keys = ("project_name", "status", "target_vendor", "target_chip", "target_package", "generated_project_dir")
    return {key: metadata.get(key) for key in keys if key in metadata}


def _compact_chat(messages: list[dict[str, Any]]) -> list[dict[str, str]]:
    compact: list[dict[str, str]] = []
    for message in messages[-MAX_CHAT_TAIL:]:
        content = str(message.get("content") or "")
        compact.append(
            {
                "time": str(message.get("time") or ""),
                "role": str(message.get("role") or ""),
                "content": content[-4000:],
            }
        )
    return compact


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
