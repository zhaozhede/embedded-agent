from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

from .config import ModelConfig
from .document_router import select_relevant_chunks
from .llm import OpenAICompatibleClient
from .manual_library import search_project_manuals, selected_manual_catalog_for_project
from .platform_rules import platform_contract_path, platform_display_name
from .prompt_language import CHINESE_VISIBLE_REASONING_RULE
from .cubemx_project import project_base_for_output
from .project_workspace import (
    ProjectWorkspace,
    append_chat,
    hardware_facts,
    parsed_artifact_context,
    read_chat,
    refresh_project_context,
)

MAX_LOCAL_TOOL_ROUNDS = 6
MAX_MANUAL_TOOL_ROUNDS = MAX_LOCAL_TOOL_ROUNDS
REQUIREMENTS_SUMMARY_START = "<embedded-agent-requirements-summary>"
REQUIREMENTS_SUMMARY_END = "</embedded-agent-requirements-summary>"


def chat_with_project(
    workspace: ProjectWorkspace,
    user_message: str,
    models: ModelConfig | None = None,
    on_stream_delta: Callable[[dict[str, Any]], None] | None = None,
    manual_root: Path | None = None,
) -> dict[str, Any]:
    models = models or ModelConfig()
    context = refresh_project_context(workspace)
    project_base = project_base_for_output(workspace.output_dir)
    parsed_hardware = parsed_artifact_context(workspace)
    facts = hardware_facts(workspace)
    retrieval_query = _retrieval_query(user_message, facts)
    if _document_index_has_protocol_data(context):
        retrieval_query += (
            "\n通信协议 Excel 表格 帧头 帧格式 包头 长度 功能字 数据字段 校验 校验位 "
            "波特率 输出频率 默认返回频率 加速度 角速度 角度 IMU I2C 地址 OLED 分辨率"
        )
    retrieved_chunks = select_relevant_chunks(workspace.root, retrieval_query)
    manual_catalog = selected_manual_catalog_for_project(workspace, manual_root) if manual_root else []
    retrieved_manual_chunks = (
        search_project_manuals(workspace, manual_root, _retrieval_query(user_message, facts), limit=4, max_chars=10_000)
        if manual_root
        else []
    )
    history = read_chat(workspace, limit=20)
    client = OpenAICompatibleClient(
        base_url=models.deepseek_base_url,
        api_key_env=models.deepseek_api_key_env,
        model=models.deepseek_model,
        call_log=workspace.root / "logs" / "model_calls.jsonl",
        timeout_seconds=models.deepseek_timeout_seconds,
    )

    messages = _messages(
        workspace.name,
        context,
        retrieved_chunks,
        retrieved_manual_chunks,
        manual_catalog,
        parsed_hardware,
        facts,
        history,
        user_message,
        project_base,
    )
    append_chat(workspace, "user", user_message)
    payload = {
        "model": models.deepseek_model,
        "messages": messages,
        "thinking": {"type": "enabled"},
        "reasoning_effort": models.reasoning_effort,
        "max_tokens": models.deepseek_max_tokens,
        "stream": models.deepseek_stream,
        "stream_options": {"include_usage": True} if models.deepseek_stream else None,
    }
    project_docs_available = _project_docs_available(context)
    manuals_available = bool(manual_root and manual_catalog)
    local_tools = _local_search_tools(project_docs_available=project_docs_available, manuals_available=manuals_available)
    if local_tools:
        payload["tools"] = local_tools
        payload["tool_choice"] = "auto"
    response = client.chat_completions(payload, input_files=[workspace.context_path], on_stream_delta=on_stream_delta)
    tool_results: list[dict[str, Any]] = []
    if local_tools:
        tool_rounds = 0
        while _tool_calls(response.raw) and tool_rounds < MAX_LOCAL_TOOL_ROUNDS:
            tool_rounds += 1
            messages = _messages_with_tool_results(
                messages,
                response.raw,
                workspace,
                manual_root,
                _tool_calls(response.raw),
                tool_results,
                on_stream_delta,
            )
            followup_payload = dict(payload)
            followup_payload["messages"] = messages
            response = client.chat_completions(
                followup_payload,
                input_files=[workspace.context_path],
                on_stream_delta=on_stream_delta,
            )
        if _tool_calls(response.raw):
            messages = _messages_with_tool_results(
                messages,
                response.raw,
                workspace,
                manual_root,
                _tool_calls(response.raw),
                tool_results,
                on_stream_delta,
            )
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "本地检索工具调用轮数已达系统上限。"
                        "请基于已返回的项目资料和手册片段给出当前可确认结论；"
                        "如果仍缺少依据，请明确列出缺少哪条证据，不要继续调用工具。"
                    ),
                }
            )
            followup_payload = {
                key: value
                for key, value in payload.items()
                if key not in {"tools", "tool_choice"}
            }
            followup_payload["messages"] = messages
            if on_stream_delta:
                on_stream_delta(
                    {
                        "content": (
                            f"\n\n> [本地检索工具] 已达到 {MAX_LOCAL_TOOL_ROUNDS} 轮调用上限，"
                            "停止继续检索并要求模型基于已有片段总结。\n\n"
                        )
                    }
                )
            response = client.chat_completions(
                followup_payload,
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
        "retrieved_manual_chunks": [
            {key: value for key, value in chunk.items() if key != "text"}
            for chunk in retrieved_manual_chunks
        ],
        "manual_tool_results": tool_results,
        "local_tool_results": tool_results,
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
    retrieved_manual_chunks: list[dict[str, Any]],
    manual_catalog: list[dict[str, Any]],
    parsed_hardware: list[dict[str, Any]],
    facts: dict[str, Any],
    history: list[dict[str, Any]],
    user_message: str,
    project_base: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    latest_summary = _latest_requirements_summary(history)
    project_base = project_base or {"type": "template", "toolchain": "template"}
    vendor, chip = _target_from_context(context, facts)
    stable_context = {
        "project_name": project_name,
        "context_digest": context.get("digest"),
        "files": context.get("files", []),
        "document_index": context.get("document_index", {}),
        "selected_manuals_available": any(
            item.get("path") == "derived/selected_manuals.md"
            for item in context.get("files", [])
        ),
        "selected_manual_catalog": manual_catalog,
        "parsed_artifacts": [
            {key: value for key, value in item.items() if key != "text_excerpt"}
            for item in context.get("parsed_artifacts", [])
        ],
        "hardware_facts_available": bool(facts),
        "latest_requirements_summary_available": bool(latest_summary),
        "project_base": project_base,
        "cubemx_ioc_summary": context.get("cubemx_ioc_summary", {"available": False}),
        "project_protocol_highlights": context.get("document_index", {}).get("protocol_highlights", []),
    }
    requirements_contract_prompt = _requirements_contract_prompt(vendor, chip)
    cubemx_overlay_contract_prompt = _cubemx_overlay_contract_prompt(vendor, chip)
    platform_name = platform_display_name(vendor, chip)
    project_base_prompt = (
        "如果稳定项目上下文中的 project_base.type=cubemx_project，需求摘要必须按 CubeMX 工程基座 + embedded-agent overlay 规划："
        "说明已有工程基座只做保留和最小接入，具体 overlay 路径、写入边界和禁止事项必须遵守 cubemx_overlay_contract。"
        f"cubemx_overlay_contract:\n{cubemx_overlay_contract_prompt}\n"
        if str(project_base.get("type") or "") == "cubemx_project"
        else "当前未检测到 CubeMX 工程基座；需求摘要按内置模板兜底规划，但应提示用户实际开发推荐上传 CubeMX Makefile/CMake 工程。\n"
    )
    messages: list[dict[str, str]] = [
        {
            "role": "system",
            "content": (
                f"你是嵌入式需求澄清与工程规划助手，当前平台层级为 {platform_name}。"
                "你必须优先依据项目目录中的原理图、手册、BOM、已解析硬件证据和用户消息。"
                "如果历史 assistant 回复、常见开发板默认值、或你的先验知识与 pin_map/hardware_facts 冲突，必须以 pin_map/hardware_facts 为准。"
                "不要把任何常见开发板默认引脚当成本项目事实。"
                "如果回答涉及用户上传的 Excel/表格通信协议、模块资料、项目说明文档，必须优先使用本轮已检索项目资料；"
                "稳定项目上下文中的 project_protocol_highlights 是当前项目上传 Excel/表格解析出的协议事实，"
                "可以直接用于需求摘要；如果其中已经包含帧头、校验、频率、数据字段、颜色语义，就不要再把这些列为待确认。"
                "接口/协议/参数章节必须把已确认的帧头、帧长、字段字节序、比例系数、校验算法、波特率、输出频率和样例帧整理成可直接实现的条目。"
                "协议、寄存器地址、从机地址、波特率等事实必须限定在对应模块内使用；不要把 IMU 协议表中的地址或寄存器事实套用到 OLED、ESP8266 等其他模块。"
                "如果片段不足且 project_doc_search 工具可用，先调用 project_doc_search 检索当前项目上传资料和派生解析结果。"
                "不要把 Excel/项目资料说成“手册检索未命中”；manual_search 只用于已选 PDF/手册库正文。"
                "如果回答涉及已选模块手册里的默认值、AT 命令、波特率、电源/复位/引脚约束，必须优先依据已检索手册片段；"
                "如果片段不足且 manual_search 工具可用，先调用 manual_search 检索手册正文，不要用常见值猜测。"
                "区分控制器芯片手册和具体模块资料；不要用控制器手册的通用规格覆盖用户给出的模块规格、原理图模块型号或项目资料。"
                "没有手册证据时明确说明未在已选手册中定位到依据。"
                "如果稳定项目上下文中的 cubemx_ioc_summary 已列出某外设、引脚、DMA 或 NVIC 配置，必须把它当作已上传 CubeMX 工程事实；"
                "不要再写“可能未配置”。只有当 CubeMX 摘要和原理图/需求冲突时，才作为风险要求人工确认。"
                "如果用户已明确给出工程参数（例如 OLED 分辨率、环形缓冲区大小、服务器地址、端口、SSID、页面布局），且当前硬件事实或资料没有直接冲突，应写入已确认需求并注明资源影响，不要反复列为待确认。"
                "默认推荐使用用户上传的 CubeMX Makefile/CMake 工程作为工程基座；未上传时才使用内置模板兜底。"
                "最终工程必须直接复用本地工程基座和本地厂商 SDK，"
                "需求对话只负责整理项目文件规划、板级代码、应用代码和模块驱动需求。"
                f"{project_base_prompt}"
                "如果 project_base.type=template，才按 embedded-agent 内置模板规划完整工程骨架。"
                "当前对话阶段只做需求澄清、硬件事实解释、风险提醒和生成计划。"
                "不要在需求对话里输出完整源码、完整 Makefile 或大量 file block；真正的代码生成必须等用户点击“生成工程”。"
                "如果用户要求写代码，请先把它整理成明确需求和接口约束，并提示：确认无误后按页面下一步打开代码智能体。"
                "不要告诉用户在聊天框输入“生成工程”；聊天输入只用于继续澄清需求，不能直接触发本地工程生成。"
                "先澄清目标芯片、开发板功能、外设、验证方式；再形成可执行的驱动生成需求。"
                "每次回复末尾必须维护一个结构化需求摘要块，格式严格为 "
                f"{REQUIREMENTS_SUMMARY_START} ... {REQUIREMENTS_SUMMARY_END}。"
                "摘要块是后续代码生成的主输入，必须通用适配任意开发板，不得依赖固定板卡、固定外设或历史项目。"
                f"{requirements_contract_prompt}"
                "如果信息缺失，写“待确认”，不要用常见开发板默认值或经验猜测补全。"
                "摘要块应简洁可执行，不复制完整原始对话，不输出源码。"
                "为了命中 DeepSeek context cache，稳定项目上下文放在本轮对话前缀中。"
                "默认使用中文思考和回答；除代码、路径、芯片型号、引脚名、宏名等技术标识符外，所有自然语言必须为中文。"
                f"{CHINESE_VISIBLE_REASONING_RULE}"
            ),
        },
        {
            "role": "user",
            "content": "稳定项目上下文：\n" + _stable_json(stable_context),
        },
        {
            "role": "assistant",
            "content": "已读取稳定项目上下文。请继续提供或确认本轮需求。",
        },
    ]
    if manual_catalog:
        messages.append(
            {
                "role": "user",
                "content": "项目已选手册清单和目录索引。这里只是索引，不是正文；需要具体依据时请使用 manual_search 工具检索:\n"
                + _stable_json({"manuals": manual_catalog}),
            }
        )
        messages.append({"role": "assistant", "content": "已读取项目已选手册索引。"})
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
    if retrieved_manual_chunks:
        messages.append(
            {
                "role": "user",
                "content": "系统按本轮问题预检索到的少量手册正文片段；如果仍不足，请继续调用 manual_search:\n"
                + _stable_json({"manual_chunks": retrieved_manual_chunks}),
            }
        )
        messages.append({"role": "assistant", "content": "已读取本轮预检索手册片段。"})
    if latest_summary:
        messages.append(
            {
                "role": "user",
                "content": "上一轮已经沉淀的结构化需求摘要。请在本轮回复末尾维护并更新它，不要回退为原始对话堆叠:\n"
                + latest_summary,
            }
        )
        messages.append({"role": "assistant", "content": "已读取上一轮结构化需求摘要，并会在本轮继续维护。"})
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
                "content": "当前权威硬件事实，来自 output/analysis/pin_map.json。回答当前问题和生成需求时必须以此为准:\n"
                + _stable_json(facts),
            }
        )
        messages.append({"role": "assistant", "content": "已读取当前权威硬件事实，并会忽略与其冲突的历史推测。"})
    messages.append({"role": "user", "content": user_message})
    return messages


