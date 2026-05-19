from __future__ import annotations

import hashlib
import json
import os
import queue
import re
import shlex
import signal
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, TextIO

from .config import CodeAgentConfig
from .json_tools import dumps_pretty


OPENCODE_CONTEXT_DIR = ".embedded_agent_codegen"
OPENCODE_EVENT_LOG_DIR = "opencode_events"
_SKIP_FINGERPRINT_DIRS = {".git", "build", "ThirdParty", OPENCODE_CONTEXT_DIR, ".opencode", "__pycache__"}
_CONTROL_FILES = {"AGENTS.md", "opencode.json"}
_WAIT_NOTICE_INTERVAL_SECONDS = 15.0


@dataclass(frozen=True)
class OpenCodeRunResult:
    content: str
    raw_events: tuple[dict[str, Any], ...]
    written: list[Path]
    write_records: list[dict[str, Any]]
    event_log_path: Path


class OpenCodeBackend:
    def __init__(self, config: CodeAgentConfig) -> None:
        self.config = config

    def run_task(
        self,
        *,
        project_dir: Path,
        work_dir: Path,
        round_index: int,
        phase: str,
        title: str,
        prompt: str,
        batch: str | None,
        on_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> OpenCodeRunResult:
        project_dir = project_dir.resolve()
        work_dir = work_dir.resolve()
        self._ensure_project_files(project_dir)
        before = _project_fingerprints(project_dir)
        vendor_before = _tree_fingerprints(project_dir / "ThirdParty")
        control_before = _control_fingerprints(project_dir)

        args = self._command(project_dir, title)
        event_log_path = _event_log_path(work_dir, round_index, phase, batch)
        event_log_path.parent.mkdir(parents=True, exist_ok=True)
        if on_event:
            on_event(
                "llm_request",
                {
                    "round": round_index,
                    "phase": phase,
                    "title": title,
                    "batch": batch,
                    "command": " ".join(shlex.quote(part) for part in args),
                    "model": self.config.model or None,
                    "agent": self.config.agent,
                    "backend": "opencode",
                    "cache_strategy": "stable AGENTS.md/opencode.json + fixed task.md path; volatile context read through tools",
                },
            )

        started = time.time()
        raw_events: list[dict[str, Any]] = []
        text_parts: list[str] = []
        non_json_lines: list[str] = []
        stderr_lines: list[str] = []
        returncode = self._run_streaming(
            args=args,
            project_dir=project_dir,
            prompt=prompt,
            event_log_path=event_log_path,
            raw_events=raw_events,
            text_parts=text_parts,
            non_json_lines=non_json_lines,
            stderr_lines=stderr_lines,
            baseline_fingerprints=before,
            round_index=round_index,
            phase=phase,
            title=title,
            batch=batch,
            on_event=on_event,
        )

        if returncode != 0:
            failure_path = event_log_path.with_suffix(".failure.json")
            failure_path.write_text(
                dumps_pretty(
                    {
                        "status": "failed",
                        "returncode": returncode,
                        "command": args,
                        "stdout_tail": "\n".join(non_json_lines[-80:]),
                        "stderr_tail": "\n".join(stderr_lines[-160:])[-12000:],
                        "non_json_lines": non_json_lines[-80:],
                    }
                ),
                encoding="utf-8",
            )
            raise RuntimeError(f"OpenCode 生成失败，returncode={returncode}，详情：{failure_path}")

        vendor_after = _tree_fingerprints(project_dir / "ThirdParty")
        if vendor_before != vendor_after:
            changed = _changed_keys(vendor_before, vendor_after)
            raise RuntimeError(f"OpenCode 修改了 ThirdParty 厂商 SDK，已拒绝本轮结果：{changed[:20]}")

        control_after = _control_fingerprints(project_dir)
        if control_before != control_after:
            changed = _changed_keys(control_before, control_after)
            raise RuntimeError(f"OpenCode 修改了系统控制文件，已拒绝本轮结果：{changed[:20]}")

        after = _project_fingerprints(project_dir)
        changed_relatives = _changed_keys(before, after)
        written = [project_dir / relative for relative in changed_relatives if (project_dir / relative).exists()]
        records = [
            {
                "path": relative,
                "mode": "opencode_edit",
                "old_bytes": before.get(relative, {}).get("bytes", 0),
                "new_bytes": after.get(relative, {}).get("bytes", 0),
            }
            for relative in changed_relatives
        ]
        content = "\n".join(part for part in text_parts if part.strip()).strip()
        if not content and non_json_lines:
            content = "\n".join(non_json_lines[-40:]).strip()

        if on_event:
            on_event(
                "opencode_files_changed",
                {
                    "round": round_index,
                    "phase": phase,
                    "title": title,
                    "batch": batch,
                    "backend": "opencode",
                    "files": changed_relatives[:120],
                    "records": records[:120],
                    "count": len(changed_relatives),
                },
            )
            on_event(
                "llm_done",
                {
                    "round": round_index,
                    "phase": phase,
                    "title": title,
                    "batch": batch,
                    "backend": "opencode",
                    "content_chars": len(content),
                    "elapsed_seconds": round(time.time() - started, 3),
                    "returncode": returncode,
                    "event_log": str(event_log_path),
                    "files_changed": changed_relatives[:80],
                },
            )

        return OpenCodeRunResult(
            content=content,
            raw_events=tuple(raw_events),
            written=written,
            write_records=records,
            event_log_path=event_log_path,
        )

    def _command(self, project_dir: Path, title: str) -> list[str]:
        args = [
            *shlex.split(self.config.command),
            "run",
            "--format",
            "json",
            "--thinking",
            "--dir",
            str(project_dir),
            "--title",
            title,
        ]
        if self.config.agent:
            args.extend(["--agent", self.config.agent])
        if self.config.model:
            args.extend(["--model", self.config.model])
        if self.config.variant:
            args.extend(["--variant", self.config.variant])
        if self.config.dangerously_skip_permissions:
            args.append("--dangerously-skip-permissions")
        return args

    def _ensure_project_files(self, project_dir: Path) -> None:
        _write_text_if_changed(project_dir / "AGENTS.md", _agents_md())
        _write_text_if_changed(project_dir / "opencode.json", dumps_pretty(_opencode_config(self.config)))

    def _run_streaming(
        self,
        *,
        args: list[str],
        project_dir: Path,
        prompt: str,
        event_log_path: Path,
        raw_events: list[dict[str, Any]],
        text_parts: list[str],
        non_json_lines: list[str],
        stderr_lines: list[str],
        baseline_fingerprints: dict[str, dict[str, Any]],
        round_index: int,
        phase: str,
        title: str,
        batch: str | None,
        on_event: Callable[[str, dict[str, Any]], None] | None,
    ) -> int:
        try:
            process = subprocess.Popen(
                args,
                cwd=project_dir,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                start_new_session=(os.name != "nt"),
            )
        except FileNotFoundError as exc:
            raise RuntimeError(
                f"未找到 OpenCode 命令：{self.config.command}。请先安装 opencode，或在 code_agent.command 中填写可执行路径。"
            ) from exc

        base = {"round": round_index, "phase": phase, "title": title, "batch": batch, "backend": "opencode"}
        if on_event:
            on_event(
                "opencode_event",
                {
                    **base,
                    "kind": "process",
                    "raw_type": "process_start",
                    "label": "OpenCode 进程已启动",
                    "summary": "正在实时读取 OpenCode JSON 事件流。",
                    "detail": " ".join(shlex.quote(part) for part in args),
                },
            )

        line_queue: queue.Queue[tuple[str, str | None]] = queue.Queue()
        threads = [
            threading.Thread(target=_pipe_reader, args=("stdout", process.stdout, line_queue), daemon=True),
            threading.Thread(target=_pipe_reader, args=("stderr", process.stderr, line_queue), daemon=True),
        ]
        for thread in threads:
            thread.start()

        if process.stdin:
            try:
                process.stdin.write(prompt)
                process.stdin.close()
            except BrokenPipeError:
                pass

        started = time.time()
        last_output_at = started
        last_meaningful_output_at = started
        last_wait_notice_at = started
        effective_idle_timeout_seconds = max(self.config.idle_timeout_seconds * 4, 600)
        open_streams = {"stdout", "stderr"}
        emitted_file_changes: set[str] = set()
        last_file_poll = 0.0
        with event_log_path.open("w", encoding="utf-8") as log_handle:
            while open_streams:
                now = time.time()
                last_file_poll, live_file_changed = _maybe_emit_live_file_changes(
                    project_dir,
                    baseline_fingerprints,
                    emitted_file_changes,
                    last_file_poll,
                    round_index,
                    phase,
                    title,
                    batch,
                    on_event,
                )
                if live_file_changed:
                    last_output_at = now
                    last_meaningful_output_at = now
                    last_wait_notice_at = now
                if (
                    on_event
                    and self.config.idle_timeout_seconds > 0
                    and now - last_output_at >= _WAIT_NOTICE_INTERVAL_SECONDS
                    and now - last_wait_notice_at >= _WAIT_NOTICE_INTERVAL_SECONDS
                ):
                    waited = int(now - last_output_at)
                    remaining = max(0, int(self.config.idle_timeout_seconds - waited))
                    on_event(
                        "opencode_event",
                        {
                            **base,
                            "kind": "process",
                            "raw_type": "wait",
                            "label": "OpenCode 暂无新输出",
                            "summary": f"已等待 {waited}s，剩余约 {remaining}s 后触发静默保护。",
                            "detail": f"事件日志：{event_log_path}",
                        },
                    )
                    last_wait_notice_at = now
                if now - started > self.config.timeout_seconds:
                    _stop_process(process, threads)
                    timeout_payload = {
                        "status": "timeout",
                        "command": args,
                        "timeout_seconds": self.config.timeout_seconds,
                        "stderr_tail": "\n".join(stderr_lines[-160:])[-12000:],
                        "non_json_lines": non_json_lines[-80:],
                        "event_tail": [_compact_event(event) for event in raw_events[-8:]],
                    }
                    event_log_path.with_suffix(".timeout.json").write_text(dumps_pretty(timeout_payload), encoding="utf-8")
                    if on_event:
                        on_event(
                            "opencode_event",
                            {
                                **base,
                                "kind": "error",
                                "raw_type": "timeout",
                                "label": "OpenCode 总超时",
                                "summary": f"OpenCode 运行超过 {self.config.timeout_seconds}s，已停止本次调用。",
                                "detail": f"事件日志：{event_log_path}",
                            },
                        )
                    raise RuntimeError(f"OpenCode 生成超时：{self.config.timeout_seconds}s，事件日志：{event_log_path}")
                if self.config.idle_timeout_seconds > 0 and now - last_output_at > self.config.idle_timeout_seconds:
                    _stop_process(process, threads)
                    timeout_payload = {
                        "status": "idle_timeout",
                        "command": args,
                        "idle_timeout_seconds": self.config.idle_timeout_seconds,
                        "note": "OpenCode stdout/stderr 完全静默超过限制时间。",
                        "stderr_tail": "\n".join(stderr_lines[-160:])[-12000:],
                        "non_json_lines": non_json_lines[-80:],
                        "event_tail": [_compact_event(event) for event in raw_events[-8:]],
                    }
                    event_log_path.with_suffix(".idle_timeout.json").write_text(dumps_pretty(timeout_payload), encoding="utf-8")
                    if on_event:
                        on_event(
                            "opencode_event",
                            {
                                **base,
                                "kind": "error",
                                "raw_type": "idle_timeout",
                                "label": "OpenCode 长时间静默",
                                "summary": f"{self.config.idle_timeout_seconds}s 内没有收到 OpenCode stdout/stderr，已停止本次调用。",
                                "detail": f"事件日志：{event_log_path}",
                            },
                        )
                    raise RuntimeError(
                        f"OpenCode 长时间静默，已停止：{self.config.idle_timeout_seconds}s，事件日志：{event_log_path}"
                    )
                if (
                    self.config.idle_timeout_seconds > 0
                    and now - last_meaningful_output_at > effective_idle_timeout_seconds
                ):
                    _stop_process(process, threads)
                    timeout_payload = {
                        "status": "effective_idle_timeout",
                        "command": args,
                        "idle_timeout_seconds": self.config.idle_timeout_seconds,
                        "effective_idle_timeout_seconds": effective_idle_timeout_seconds,
                        "note": "持续收到 step/reasoning 心跳，但长时间没有工具调用、可见输出或 stderr 等有效进展。",
                        "stderr_tail": "\n".join(stderr_lines[-160:])[-12000:],
                        "non_json_lines": non_json_lines[-80:],
                        "event_tail": [_compact_event(event) for event in raw_events[-8:]],
                    }
                    event_log_path.with_suffix(".effective_idle_timeout.json").write_text(
                        dumps_pretty(timeout_payload), encoding="utf-8"
                    )
                    if on_event:
                        on_event(
                            "opencode_event",
                            {
                                **base,
                                "kind": "error",
                                "raw_type": "effective_idle_timeout",
                                "label": "OpenCode 长时间无有效进展",
                                "summary": f"{effective_idle_timeout_seconds}s 内没有收到 OpenCode 工具调用、可见输出或 stderr，已停止本次调用。",
                                "detail": f"事件日志：{event_log_path}",
                            },
                        )
                    raise RuntimeError(
                        f"OpenCode 长时间无有效进展，已停止：{effective_idle_timeout_seconds}s，事件日志：{event_log_path}"
                    )

                try:
                    stream_name, line = line_queue.get(timeout=0.1)
                except queue.Empty:
                    if process.poll() is not None and all(not thread.is_alive() for thread in threads):
                        break
                    continue

                if line is None:
                    open_streams.discard(stream_name)
                    continue

                if stream_name == "stdout":
                    if line.strip():
                        last_output_at = time.time()
                    if _opencode_line_is_meaningful(line):
                        last_meaningful_output_at = time.time()
                    _handle_opencode_stdout_line(
                        line,
                        log_handle,
                        raw_events,
                        text_parts,
                        non_json_lines,
                        round_index,
                        phase,
                        title,
                        batch,
                        on_event,
                    )
                else:
                    clean = line.rstrip("\n")
                    if not clean:
                        continue
                    if _is_noisy_opencode_stderr(clean):
                        continue
                    last_output_at = time.time()
                    last_meaningful_output_at = time.time()
                    stderr_lines.append(clean)
                    if on_event:
                        on_event(
                            "opencode_event",
                            {
                                **base,
                                "kind": "stderr",
                                "raw_type": "stderr",
                                "label": "OpenCode stderr",
                                "summary": _limit(clean, 240),
                                "detail": _limit(clean, 4000),
                            },
                        )

        _maybe_emit_live_file_changes(
            project_dir,
            baseline_fingerprints,
            emitted_file_changes,
            0.0,
            round_index,
            phase,
            title,
            batch,
            on_event,
        )
        try:
            returncode = process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            returncode = _stop_process(process, threads)
        else:
            for thread in threads:
                thread.join(timeout=1)
        return returncode


def _stop_process(process: subprocess.Popen[str], threads: list[threading.Thread]) -> int:
    if process.poll() is None:
        try:
            if os.name == "nt":
                process.kill()
            else:
                os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        return process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        return process.wait(timeout=2)
    finally:
        for thread in threads:
            thread.join(timeout=1)


def _agents_md() -> str:
    return """# Embedded Agent OpenCode Contract

你是 embedded-agent 调用的嵌入式固件代码生成智能体。默认使用中文说明，代码标识符保持英文。

每次任务开始时先读取 `.embedded_agent_codegen/context/task.md`。该文件会指向稳定上下文文件：

- `.embedded_agent_codegen/context/project_metadata.json`
- `.embedded_agent_codegen/context/agent_context_contract.md`
- `.embedded_agent_codegen/context/requirements.md`
- `.embedded_agent_codegen/context/hardware_summary.json`
- `.embedded_agent_codegen/context/hardware_knowledge.md`
- `.embedded_agent_codegen/context/pin_map.json`
- `.embedded_agent_codegen/context/sdk_manifest.json`
- `.embedded_agent_codegen/context/sdk_relevant_api.md`
- `.embedded_agent_codegen/context/platform_development_guide.md`
- `.embedded_agent_codegen/context/codegen_skills/index.md`
- `.embedded_agent_codegen/context/module_docs/`

边界与验收：

- 只修改当前嵌入式工程中的项目特有文件，例如应用代码、板级胶水代码、模块驱动、构建增量和 README。
- 严禁修改 `ThirdParty` 下的厂商 SDK、`AGENTS.md`、`opencode.json` 和 `.embedded_agent_codegen/`。
- 需要确认 HAL/CMSIS/厂商 SDK 接口、宏定义或示例用法时，可以只读 `ThirdParty` 中的相关文件；不要全量扫描 SDK。
- embedded-agent 只提供项目上下文，不再充当代码生成智能体；完整生成、读取、编辑、构建和修复流程由你作为 OpenCode agent 负责。
- 先读任务、需求文档和相关工程文件；具体生成哪些业务代码、哪些文件、每个文件职责，必须来自 `requirements.md` 中的“结构化需求摘要”和“生成文件树”，不要因为开发板存在某个外设就自动生成无关功能。
- 任务提示只描述通用工作方式；具体硬件、具体需求和具体文件规划都必须从上下文文件读取，不要从提示词或历史项目反推。
- `requirements.md` 是需求主入口；除非摘要缺失或冲突，不要读取完整需求对话日志。
- `platform_development_guide.md` 只提供当前平台工程方法和常见坑排查；不得覆盖 `requirements.md`、`pin_map.json`、`hardware_knowledge.md` 的具体项目事实。
- `codegen_skills/index.md` 提供通用嵌入式 C、CPU 架构和目标芯片 SDK 的代码安全约束；它只限制实现质量，不新增业务功能。
- 默认推荐使用用户上传的 CubeMX Makefile/CMake 工程作为基座；未上传时才使用内置模板兜底。
- 通用工程骨架、模块目录和构建接入必须以 `requirements.md` 和 `contracts/` 中的当前平台契约为准。
- `driver_api` 只做对外入口和业务编排；`main` 保持短小，只做系统初始化和调度。
- 新增源文件后必须确认构建入口已纳入这些源文件，不能只创建文件但不参与构建。
- 新增和修改的源码注释、接口说明和 README 说明必须使用中文；代码标识符、路径、宏名、寄存器名保持原样。
- 延时、超时和周期调度必须使用定时器 tick、`HAL_GetTick()` 差值或必要的 TIM 状态机；不要在业务路径新增阻塞式 `HAL_Delay` 或忙等延时。
- 完整工程生成或修复任务完成前必须运行 `make all` 或任务文件中指定的构建命令；CubeMX Makefile 不要默认使用 `make build`，因为 `build` 经常是目录目标而不是编译目标。
- 禁止留下 TODO、占位实现、空函数、仅 `(void)param` 的伪实现。
- 调试串口日志必须能被烧录后打开串口的流水线捕获；启动日志容易错过时，应在主循环早期周期性重复输出运行摘要。
- 可恢复异常使用 `[WARN]`，致命异常才使用 `[ERROR]`；不要在普通状态日志中输出 `[FAIL]` 或 fail 字样。
- 为了提高模型缓存命中率，不要把上下文文件全文复制到最终回答；按需读取、按需修改。
- 调试修复任务是实际执行任务，不是问答咨询；如果定位到软件问题，必须在同一轮继续调用 edit/patch 修改文件并运行构建验证，不能只输出分析后停住。
- 调试修复优先读取 `repair_context.json`、`project_state.json` 和 focus_files 中的少数相关文件；同一文件不要反复读取，除非验证失败后确实需要二次确认。
- 如果 `repair_context.json` 的 latest_reports 中已有 static_quality findings，先按 finding 的 path/line/kind 做定点修复；根因假设保持简短，不要重复长篇推理。
"""


def _opencode_config(config: CodeAgentConfig) -> dict[str, Any]:
    permission = {
        "read": {"*": "allow", "*.env": "deny", "*.env.*": "deny"},
        "list": "allow",
        "glob": "allow",
        "grep": "allow",
        "edit": {
            "*": "allow",
            "ThirdParty/**": "deny",
            "AGENTS.md": "deny",
            "opencode.json": "deny",
            ".embedded_agent_codegen/**": "deny",
        },
        "bash": {
            "*": "allow",
            "rm *": "deny",
            "rm -rf *": "deny",
            "git *": "deny",
            "curl *": "deny",
            "wget *": "deny",
        },
        "external_directory": "deny",
        "webfetch": "deny",
        "websearch": "deny",
        "repo_clone": "deny",
        "repo_overview": "deny",
        "question": "deny",
        "plan_enter": "deny",
        "plan_exit": "deny",
    }
    agent_config: dict[str, Any] = {
        "mode": "primary",
        "description": "嵌入式固件工程生成和小步修复。",
        "steps": 80,
        "permission": permission,
        "prompt": (
            "你是嵌入式固件工程师。必须先读取 "
            "`.embedded_agent_codegen/context/task.md`，再按任务文件和 AGENTS.md 的约束修改工程。"
            "优先使用 OpenCode 工具完成真实文件修改和构建验证；上下文文件按需读取以提高缓存命中率。"
        ),
    }
    if config.model:
        agent_config["model"] = config.model
    if config.variant:
        agent_config["variant"] = config.variant
    return {
        "$schema": "https://opencode.ai/config.json",
        "share": "disabled",
        "instructions": ["AGENTS.md"],
        "permission": permission,
        "agent": {
            "embedded-stm32": agent_config,
        },
    }


def _event_log_path(work_dir: Path, round_index: int, phase: str, batch: str | None) -> Path:
    safe_phase = re_safe(phase)
    safe_batch = re_safe(batch or "single")
    return work_dir / "logs" / OPENCODE_EVENT_LOG_DIR / f"round_{round_index}_{safe_phase}_{safe_batch}.jsonl"


def re_safe(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in value)[:80] or "event"


def _parse_json_events(stdout: str) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    events: list[dict[str, Any]] = []
    text_parts: list[str] = []
    non_json: list[str] = []
    for line in stdout.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            non_json.append(line)
            continue
        if not isinstance(event, dict):
            non_json.append(line)
            continue
        events.append(event)
        if event.get("type") == "text":
            part = event.get("part")
            if isinstance(part, dict):
                text = part.get("text")
                if isinstance(text, str):
                    text_parts.append(text)
    return events, text_parts, non_json


def _pipe_reader(stream_name: str, pipe: TextIO | None, line_queue: queue.Queue[tuple[str, str | None]]) -> None:
    try:
        if pipe:
            for line in pipe:
                line_queue.put((stream_name, line))
    finally:
        if pipe:
            pipe.close()
        line_queue.put((stream_name, None))


def _opencode_line_is_meaningful(line: str) -> bool:
    clean = line.strip()
    if not clean:
        return False
    try:
        event = json.loads(clean)
    except json.JSONDecodeError:
        return True
    if not isinstance(event, dict):
        return True
    event_type = str(event.get("type") or "")
    if event_type == "step_start":
        return False
    if event_type in {"text", "tool_use", "error"}:
        return True
    if event_type in {"reasoning", "step_start", "step_finish"}:
        return False
    part = event.get("part")
    if isinstance(part, dict) and any(part.get(key) for key in ("text", "tool", "state", "error")):
        return True
    return event_type not in {"", "heartbeat"}


def _is_noisy_opencode_stderr(line: str) -> bool:
    return "OPENCODE_SERVER_PASSWORD is not set" in line


def _handle_opencode_stdout_line(
    line: str,
    log_handle: TextIO,
    raw_events: list[dict[str, Any]],
    text_parts: list[str],
    non_json_lines: list[str],
    round_index: int,
    phase: str,
    title: str,
    batch: str | None,
    on_event: Callable[[str, dict[str, Any]], None] | None,
) -> None:
    clean = line.strip()
    if not clean:
        return
    try:
        event = json.loads(clean)
    except json.JSONDecodeError:
        non_json_lines.append(clean)
        if on_event:
            _emit_opencode_stdout(clean, round_index, phase, title, batch, on_event)
        return
    if not isinstance(event, dict):
        non_json_lines.append(clean)
        if on_event:
            _emit_opencode_stdout(clean, round_index, phase, title, batch, on_event)
        return

    raw_events.append(event)
    log_handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
    log_handle.flush()

    if event.get("type") == "text":
        part = event.get("part")
        if isinstance(part, dict):
            text = part.get("text")
            if isinstance(text, str):
                text_parts.append(text)

    _emit_opencode_event(event, round_index, phase, title, batch, on_event)


def _emit_opencode_stdout(
    line: str,
    round_index: int,
    phase: str,
    title: str,
    batch: str | None,
    on_event: Callable[[str, dict[str, Any]], None],
) -> None:
    base = {"round": round_index, "phase": phase, "title": title, "batch": batch, "backend": "opencode"}
    on_event(
        "opencode_event",
        {
            **base,
            "kind": "stdout",
            "raw_type": "stdout",
            "label": "进程输出",
            "summary": _limit(line, 240),
            "detail": _limit(line, 4000),
        },
    )


def _emit_opencode_events(
    events: list[dict[str, Any]],
    round_index: int,
    phase: str,
    title: str,
    batch: str | None,
    on_event: Callable[[str, dict[str, Any]], None] | None,
) -> None:
    if not on_event:
        return
    for event in events:
        _emit_opencode_event(event, round_index, phase, title, batch, on_event)


def _emit_opencode_event(
    event: dict[str, Any],
    round_index: int,
    phase: str,
    title: str,
    batch: str | None,
    on_event: Callable[[str, dict[str, Any]], None] | None,
) -> None:
    if not on_event:
        return
    base = {"round": round_index, "phase": phase, "title": title, "batch": batch, "backend": "opencode"}
    event_type = str(event.get("type") or "unknown")
    part = event.get("part") if isinstance(event.get("part"), dict) else {}
    timestamp = event.get("timestamp")
    session_id = str(event.get("sessionID") or part.get("sessionID") or "")
    parent_session_id = str(event.get("parentSessionID") or "")
    root_session_id = str(event.get("rootSessionID") or "")
    subagent = event.get("subagent") if isinstance(event.get("subagent"), dict) else None
    is_subagent = bool(event.get("isSubagent") or parent_session_id)
    session_label = _session_label(session_id, is_subagent, subagent)
    base.update(
        {
            "session_id": session_id,
            "root_session_id": root_session_id,
            "parent_session_id": parent_session_id,
            "is_subagent": is_subagent,
            "subagent": subagent,
            "session_label": session_label,
        }
    )
    if event_type == "text":
        text = str(part.get("text") or "")
        if text:
            on_event("llm_delta", {**base, "content_delta": text, "reasoning_delta": ""})
            on_event(
                "opencode_event",
                {
                    **base,
                    "kind": "assistant",
                    "raw_type": event_type,
                    "timestamp": timestamp,
                    "label": "输出",
                    "summary": _first_line(text, "输出文本"),
                    "detail": _limit(text, 8000),
                },
            )
    elif event_type == "reasoning":
        text = str(part.get("text") or "")
        if text:
            on_event("llm_delta", {**base, "content_delta": "", "reasoning_delta": text})
            on_event(
                "opencode_event",
                {
                    **base,
                    "kind": "reasoning",
                    "raw_type": event_type,
                    "timestamp": timestamp,
                    "label": "思考",
                    "summary": _first_line(text, "thinking block"),
                    "detail": _limit(text, 8000),
                },
            )
    elif event_type == "tool_use":
        _emit_tool_event(part, base, event_type, timestamp, on_event)
    elif event_type in {"step_start", "step_finish"}:
        _emit_step_event(part, base, event_type, timestamp, on_event)
    elif event_type == "error":
        error_text = _format_error(event.get("error"))
        on_event("llm_error", {**base, "error": event.get("error")})
        on_event(
            "opencode_event",
            {
                **base,
                "kind": "error",
                "raw_type": event_type,
                "timestamp": timestamp,
                "label": _error_label(error_text),
                "summary": _first_line(error_text, "error"),
                "detail": _limit(error_text, 8000),
            },
        )
    elif event_type == "bridge":
        text = str(part.get("text") or "OpenCode 源码 bridge 事件")
        on_event(
            "opencode_event",
            {
                **base,
                "kind": "process",
                "raw_type": event_type,
                "timestamp": timestamp,
                "label": "OpenCode 源码 bridge",
                "summary": _first_line(text, "bridge event"),
                "detail": _limit(text, 8000),
            },
        )
    elif event_type == "subagent_session":
        label = session_label or "子智能体"
        detail = json.dumps(_compact_event(event), ensure_ascii=False, indent=2)
        on_event(
            "opencode_event",
            {
                **base,
                "kind": "process",
                "raw_type": event_type,
                "timestamp": timestamp,
                "label": f"子智能体会话: {label}",
                "summary": f"{label} 已启动",
                "detail": _limit(detail, 8000),
            },
        )
    else:
        on_event(
            "opencode_event",
            {
                **base,
                "kind": "event",
                "raw_type": event_type,
                "timestamp": timestamp,
                "label": f"事件: {event_type}",
                "summary": _limit(json.dumps(_compact_event(event), ensure_ascii=False), 240),
                "detail": _limit(json.dumps(event, ensure_ascii=False, indent=2), 8000),
            },
        )


def _emit_tool_event(
    part: dict[str, Any],
    base: dict[str, Any],
    event_type: str,
    timestamp: Any,
    on_event: Callable[[str, dict[str, Any]], None],
) -> None:
    tool = str(part.get("tool") or "opencode_tool")
    state = part.get("state") if isinstance(part.get("state"), dict) else {}
    status = str(state.get("status") or "unknown")
    metadata = state.get("metadata") if isinstance(state.get("metadata"), dict) else {}
    interrupted = bool(metadata.get("interrupted"))
    if interrupted and status.lower() in {"error", "failed"}:
        status = "cancelled"
    title = str(state.get("title") or part.get("callID") or tool)
    input_value = state.get("input")
    output = str(state.get("output") or state.get("error") or "")
    elapsed = _elapsed_seconds(state.get("time"))
    action, target = _tool_action_target(tool, input_value, title, output)
    status_label = _status_label(status)
    label = "工具调用已取消" if interrupted else f"{action}: {target}" if target else action
    summary_bits = [status_label]
    if interrupted:
        summary_bits.append("OpenCode 中断了重复或过期的工具调用")
    if target:
        summary_bits.append(target)
    preview = _tool_output_preview(tool, output)
    if preview:
        summary_bits.append(_limit(preview, 120))
    detail_parts = [
        f"工具: {tool}",
        f"状态: {status_label} ({status})",
        f"动作: {action}",
        f"目标: {target or '-'}",
        f"标题: {title}",
    ]
    if interrupted:
        detail_parts.append("说明: OpenCode 标记 metadata.interrupted=true，通常表示并行/过期工具调用被主动取消，不是本项目工具层执行失败。")
    if input_value not in (None, {}, []):
        detail_parts.extend(["", "input:", _limit(json.dumps(input_value, ensure_ascii=False, indent=2), 4000)])
    if metadata:
        detail_parts.extend(["", "metadata:", _limit(json.dumps(metadata, ensure_ascii=False, indent=2), 2000)])
    if output:
        detail_parts.extend(["", "output:", _limit(output, 8000)])
    on_event(
        "opencode_event",
        {
            **base,
            "kind": "tool",
            "raw_type": event_type,
            "timestamp": timestamp,
            "label": label,
            "summary": " · ".join(summary_bits),
            "detail": "\n".join(detail_parts),
            "tool": tool,
            "status": status,
            "action": action,
            "target": target,
            "input": input_value,
            "output": _limit(output, 8000),
            "elapsed_seconds": elapsed,
        },
    )


def _emit_step_event(
    part: dict[str, Any],
    base: dict[str, Any],
    event_type: str,
    timestamp: Any,
    on_event: Callable[[str, dict[str, Any]], None],
) -> None:
    finish = event_type == "step_finish"
    tokens = part.get("tokens") if isinstance(part.get("tokens"), dict) else {}
    cache = tokens.get("cache") if isinstance(tokens.get("cache"), dict) else {}
    detail_parts = [
        f"event: {event_type}",
        f"snapshot: {part.get('snapshot') or '-'}",
    ]
    if finish:
        detail_parts.extend(
            [
                f"reason: {part.get('reason') or '-'}",
                f"cost: {part.get('cost') if part.get('cost') is not None else '-'}",
                f"tokens: input={tokens.get('input', '-')} output={tokens.get('output', '-')} reasoning={tokens.get('reasoning', '-')}",
                f"cache: read={cache.get('read', '-')} write={cache.get('write', '-')}",
            ]
        )
    on_event(
        "opencode_event",
        {
            **base,
            "kind": "step",
            "raw_type": event_type,
            "timestamp": timestamp,
            "label": "步骤完成" if finish else "步骤开始",
            "summary": _step_summary(part, finish),
            "detail": "\n".join(detail_parts),
            "tokens": tokens,
        },
    )


def _status_label(status: str) -> str:
    return {
        "completed": "完成",
        "running": "运行中",
        "pending": "等待",
        "failed": "失败",
        "error": "错误",
        "cancelled": "已取消",
    }.get(status.lower(), status or "未知")


def _tool_action_target(tool: str, input_value: Any, title: str, output: str) -> tuple[str, str]:
    name = tool.lower()
    data = input_value if isinstance(input_value, dict) else {}
    file_path = _first_present(data, "filePath", "filepath", "file", "path")
    command = _first_present(data, "command", "cmd")
    pattern = _first_present(data, "pattern", "glob", "query")

    if name == "read":
        return "读取文件", _short_tool_path(file_path or title or _path_from_output(output))
    if name in {"edit", "write", "patch", "multiedit"}:
        return "修改文件", _short_tool_path(file_path or title or _path_from_output(output))
    if name == "glob":
        base = _short_tool_path(data.get("path") or title)
        target = str(pattern or "")
        if base and target and target not in base:
            return "匹配文件", _join_path_hint(base, target)
        return "匹配文件", _short_tool_path(target or base or title)
    if name in {"grep", "search"}:
        target = str(pattern or data.get("regex") or data.get("query") or title or "")
        path = _short_tool_path(data.get("path") or data.get("include") or "")
        if path and target:
            return "搜索文本", f"{target} @ {path}"
        return "搜索文本", target
    if name in {"list", "ls"}:
        return "列目录", _short_tool_path(file_path or title)
    if name in {"bash", "shell", "run"}:
        return "执行命令", _limit(str(command or title), 160)
    if name in {"todowrite", "todo_write"}:
        return "更新任务列表", ""
    if name in {"webfetch", "fetch"}:
        return "读取网页", _limit(str(data.get("url") or title), 160)
    if name in {"websearch", "search_web"}:
        return "搜索网页", _limit(str(data.get("query") or title), 160)
    return f"调用工具 {tool}", _short_tool_path(file_path or command or pattern or title)


def _first_present(data: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = data.get(key)
        if value not in (None, "", [], {}):
            return value
    return None


def _path_from_output(output: str) -> str:
    match = re.search(r"<path>(.*?)</path>", output, flags=re.DOTALL)
    return match.group(1).strip() if match else ""


def _tool_output_preview(tool: str, output: str) -> str:
    if tool.lower() == "read":
        return ""
    for line in output.splitlines():
        clean = line.strip()
        if not clean or clean.startswith(("<path>", "<type>", "<content>")):
            continue
        if "/stm32_project/" in clean or "/output/stm32_project" in clean:
            return _short_tool_path(clean)
        return _limit(clean, 240)
    return ""


def _short_tool_path(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    text = text.replace("\\", "/")
    for marker in ("/stm32_project/", "/output/"):
        if marker in text:
            text = text.split(marker, 1)[1]
            if marker == "/output/" and text.startswith("stm32_project/"):
                text = text.removeprefix("stm32_project/")
            break
    text = text.strip("/")
    if text == "stm32_project":
        return "."
    return _limit(text, 180)


def _join_path_hint(base: str, pattern: str) -> str:
    base = base.rstrip("/")
    pattern = pattern.lstrip("/")
    if not base:
        return pattern
    if base == ".":
        return pattern
    return f"{base}/{pattern}"


def _maybe_emit_live_file_changes(
    project_dir: Path,
    baseline: dict[str, dict[str, Any]],
    emitted: set[str],
    last_poll: float,
    round_index: int,
    phase: str,
    title: str,
    batch: str | None,
    on_event: Callable[[str, dict[str, Any]], None] | None,
) -> tuple[float, bool]:
    if not on_event:
        return last_poll, False
    now = time.time()
    if last_poll and now - last_poll < 1.0:
        return last_poll, False
    current = _project_fingerprints(project_dir)
    changed = _changed_keys(baseline, current)
    fresh = [path for path in changed if path not in emitted]
    if fresh:
        emitted.update(fresh)
        on_event(
            "opencode_file_touched",
            {
                "round": round_index,
                "phase": phase,
                "title": title,
                "batch": batch,
                "backend": "opencode",
                "files": fresh[:80],
                "count": len(fresh),
            },
        )
    return now, bool(fresh)


def _project_fingerprints(project_dir: Path) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    if not project_dir.exists():
        return result
    for root, dirnames, filenames in os.walk(project_dir):
        dirnames[:] = [name for name in dirnames if name not in _SKIP_FINGERPRINT_DIRS]
        root_path = Path(root)
        for filename in filenames:
            path = root_path / filename
            relative = path.relative_to(project_dir).as_posix()
            if relative in _CONTROL_FILES:
                continue
            result[relative] = _fingerprint(path)
    return result


def _control_fingerprints(project_dir: Path) -> dict[str, dict[str, Any]]:
    return {name: _fingerprint(project_dir / name) for name in sorted(_CONTROL_FILES) if (project_dir / name).exists()}


def _tree_fingerprints(root: Path) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    if not root.exists():
        return result
    for dirpath, _dirnames, filenames in os.walk(root):
        base = Path(dirpath)
        for filename in filenames:
            path = base / filename
            result[path.relative_to(root).as_posix()] = _fingerprint(path)
    return result


def _fingerprint(path: Path) -> dict[str, Any]:
    if not path.exists() or not path.is_file():
        return {"exists": False, "bytes": 0, "sha256": None}
    try:
        data = path.read_bytes()
    except OSError:
        return {"exists": False, "bytes": 0, "sha256": None}
    return {"exists": True, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _changed_keys(before: dict[str, dict[str, Any]], after: dict[str, dict[str, Any]]) -> list[str]:
    keys = sorted(set(before) | set(after))
    return [key for key in keys if before.get(key) != after.get(key)]


def _write_text_if_changed(path: Path, content: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8", errors="ignore") == content:
        return False
    path.write_text(content, encoding="utf-8")
    return True


def _as_text(value: bytes | str | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _first_line(value: str, fallback: str) -> str:
    for line in value.splitlines():
        clean = line.strip()
        if clean:
            return _limit(clean, 240)
    return fallback


def _format_error(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        name = str(value.get("name") or "").strip()
        data = value.get("data") if isinstance(value.get("data"), dict) else {}
        message = str(data.get("message") or value.get("message") or "").strip()
        if name and message:
            return f"{name}: {message}"
        if message:
            return message
        if name:
            return name
    try:
        return json.dumps(value, ensure_ascii=False, indent=2)
    except TypeError:
        return str(value)


def _error_label(error_text: str) -> str:
    lower = error_text.lower()
    if "certificate" in lower or "tls" in lower or "ssl" in lower:
        return "模型网络/证书错误"
    return "错误"


def _session_label(session_id: str, is_subagent: bool, subagent: dict[str, Any] | None) -> str:
    if not session_id:
        return ""
    if not is_subagent:
        return "主会话"
    if subagent:
        label = str(subagent.get("label") or "").strip()
        description = str(subagent.get("description") or subagent.get("title") or "").strip()
        if label and description:
            return f"{label} · {description}"
        if label:
            return label
        if description:
            return description
    return f"子会话 {session_id[-6:]}"


def _compact_event(event: dict[str, Any]) -> dict[str, Any]:
    result = {key: value for key, value in event.items() if key != "part"}
    part = event.get("part")
    if isinstance(part, dict):
        result["part"] = {
            key: part.get(key)
            for key in ("id", "type", "tool", "callID")
            if part.get(key) is not None
        }
    return result


def _elapsed_seconds(time_value: Any) -> float | None:
    if not isinstance(time_value, dict):
        return None
    start = time_value.get("start")
    end = time_value.get("end")
    if not isinstance(start, (int, float)) or not isinstance(end, (int, float)):
        return None
    delta = max(0.0, float(end) - float(start))
    if delta > 100:
        delta = delta / 1000.0
    return round(delta, 3)


def _step_summary(part: dict[str, Any], finish: bool) -> str:
    snapshot = str(part.get("snapshot") or "").strip()
    if not finish:
        return snapshot or "started"
    reason = str(part.get("reason") or "finished")
    tokens = part.get("tokens") if isinstance(part.get("tokens"), dict) else {}
    cache = tokens.get("cache") if isinstance(tokens.get("cache"), dict) else {}
    cache_text = ""
    if cache:
        cache_text = f" · cache read={cache.get('read', '-')} write={cache.get('write', '-')}"
    return f"{reason} · tokens input={tokens.get('input', '-')} output={tokens.get('output', '-')}{cache_text}"


def _limit(value: str, limit: int) -> str:
    return value if len(value) <= limit else value[:limit] + "\n...[已截断]..."
