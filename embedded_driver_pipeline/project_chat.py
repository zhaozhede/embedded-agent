from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from .config import ModelConfig
from .document_router import select_relevant_chunks
from .llm import OpenAICompatibleClient
from .manual_library import search_project_manuals, selected_manual_catalog_for_project
from .prompt_language import CHINESE_VISIBLE_REASONING_RULE
from .project_workspace import (
    ProjectWorkspace,
    append_chat,
    hardware_facts,
    parsed_artifact_context,
    read_chat,
    refresh_project_context,
)

MAX_MANUAL_TOOL_ROUNDS = 6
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
    parsed_hardware = parsed_artifact_context(workspace)
    facts = hardware_facts(workspace)
    retrieved_chunks = select_relevant_chunks(workspace.root, _retrieval_query(user_message, facts))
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
    if manual_root and manual_catalog:
        payload["tools"] = _manual_search_tools()
        payload["tool_choice"] = "auto"
    response = client.chat_completions(payload, input_files=[workspace.context_path], on_stream_delta=on_stream_delta)
    tool_results: list[dict[str, Any]] = []
    if manual_root and manual_catalog:
        tool_rounds = 0
        while _tool_calls(response.raw) and tool_rounds < MAX_MANUAL_TOOL_ROUNDS:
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
                        "manual_search 本地工具调用轮数已达系统上限。"
                        "请基于已返回的手册片段给出当前可确认结论；"
                        "如果仍缺少依据，请明确列出缺少哪条手册证据，不要继续调用工具。"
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
                            f"\n\n> [本地工具 manual_search] 已达到 {MAX_MANUAL_TOOL_ROUNDS} 轮调用上限，"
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
) -> list[dict[str, str]]:
    latest_summary = _latest_requirements_summary(history)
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
    }
    messages: list[dict[str, str]] = [
        {
            "role": "system",
            "content": (
                "你是嵌入式 STM32 需求澄清与工程规划助手。"
                "你必须优先依据项目目录中的原理图、手册、BOM、已解析硬件证据和用户消息。"
                "如果历史 assistant 回复、常见开发板默认值、或你的先验知识与 pin_map/hardware_facts 冲突，必须以 pin_map/hardware_facts 为准。"
                "不要把通用 STM32F103/BluePill 默认引脚当成本项目事实。"
                "如果回答涉及已选模块手册里的默认值、AT 命令、波特率、电源/复位/引脚约束，必须优先依据已检索手册片段；"
                "如果片段不足且 manual_search 工具可用，先调用 manual_search 检索手册正文，不要用常见值猜测。"
                "没有手册证据时明确说明未在已选手册中定位到依据。"
                "最终 STM32 工程必须直接复制并使用本地 STM32Cube HAL/CMSIS 文件，"
                "DeepSeek 只负责生成与本地 SDK 有差异的项目文件、板级代码、应用代码和模块驱动。"
                "当前对话阶段只做需求澄清、硬件事实解释、风险提醒和生成计划。"
                "不要在需求对话里输出完整源码、完整 Makefile 或大量 file block；真正的代码生成必须等用户点击“生成工程”。"
                "如果用户要求写代码，请先把它整理成明确需求和接口约束，并提示：确认无误后请点击页面操作区的“生成工程”按钮。"
                "不要告诉用户在聊天框输入“生成工程”；聊天输入只用于继续澄清需求，不能触发本地工程生成。"
                "先澄清目标芯片、开发板功能、外设、验证方式；再形成可执行的驱动生成需求。"
                "每次回复末尾必须维护一个结构化需求摘要块，格式严格为 "
                f"{REQUIREMENTS_SUMMARY_START} ... {REQUIREMENTS_SUMMARY_END}。"
                "摘要块是后续代码生成的主输入，必须通用适配任意开发板，不得依赖固定板卡、固定外设或历史项目。"
                "摘要块中必须包含：项目目标、已确认功能需求、硬件事实约束、接口/协议/参数、生成文件树、模块职责与接口、验收标准、待确认问题。"
                "生成文件树必须规划后续工程生成要新增或修改的文件路径、每个文件职责、主要公开接口；"
                "生成文件树至少必须包含通用工程骨架：`Inc/main.h`、`Src/main.c`、`Inc/driver_api.h`、`Src/driver_api.c`。"
                "`main` 只做系统初始化和主循环调度；`driver_api` 只做 embedded-agent 统一入口、业务编排和模块调用。"
                "具体功能模块必须放入模块目录，默认使用 `Inc/modules/<module>.h` + `Src/modules/<module>.c`，"
                "`<module>` 由需求语义决定，不能写死 ESP8266、按键、传感器等具体名称，除非用户需求或硬件事实已经确认。"
                "生成文件树还必须说明模块目录下每个模块文件的职责、主要接口和依赖硬件资源；Makefile 如需纳入新模块源文件也要列入修改计划。"
                "不能确定的文件或功能写“待确认”，不要为了补齐树形结构而猜测具体外设。"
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
    workspace: ProjectWorkspace,
    manual_root: Path,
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

    for call in tool_calls[:4]:
        function = call.get("function") or {}
        name = str(function.get("name") or "")
        tool_call_id = str(call.get("id") or f"manual-search-{len(tool_results)}")
        if name != "manual_search":
            content = _stable_json({"error": f"未知工具: {name}"})
            next_messages.append({"role": "tool", "tool_call_id": tool_call_id, "content": content})
            continue
        args = _tool_arguments(function.get("arguments"))
        query = str(args.get("query") or "").strip()
        limit = int(args.get("limit") or 5)
        limit = max(1, min(limit, 8))
        chunks = search_project_manuals(workspace, manual_root, query, limit=limit, max_chars=18_000)
        result = {"tool": "manual_search", "query": query, "limit": limit, "chunks": chunks}
        tool_results.append({key: value for key, value in result.items() if key != "chunks"} | {"chunk_count": len(chunks)})
        if on_stream_delta:
            on_stream_delta(
                {
                    "content": (
                        f"\n\n> [本地工具 manual_search] 在本机已选手册库中检索：{query or '-'}；"
                        f"返回 {len(chunks)} 条手册片段。\n\n"
                    )
                }
            )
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


def write_requirements_log(workspace: ProjectWorkspace) -> None:
    history = read_chat(workspace, limit=200)
    facts = hardware_facts(workspace)
    summary = _latest_requirements_summary(history)
    lines = [
        f"# 项目需求：{workspace.name}",
        "",
        "本文件由需求对话阶段的 DeepSeek 结构化摘要生成。代码生成智能体必须优先读取“结构化需求摘要”；原始对话只作为追溯来源，不应反向覆盖摘要里的已确认结论。",
        "",
    ]
    if summary:
        lines.extend(["## 结构化需求摘要", "", summary, ""])
        status = _requirements_summary_status_from_text(summary)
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
                "尚未由需求对话形成可执行结构化摘要。请继续进行需求对话，并让 DeepSeek 明确总结项目目标、功能需求、硬件约束、生成文件树、模块职责与接口和验收标准；生成文件树应包含 main、driver_api 和 Inc/modules/、Src/modules/ 模块目录。",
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
    return _requirements_summary_status_from_text(summary)


def _requirements_summary_status_from_text(summary: str) -> dict[str, Any]:
    missing: list[str] = []
    text = summary.strip()
    if not text:
        missing.append("缺少结构化需求摘要")
    has_file_tree = bool(text and ("生成文件树" in text or "文件树" in text))
    if text and not has_file_tree:
        missing.append("缺少生成文件树：需要列出后续工程要新增或修改的文件路径、文件职责和主要接口")
    if has_file_tree:
        lowered = text.lower()
        required_groups = (
            ("缺少 main 骨架：生成文件树必须包含 `Inc/main.h` 和 `Src/main.c`", ("inc/main.h", "src/main.c")),
            ("缺少 driver_api 统一入口：生成文件树必须包含 `Inc/driver_api.h` 和 `Src/driver_api.c`", ("inc/driver_api.h", "src/driver_api.c")),
            ("缺少模块目录：具体功能模块必须规划到 `Inc/modules/` 和 `Src/modules/`", ("inc/modules/", "src/modules/")),
        )
        for message, terms in required_groups:
            if not all(term in lowered for term in terms):
                missing.append(message)
    if text and "验收" not in text:
        missing.append("缺少验收标准：需要说明构建、运行日志、功能验证或人工检查标准")
    return {"ready": not missing, "missing": missing}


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