def _retrieval_query(user_message: str, facts: dict[str, Any]) -> str:
    terms = _query_terms_from_facts(facts)
    if not terms:
        return user_message
    return user_message + "\n" + " ".join(terms)


def _query_terms_from_facts(facts: dict[str, Any], limit: int = 48) -> list[str]:
    terms: list[str] = []
    seen: set[str] = set()

    def add(value: Any) -> None:
        if len(terms) >= limit or value is None:
            return
        if isinstance(value, (list, tuple)):
            for item in value:
                add(item)
            return
        text = str(value).strip()
        if not text or len(text) > 80:
            return
        key = text.lower()
        if key in seen:
            return
        seen.add(key)
        terms.append(text)

    for section in ("modules", "peripherals", "pins", "circuits", "led_circuits"):
        for record in facts.get(section, []) if isinstance(facts.get(section), list) else []:
            if not isinstance(record, dict):
                continue
            for key in ("name", "refdes", "interface", "type", "pin", "gpio_pin", "signal", "net", "gpio_net"):
                add(record.get(key))
            add(record.get("pins"))
    for pin, roles in (facts.get("pin_roles") or {}).items():
        add(pin)
        for role in roles if isinstance(roles, list) else []:
            if isinstance(role, dict):
                add(role.get("signal"))
                add(role.get("net"))
    return terms


