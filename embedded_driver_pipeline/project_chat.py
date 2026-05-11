from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from .config import ModelConfig
from .document_router import select_relevant_chunks
from .llm import OpenAICompatibleClient
from .project_workspace import (
    ProjectWorkspace,
    append_chat,
    hardware_facts,
    parsed_artifact_context,
    read_chat,
    refresh_project_context,
)


def chat_with_project(
    workspace: ProjectWorkspace,
    user_message: str,
    models: ModelConfig | None = None,
    on_stream_delta: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    models = models or ModelConfig()
    context = refresh_project_context(workspace)
    retrieved_chunks = select_relevant_chunks(workspace.root, user_message)
    parsed_hardware = parsed_artifact_context(workspace)
    facts = hardware_facts(workspace)
    history = read_chat(workspace, limit=20)
    client = OpenAICompatibleClient(
        base_url=models.deepseek_base_url,
        api_key_env=models.deepseek_api_key_env,
        model=models.deepseek_model,
        call_log=workspace.root / "logs" / "model_calls.jsonl",
        timeout_seconds=models.deepseek_timeout_seconds,
    )

    messages = _messages(workspace.name, context, retrieved_chunks, parsed_hardware, facts, history, user_message)
    append_chat(workspace, "user", user_message)
    response = client.chat_completions(
        {
            "model": models.deepseek_model,
            "messages": messages,
            "thinking": {"type": "enabled"},
            "reasoning_effort": models.reasoning_effort,
            "max_tokens": min(models.deepseek_max_tokens, 12000),
            "stream": models.deepseek_stream,
            "stream_options": {"include_usage": True} if models.deepseek_stream else None,
        },
        input_files=[workspace.context_path],
        on_stream_delta=on_stream_delta,
    )
    usage = response.raw.get("usage") or {}
    reasoning_content = _reasoning_content(response.raw)
    append_chat(workspace, "assistant", response.content, usage=usage, reasoning_content=reasoning_content)
    write_requirements_log(workspace)
    return {
        "reply": response.content,
        "reasoning_content": reasoning_content,
        "usage": usage,
        "cache": {
            "prompt_cache_hit_tokens": usage.get("prompt_cache_hit_tokens", 0),
            "prompt_cache_miss_tokens": usage.get("prompt_cache_miss_tokens", 0),
        },
        "retrieved_chunks": [
            {key: value for key, value in chunk.items() if key != "text"}
            for chunk in retrieved_chunks
        ],
        "parsed_artifacts": [
            {key: value for key, value in item.items() if key != "text"}
            for item in parsed_hardware
        ],
        "hardware_facts": facts,
    }


def _reasoning_content(raw: dict[str, Any]) -> str:
    choices = raw.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    value = message.get("reasoning_content")
    return str(value or "")


def _messages(
    project_name: str,
    context: dict[str, Any],
    retrieved_chunks: list[dict[str, Any]],
    parsed_hardware: list[dict[str, Any]],
    facts: dict[str, Any],
    history: list[dict[str, Any]],
    user_message: str,
) -> list[dict[str, str]]:
    stable_context = {
        "project_name": project_name,
        "context_digest": context.get("digest"),
        "files": context.get("files", []),
        "document_index": context.get("document_index", {}),
        "parsed_artifacts": [
            {key: value for key, value in item.items() if key != "text_excerpt"}
            for item in context.get("parsed_artifacts", [])
        ],
        "hardware_facts_available": bool(facts),
    }
    messages: list[dict[str, str]] = [
        {
            "role": "system",
            "content": (
                "你是嵌入式 STM32 需求澄清与工程规划助手。"
                "你必须优先依据项目目录中的原理图、手册、BOM、已解析硬件证据和用户消息。"
                "如果历史 assistant 回复、常见开发板默认值、或你的先验知识与 pin_map/hardware_facts 冲突，必须以 pin_map/hardware_facts 为准。"
                "不要把通用 STM32F103/BluePill 默认引脚当成本项目事实。"
                "最终 STM32 工程必须直接复制并使用本地 STM32Cube HAL/CMSIS 文件，"
                "DeepSeek 只负责生成与本地 SDK 有差异的项目文件、板级代码、应用代码和模块驱动。"
                "先澄清目标芯片、开发板功能、外设、验证方式；再形成可执行的驱动生成需求。"
                "为了命中 DeepSeek context cache，稳定项目上下文放在本轮对话前缀中。"
            ),
        },
        {
            "role": "user",
            "content": "稳定项目上下文 / Stable project context:\n" + _stable_json(stable_context),
        },
        {
            "role": "assistant",
            "content": "已读取稳定项目上下文。请继续提供或确认本轮需求。",
        },
    ]
    if parsed_hardware:
        messages.append(
            {
                "role": "user",
                "content": "Kimi 已解析的原理图硬件证据，优先用于回答硬件连接/引脚/外设问题。不要用历史猜测覆盖这些证据:\n"
                + _stable_json({"parsed_artifacts": parsed_hardware}),
            }
        )
        messages.append({"role": "assistant", "content": "已读取 Kimi 原理图解析结果。"})
    if retrieved_chunks:
        messages.append(
            {
                "role": "user",
                "content": "本轮从项目模块手册/文本资料检索到的相关内容:\n" + _stable_json({"chunks": retrieved_chunks}),
            }
        )
        messages.append({"role": "assistant", "content": "已读取本轮相关文本资料。"})
    for record in history[-12:]:
        role = record.get("role")
        content = record.get("content")
        if role == "assistant" and facts:
            continue
        if role in {"user", "assistant"} and isinstance(content, str):
            messages.append({"role": role, "content": content})
    if facts:
        messages.append(
            {
                "role": "user",
                "content": "当前权威硬件事实，来自 output/pin_map.json。回答当前问题和生成需求时必须以此为准:\n"
                + _stable_json(facts),
            }
        )
        messages.append({"role": "assistant", "content": "已读取当前权威硬件事实，并会忽略与其冲突的历史推测。"})
    messages.append({"role": "user", "content": user_message})
    return messages


def _stable_json(data: dict[str, Any]) -> str:
    import json

    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2)


def write_requirements_log(workspace: ProjectWorkspace) -> None:
    history = read_chat(workspace, limit=200)
    facts = hardware_facts(workspace)
    lines = [
        f"# Project Requirements: {workspace.name}",
        "",
        "This file is generated from user requirements and authoritative parsed hardware facts.",
        "",
    ]
    if facts:
        lines.extend(
            [
                "## Authoritative Hardware Facts",
                "",
                "```json",
                _stable_json(facts),
                "```",
                "",
            ]
        )
    lines.extend(["## User Requirements", ""])
    for record in history:
        role = record.get("role", "unknown")
        if role != "user":
            continue
        content = str(record.get("content", "")).strip()
        if not content:
            continue
        lines.extend(["### user", "", content, ""])
    (workspace.root / "requirements.md").write_text("\n".join(lines), encoding="utf-8")