def _project_docs_available(context: dict[str, Any]) -> bool:
    index = context.get("document_index") if isinstance(context.get("document_index"), dict) else {}
    routing = index.get("routing") if isinstance(index.get("routing"), dict) else {}
    return int(routing.get("text_chunk_count") or 0) > 0


def _document_index_has_protocol_data(context: dict[str, Any]) -> bool:
    index = context.get("document_index") if isinstance(context.get("document_index"), dict) else {}
    if index.get("protocol_highlights"):
        return True
    for doc in index.get("documents", []) if isinstance(index.get("documents"), list) else []:
        if str(doc.get("route") or "") == "spreadsheet_protocol":
            return True
        if doc.get("protocol_highlights"):
            return True
    return False


def _local_search_tools(project_docs_available: bool, manuals_available: bool) -> list[dict[str, Any]]:
    tools: list[dict[str, Any]] = []
    if project_docs_available:
        tools.extend(_project_doc_search_tools())
    if manuals_available:
        tools.extend(_manual_search_tools())
    return tools


def _project_doc_search_tools() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "project_doc_search",
                "description": (
                    "检索当前项目上传资料和本地派生解析结果。适用于 Excel 通信协议、表格字段、帧头、校验、"
                    "数据字段、输出频率、项目说明、模块资料等问题。"
                ),
                "strict": True,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "中文或英文检索词，包含协议名、字段名、器件名、接口名、帧头、校验、频率等关键词。",
                        },
                        "limit": {
                            "type": "integer",
                            "description": "返回片段数量，通常 3-8。",
                            "minimum": 1,
                            "maximum": 8,
                        },
                    },
                    "required": ["query", "limit"],
                    "additionalProperties": False,
                },
            },
        }
    ]


def _manual_search_tools() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "manual_search",
                "description": "在当前项目已选手册中检索正文片段。适用于查询模块默认值、AT 命令、寄存器、引脚、电源、时序、波特率等需要手册依据的问题。",
                "strict": True,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "中文或英文检索词，包含器件名、命令名、参数名、接口名等关键词。",
                        },
                        "limit": {
                            "type": "integer",
                            "description": "返回片段数量，通常 3-8。",
                            "minimum": 1,
                            "maximum": 8,
                        },
                    },
                    "required": ["query", "limit"],
                    "additionalProperties": False,
                },
            },
        }
    ]


def _tool_calls(raw: dict[str, Any]) -> list[dict[str, Any]]:
    choices = raw.get("choices") or []
    if not choices:
        return []
    message = choices[0].get("message") or {}
    calls = message.get("tool_calls") or []
    return [call for call in calls if isinstance(call, dict)]


def _messages_with_tool_results(
    messages: list[dict[str, Any]],
    raw: dict[str, Any],
    workspace: ProjectWorkspace | None,
    manual_root: Path | None,
    tool_calls: list[dict[str, Any]],
    tool_results: list[dict[str, Any]],
    on_stream_delta: Callable[[dict[str, Any]], None] | None,
) -> list[dict[str, Any]]:
    choices = raw.get("choices") or []
    assistant_message = dict((choices[0].get("message") or {}) if choices else {})
    assistant_message.setdefault("role", "assistant")
    assistant_message.setdefault("content", "")
    if assistant_message.get("reasoning_content") is None:
        assistant_message.pop("reasoning_content", None)
    elif not isinstance(assistant_message.get("reasoning_content"), str):
        assistant_message["reasoning_content"] = str(assistant_message["reasoning_content"])
    next_messages: list[dict[str, Any]] = list(messages)
    next_messages.append(assistant_message)

    max_executed_tools = 4
    for index, call in enumerate(tool_calls):
        function = call.get("function") or {}
        name = str(function.get("name") or "")
        tool_call_id = str(call.get("id") or f"local-search-{len(tool_results)}")
        if index >= max_executed_tools:
            result = {
                "tool": name or "unknown",
                "error": f"本轮本地工具执行上限为 {max_executed_tools} 个；此工具调用未执行。",
                "skipped": True,
            }
            tool_results.append(result | {"chunk_count": 0})
            next_messages.append({"role": "tool", "tool_call_id": tool_call_id, "content": _stable_json(result)})
            continue
        if name not in {"manual_search", "project_doc_search"}:
            content = _stable_json({"error": f"未知工具: {name}"})
            next_messages.append({"role": "tool", "tool_call_id": tool_call_id, "content": content})
            continue
        args = _tool_arguments(function.get("arguments"))
        query = str(args.get("query") or "").strip()
        limit = int(args.get("limit") or 5)
        limit = max(1, min(limit, 8))
        if name == "manual_search":
            chunks = (
                search_project_manuals(workspace, manual_root, query, limit=limit, max_chars=18_000)
                if workspace is not None and manual_root is not None
                else []
            )
            result = {"tool": "manual_search", "query": query, "limit": limit, "chunks": chunks}
            event_content = (
                f"\n\n> [本地工具 manual_search] 在本机已选手册库中检索：{query or '-'}；"
                f"返回 {len(chunks)} 条手册片段。\n\n"
            )
        else:
            chunks = (
                select_relevant_chunks(workspace.root, query, limit=limit, max_chars=18_000)
                if workspace is not None
                else []
            )
            result = {"tool": "project_doc_search", "query": query, "limit": limit, "chunks": chunks}
            event_content = (
                f"\n\n> [本地工具 project_doc_search] 在当前项目上传资料和解析结果中检索：{query or '-'}；"
                f"返回 {len(chunks)} 条项目资料片段。\n\n"
            )
        tool_results.append({key: value for key, value in result.items() if key != "chunks"} | {"chunk_count": len(chunks)})
        if on_stream_delta:
            on_stream_delta({"content": event_content})
        next_messages.append({"role": "tool", "tool_call_id": tool_call_id, "content": _stable_json(result)})
    return next_messages


def _tool_arguments(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if not value:
        return {}
    import json

    try:
        parsed = json.loads(str(value))
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _stable_json(data: dict[str, Any]) -> str:
    import json

    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2)


def _target_from_context(context: dict[str, Any], facts: dict[str, Any] | None = None) -> tuple[str, str]:
    facts = facts or {}
    fact_target = facts.get("target") if isinstance(facts.get("target"), dict) else {}
    platform = context.get("platform") if isinstance(context.get("platform"), dict) else {}
    capability = platform.get("mcu_capability") if isinstance(platform.get("mcu_capability"), dict) else {}
    vendor = str(fact_target.get("vendor") or capability.get("vendor") or "")
    chip = str(fact_target.get("chip") or capability.get("chip_pattern") or "")
    return vendor, chip


def write_requirements_log(workspace: ProjectWorkspace) -> None:
    history = read_chat(workspace, limit=200)
    facts = hardware_facts(workspace)
    project_base = project_base_for_output(workspace.output_dir)
    context = refresh_project_context(workspace)
    vendor, chip = _target_from_context(context, facts)
    summary = _latest_requirements_summary(history)
    lines = [
        f"# 项目需求：{workspace.name}",
        "",
        "本文件由需求对话阶段的 DeepSeek 结构化摘要生成。代码生成智能体必须优先读取“结构化需求摘要”；原始对话只作为追溯来源，不应反向覆盖摘要里的已确认结论。",
        "",
    ]
    if summary:
        lines.extend(["## 结构化需求摘要", "", summary, ""])
        missing_support_files = _requirements_missing_generic_support_files(summary, project_base, vendor, chip)
        if missing_support_files:
            contract = _requirements_contract(vendor, chip)
            lines.extend(
                [
                    f"## {contract['support_plan_section_title']}",
                    "",
                    str(contract["support_plan_intro"]),
                    "",
                    *[
                        f"- `{item['path']}`：{item['description']}"
                        for item in contract["generic_support_files"]
                        if item["path"] in missing_support_files
                    ],
                    "",
                ]
            )
        status = _requirements_summary_status_from_text(summary, vendor, chip, project_base=project_base)
        if not status["ready"]:
            lines.extend(
                [
                    "## 需求文档检查",
                    "",
                    "当前结构化摘要还不能直接驱动工程生成，请继续需求对话补齐：",
                    "",
                    *[f"- {item}" for item in status["missing"]],
                    "",
                ]
            )
    else:
        lines.extend(
            [
                "## 结构化需求摘要",
                "",
                "尚未由需求对话形成可执行结构化摘要。请继续进行需求对话，并让 DeepSeek 明确总结项目目标、功能需求、硬件约束、生成文件树、模块职责与接口和验收标准；内置模板生成文件树应包含 main、driver_api 和 Inc/modules/、Src/modules/ 模块目录；CubeMX 基座生成文件树应包含 Core/Inc/ea_modules/、Core/Src/ea_modules/ overlay 模块目录。",
                "",
            ]
        )
    if facts:
        lines.extend(
            [
                "## 权威硬件事实来源",
                "",
                f"- `{facts.get('source', 'output/analysis/pin_map.json')}`",
                "- 代码生成时必须以该文件和 `output/analysis/hardware_knowledge.md` 为硬件事实依据。",
                "- 如果结构化摘要与权威硬件事实冲突，以权威硬件事实为准，并在生成前暴露冲突。",
                "",
            ]
        )
    lines.extend(
        [
            "## 工程基座",
            "",
            f"- 类型：`{project_base.get('type', 'template')}`",
            f"- 工具链：`{project_base.get('toolchain', '-')}`",
            f"- 说明：{project_base.get('note', '-')}",
            "- 如果类型为 `cubemx_project`，代码生成阶段必须基于用户上传的 CubeMX Makefile/CMake 工程增量修改，不使用 embedded-agent 内置模板重建初始化代码。",
            "",
        ]
    )
    lines.extend(
        [
            "## 原始需求对话来源",
            "",
            "- `chat_history.jsonl` 保存完整需求对话，用于人工追溯。",
            "- 工程生成阶段默认只以本文件的“结构化需求摘要”和权威硬件事实为主输入，避免重复读取长对话。",
            "",
        ]
    )
    (workspace.root / "requirements.md").write_text("\n".join(lines), encoding="utf-8")


def requirements_summary_status(workspace: ProjectWorkspace) -> dict[str, Any]:
    summary = _latest_requirements_summary(read_chat(workspace, limit=200))
    facts = hardware_facts(workspace)
    context = refresh_project_context(workspace)
    vendor, chip = _target_from_context(context, facts)
    return _requirements_summary_status_from_text(summary, vendor, chip, project_base=context.get("project_base"))


def _requirements_summary_status_from_text(
    summary: str,
    vendor: str = "",
    chip: str = "",
    *,
    project_base: dict[str, Any] | None = None,
) -> dict[str, Any]:
    missing: list[str] = []
    contract = _requirements_contract(vendor, chip)
    text = summary.strip()
    if not text:
        missing.append("缺少结构化需求摘要")
    has_file_tree = bool(text and ("生成文件树" in text or "文件树" in text))
    if text and not has_file_tree:
        missing.append("缺少生成文件树：需要列出后续工程要新增或修改的文件路径、文件职责和主要接口")
    if has_file_tree:
        file_tree_text = _requirements_file_tree_section(text)
        file_paths = _extract_requirements_file_tree_paths(file_tree_text or text)
        file_paths.update(_requirements_project_base_paths(project_base))
        for group in contract["required_file_groups"]:
            path_sets = [tuple(str(path) for path in group["paths"])]
            for alternative in group.get("alternative_path_sets", []):
                if isinstance(alternative, list):
                    path_sets.append(tuple(str(path) for path in alternative))
            if not any(all(_requirements_file_tree_has(file_paths, term) for term in terms) for terms in path_sets):
                missing.append(str(group["message"]))
    if text and "验收" not in text:
        missing.append("缺少验收标准：需要说明构建、运行日志、功能验证或人工检查标准")
    return {"ready": not missing, "missing": missing}


def _requirements_project_base_paths(project_base: dict[str, Any] | None) -> set[str]:
    """Return CubeMX-owned files that are already present in the uploaded base project.

    Requirements still need to plan embedded-agent generated files such as
    driver_api and modules.  CubeMX-owned main files are different: they are
    usually already present in the uploaded base and only need USER CODE hook
    edits, so a valid CubeMX summary should not be rejected just because it did
    not list both main.h and main.c explicitly.
    """

    if not isinstance(project_base, dict) or str(project_base.get("type") or "") != "cubemx_project":
        return set()
    root_text = str(project_base.get("project_root") or project_base.get("path") or "")
    if not root_text:
        return set()
    root = Path(root_text)
    paths: set[str] = set()
    for rel in ("Core/Inc/main.h", "Core/Src/main.c"):
        if (root / rel).exists():
            paths.add(_normalize_requirements_path(rel))
    return paths


def _requirements_missing_generic_support_files(
    summary: str,
    project_base: dict[str, Any] | None = None,
    vendor: str = "",
    chip: str = "",
) -> set[str]:
    contract = _requirements_contract(vendor, chip)
    text = str(summary or "")
    lowered = text.lower()
    file_tree_text = _requirements_file_tree_section(text)
    paths = _extract_requirements_file_tree_paths(file_tree_text or text)
    missing: set[str] = set()
    is_cubemx_base = str((project_base or {}).get("type") or "template") == "cubemx_project"
    for item in contract["generic_support_files"]:
        path = str(item["path"])
        if path == "embedded_agent.mk" and not is_cubemx_base:
            continue
        normalized = _normalize_requirements_path(path)
        if normalized not in lowered and not _requirements_file_tree_has(paths, normalized):
            missing.add(path)
    return missing


@lru_cache(maxsize=16)
def _requirements_contract(vendor: str = "", chip: str = "") -> dict[str, Any]:
    data = json.loads(platform_contract_path("requirements_contract.json", vendor, chip).read_text(encoding="utf-8"))
    _validate_requirements_contract(data)
    return data


def _validate_requirements_contract(data: dict[str, Any]) -> None:
    required_keys = {
        "summary_required_sections",
        "file_tree_prompt",
        "required_file_groups",
        "support_plan_section_title",
        "support_plan_intro",
        "generic_support_files",
    }
    missing = sorted(required_keys - set(data))
    if missing:
        raise ValueError(f"requirements contract missing keys: {', '.join(missing)}")
    for key in ("summary_required_sections", "file_tree_prompt", "required_file_groups", "generic_support_files"):
        if not isinstance(data.get(key), list):
            raise ValueError(f"requirements contract key must be a list: {key}")


def _requirements_contract_prompt(vendor: str = "", chip: str = "") -> str:
    contract = _requirements_contract(vendor, chip)
    sections = "、".join(str(item) for item in contract["summary_required_sections"])
    lines = [f"摘要块中必须包含：{sections}。"]
    lines.extend(str(item) for item in contract["file_tree_prompt"])
    return "".join(lines)


@lru_cache(maxsize=16)
def _cubemx_overlay_contract_prompt(vendor: str = "", chip: str = "") -> str:
    path = platform_contract_path("cubemx_overlay_contract.json", vendor, chip)
    if not path.exists():
        return "（未找到 cubemx_overlay_contract.json）"
    try:
        contract = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return "（cubemx_overlay_contract.json 解析失败）"
    lines = [str(contract.get("purpose") or "CubeMX overlay 规则：")]
    for key in ("project_layers", "overlay_paths", "prompt_rules", "wrong_upload_rules"):
        values = contract.get(key, [])
        if values:
            lines.append(f"{key}:")
            lines.extend(f"- {item}" for item in values)
    return "\n".join(lines)


def _requirements_file_tree_section(text: str) -> str:
    heading_match = re.search(r"(?m)^(#{1,6})\s*生成文件树", text)
    if heading_match:
        level = len(heading_match.group(1))
        section = text[heading_match.start():]
        next_heading = re.search(rf"(?m)^#{{1,{level}}}\s+(?!生成文件树)", section[1:])
        if next_heading:
            return section[: next_heading.start() + 1]
        return section

    match = re.search(r"生成文件树", text)
    if not match:
        return ""
    section = text[match.start():]
    next_heading = re.search(r"\n#{1,6}\s+(?!生成文件树)", section[1:])
    if next_heading:
        return section[: next_heading.start() + 1]
    return section


def _extract_requirements_file_tree_paths(text: str) -> set[str]:
    paths: set[str] = set()
    dir_stack: list[str] = []
    full_path_pattern = re.compile(r"\b(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+(?:\.[A-Za-z0-9_+-]+)?/?\b")

    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.startswith("```"):
            continue

        for match in full_path_pattern.finditer(line):
            paths.add(_normalize_requirements_path(match.group(0)))
        for match in re.finditer(r"\b([A-Za-z0-9_.-]+)\.h/c\b", line, re.IGNORECASE):
            stem = _normalize_requirements_path(match.group(1))
            paths.add(f"{stem}.h")
            paths.add(f"{stem}.c")

        token = _requirements_tree_token(line)
        if not token:
            continue
        normalized_token = _normalize_requirements_path(token)
        depth = _requirements_tree_depth(raw_line)
        if depth <= 0 and "/" in normalized_token:
            parent = ""
        else:
            parent = dir_stack[depth - 1] if depth > 0 and len(dir_stack) >= depth else ""
        if normalized_token.endswith("/"):
            if "/" in normalized_token.strip("/") or not parent:
                current_dir = normalized_token.rstrip("/")
            else:
                current_dir = f"{parent}/{normalized_token.strip('/')}"
            paths.add(current_dir + "/")
            if len(dir_stack) <= depth:
                dir_stack.extend([""] * (depth + 1 - len(dir_stack)))
            dir_stack[depth] = current_dir
            del dir_stack[depth + 1 :]
            continue
        if "/" in normalized_token:
            paths.add(normalized_token)
            continue
        if parent and re.search(r"\.(?:c|h|s|ld|mk|json|md|txt|cfg|ini|yaml|yml)$", normalized_token, re.IGNORECASE):
            paths.add(f"{parent}/{normalized_token}")
        elif parent and normalized_token.lower() == "makefile":
            paths.add(f"{parent}/{normalized_token}")

    return {path for path in paths if path}


def _requirements_tree_depth(raw_line: str) -> int:
    line = raw_line.split("#", 1)[0].rstrip()
    match = re.search(r"[├└╰╭]\s*[─━]+", line)
    if not match:
        return 0
    prefix = line[: match.start()]
    return prefix.count("│") + prefix.count("┃") + 1


def _requirements_tree_token(line: str) -> str:
    cleaned = line.strip()
    cleaned = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", cleaned)
    cleaned = re.sub(r"^[`'\"]+|[`'\"]+$", "", cleaned.strip())
    cleaned = re.sub(r"^[│┃\s]*[├└╰╭─━┬┼┤┐┘┴]+[>\-\s]*", "", cleaned).strip()
    cleaned = re.sub(r"^[│┃\s]+", "", cleaned).strip()
    cleaned = cleaned.strip("`'\"")
    if not cleaned:
        return ""
    token = re.split(r"\s+", cleaned, maxsplit=1)[0]
    token = token.rstrip(":：,，")
    token = token.strip("`'\"")
    if token in {".", ".."}:
        return ""
    if token.endswith("/") or re.search(r"\.(?:c|h|s|ld|mk|json|md|txt|cfg|ini|yaml|yml)$", token, re.IGNORECASE):
        return token
    if token.lower() == "makefile":
        return token
    return ""


def _normalize_requirements_path(path: str) -> str:
    normalized = str(path or "").strip().replace("\\", "/").strip("`'\"")
    normalized = re.sub(r"/+", "/", normalized)
    return normalized.lower()


def _requirements_file_tree_has(paths: set[str], term: str) -> bool:
    normalized = _normalize_requirements_path(term)
    if normalized.endswith("/"):
        name = normalized.strip("/")
        if "/" not in name:
            return any(path == normalized or path.startswith(normalized) or path.endswith("/" + normalized) for path in paths)
        return any(path == normalized or path.startswith(normalized) for path in paths)
    if "/" not in normalized and "." not in normalized:
        return any(
            path == normalized
            or path.rstrip("/").split("/")[-1] == normalized
            or path.rstrip("/").split("/")[-1].startswith(normalized + ".")
            for path in paths
        )
    if normalized in paths:
        return True
    basename = normalized.rsplit("/", 1)[-1]
    if "." in basename and basename in paths:
        return True
    return bool("." in basename and any(path.endswith("/" + basename) for path in paths))


def _latest_requirements_summary(history: list[dict[str, Any]]) -> str:
    for record in reversed(history):
        if record.get("role") != "assistant":
            continue
        content = str(record.get("content", ""))
        summary = _extract_requirements_summary(content)
        if summary:
            return summary
    return ""


def _extract_requirements_summary(content: str) -> str:
    start = content.rfind(REQUIREMENTS_SUMMARY_START)
    end = content.rfind(REQUIREMENTS_SUMMARY_END)
    if start < 0 or end < 0 or end <= start:
        return ""
    start += len(REQUIREMENTS_SUMMARY_START)
    summary = content[start:end].strip()
    if summary.startswith("#"):
        lines = summary.splitlines()
        while lines and lines[0].lstrip().startswith("#"):
            lines.pop(0)
        summary = "\n".join(lines).strip()
    return summary
