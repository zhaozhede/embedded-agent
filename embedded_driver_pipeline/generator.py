from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

from .agent_overlay import apply_agent_overlay, agent_overlay_manifest_path, snapshot_agent_overlay
from .board_preflight import read_board_live_status
from .config import ProjectConfig
from .cubemx_project import cubemx_ioc_summary_path, cubemx_project_manifest_path, project_base_path
from .experience import record_experience
from .json_tools import dumps_pretty
from .llm import OpenAICompatibleClient
from .mcu_capability import platform_context
from .opencode_backend import OPENCODE_CONTEXT_DIR, OpenCodeBackend, OpenCodeRunResult
from .output_layout import model_calls_path, model_output_path, model_write_events_path
from .platform_rules import (
    iter_context_contract_paths,
    platform_contract_path,
    platform_development_guide_path,
    platform_display_name,
    selected_codegen_skill_layers,
)
from .prompt_language import CHINESE_VISIBLE_REASONING_RULE
from .runner import capture_serial_debug, run_make_target, run_runtime_log_gate, run_static_quality_gate


FILE_BLOCK_RE = re.compile(
    r"^```(?:file|text)?[:=]\s*([^\n]+)\n(.*?)^```",
    re.MULTILINE | re.DOTALL,
)
MAX_GENERATION_TOOL_ROUNDS = 12
MAX_GENERATION_TOOL_CALLS_PER_ROUND = 6
MAX_MODULE_MILESTONE_REPAIR_ROUNDS = 3
MAX_TOOL_RESULT_CHARS = 24_000
SKIP_TREE_DIRS = {".git", "build", "ThirdParty", "__pycache__"}
STM32F1_HAL_SOURCE_ENTRIES = (
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_adc.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_adc_ex.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_cortex.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_dma.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_flash.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_flash_ex.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_gpio.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_gpio_ex.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_i2c.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_pwr.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_rcc.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_rcc_ex.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_spi.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_tim.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_tim_ex.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_uart.c",
    "$(SDK_BASE)/Drivers/STM32F1xx_HAL_Driver/Src/stm32f1xx_hal_usart.c",
)

TEMPLATE_ROOT = Path(__file__).resolve().parent / "templates" / "stm32"
TEMPLATE_MARKER = ".embedded_template.json"
STM32_FLASH_KB_BY_CODE = {
    "4": 16,
    "6": 32,
    "8": 64,
    "B": 128,
    "C": 256,
    "D": 384,
    "E": 512,
    "F": 768,
    "G": 1024,
}
STM32F1_RAM_KB_BY_FLASH_CODE = {
    "4": 6,
    "6": 10,
    "8": 20,
    "B": 20,
    "C": 48,
    "D": 64,
    "E": 64,
    "F": 96,
    "G": 96,
}


@dataclass(frozen=True)
class GeneratedProject:
    project_dir: Path
    response_path: Path
    files_written: tuple[Path, ...]


@dataclass(frozen=True)
class GenerationBatch:
    name: str
    title: str
    file_targets: tuple[str, ...]
    instruction: str
    required_logs: tuple[str, ...] = ()
    requires_runtime_probe: bool = False


@dataclass
class GenerationToolResult:
    content: str
    written: list[Path]
    write_records: list[dict[str, Any]]


@dataclass
class GenerationModelResponse:
    content: str
    raw: dict[str, Any]
    written: list[Path]
    write_records: list[dict[str, Any]]


@dataclass(frozen=True)
class ModuleVerification:
    passed: bool
    failed_step: str = ""
    reports: tuple[Path, ...] = ()
    details: dict[str, Any] | None = None


def _module_milestones_for_project(
    config: ProjectConfig,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
) -> tuple[GenerationBatch, ...]:
    return _generation_milestones(config)


def _debug_logging_contract(config: ProjectConfig | None = None) -> str:
    return "串口调试代码契约：\n" + _contract_bullets("debug_logging_contract", config)


def _platform_development_guide_context(config: ProjectConfig, limit: int = 32_000) -> str:
    path = platform_development_guide_path(config.target_vendor, config.target_chip)
    if not path.exists():
        return f"（未找到 {platform_display_name(config.target_vendor, config.target_chip)} 开发指南）"
    return _read_limited(path, limit)


def _selected_codegen_skill_layers(config: ProjectConfig) -> list[dict[str, Any]]:
    return selected_codegen_skill_layers(config.target_vendor, config.target_chip)


def _codegen_skills_index(config: ProjectConfig, entries: list[dict[str, str]]) -> str:
    lines = [
        "# 代码生成安全技能索引",
        "",
        "这些技能是代码质量、安全和平台约束，不是业务需求来源。",
        "业务功能、文件树、引脚和外设事实仍以 requirements.md、pin_map.json、hardware_knowledge.md 和手册资料为准。",
        "低功耗、资源占用和 RTOS 目标必须以 power_profile.json、resource_budget.json、rtos_profile.json 为准；未启用的目标不要自行引入。",
        "",
        f"目标厂商：{config.target_vendor or 'unknown'}",
        f"目标芯片：{config.target_chip or 'unknown'}",
        "",
        "按顺序读取并遵守：",
    ]
    for entry in entries:
        lines.append(f"- {entry['title']}：`{entry['context_path']}`")
    lines.extend(
        [
            "",
            "冲突处理：",
            "- 代码安全规则与项目事实冲突时，先保持项目事实，再用最小修改满足安全规则。",
            "- 代码安全规则与需求冲突时，先标注冲突，不要自行扩展业务功能。",
            "- 需要 HAL/CMSIS/厂商 SDK 接口细节时，按需读取 ThirdParty 下的相关单个文件。",
        ]
    )
    return "\n".join(lines) + "\n"


def _agent_context_contract() -> str:
    return """
# embedded-agent 上下文契约

embedded-agent 在代码生成阶段只负责提供项目信息，不再充当代码生成智能体。

代码智能体的职责：
- 自主读取上下文、规划文件、修改代码、运行构建、根据报告修复。
- 以 `requirements.md` 为业务需求主入口，按其中的结构化需求摘要、生成文件树、接口规划和验收标准实现工程。
- 以 `board_profile.json`、`pin_map.json`、`hardware_knowledge.md`、手册资料和 SDK 摘要作为事实证据；发现冲突时优先标注并最小化修改范围。
- 按需读取 `ThirdParty` 确认 HAL/CMSIS/厂商 SDK 接口，但禁止修改厂商 SDK。

embedded-agent 提供的资料：
- `project_metadata.json`：项目名、芯片、构建/烧录/复位/验证命令。
- `requirements.md`：需求对话整理后的可执行需求和文件规划。
- `board_profile.json`：板级事实摘要，包含 MCU 系列、时钟/下载/调试待确认项、外设和模板兼容信息。
- `hardware_summary.json`、`pin_map.json`、`hardware_knowledge.md`：原理图和人工确认后的硬件事实。
- `mcu_capability.json`：当前 MCU 系列能力描述和模板匹配状态。
- `module_docs/`：手册解析、OCR、检索缓存和用户上传资料。
- `sdk_relevant_api.md`：本地 SDK 的相关 API 摘要。
- `platform_development_guide.md`：当前平台工程经验，不能覆盖项目事实。
- `codegen_skills/`：分层代码生成安全规则，约束 C 代码、CPU 架构和目标芯片 SDK 用法。
- `power_profile.json`、`resource_budget.json`、`rtos_profile.json`：低功耗、资源占用和 RTOS 的结构化约束；没有启用对应 profile 时不得声称已满足对应目标。
- `project_base.json`：工程基座来源。`type=cubemx_project` 时必须基于用户上传的 CubeMX Makefile/CMake 工程增量开发，不使用内置模板重建初始化代码。
- `cubemx_project_manifest.json`、`cubemx_ioc_summary.json`：CubeMX 工程文件清单和 `.ioc` 摘要；用于判断 main、HAL init、时钟、外设和构建入口的位置。
- `contracts/`：profile、需求、生成、验收的契约定义，用来约束输出格式和 gate。

禁止事项：
- 不要把本任务提示当成业务需求来源。
- 不要根据历史项目、板卡型号或硬件存在性自动补业务功能。
- 不要重写 `ThirdParty` 下的厂商 SDK、`AGENTS.md`、`opencode.json` 或 `.embedded_agent_codegen/`。
""".strip()


def _generation_contract(config: ProjectConfig | None = None) -> dict[str, Any]:
    vendor = config.target_vendor if config else ""
    chip = config.target_chip if config else ""
    return _generation_contract_cached(vendor, chip)


@lru_cache(maxsize=16)
def _generation_contract_cached(vendor: str, chip: str) -> dict[str, Any]:
    data = json.loads(platform_contract_path("generation_contract.json", vendor, chip).read_text(encoding="utf-8"))
    _validate_generation_contract(data)
    return data


def _validate_generation_contract(data: dict[str, Any]) -> None:
    required = {
        "milestones",
        "debug_logging_contract",
        "opencode_module_structure_rules",
        "opencode_module_hard_requirements",
        "opencode_repair_strategy",
        "serial_protocol_repair_contract",
    }
    missing = sorted(key for key in required if key not in data)
    if missing:
        raise ValueError(f"generation contract missing keys: {', '.join(missing)}")
    if not isinstance(data["milestones"], list) or not data["milestones"]:
        raise ValueError("generation contract milestones must be a non-empty list")
    for key in required - {"milestones"}:
        if not isinstance(data[key], list) or not all(isinstance(item, str) and item.strip() for item in data[key]):
            raise ValueError(f"generation contract key must be a non-empty string list: {key}")
    for index, item in enumerate(data["milestones"], start=1):
        if not isinstance(item, dict):
            raise ValueError(f"generation contract milestone #{index} must be object")
        for key in ("name", "title", "file_targets", "instruction", "required_logs", "requires_runtime_probe"):
            if key not in item:
                raise ValueError(f"generation contract milestone #{index} missing key: {key}")
        if not isinstance(item["file_targets"], list) or not all(isinstance(value, str) for value in item["file_targets"]):
            raise ValueError(f"generation contract milestone #{index} file_targets must be string list")
        if not isinstance(item["required_logs"], list) or not all(isinstance(value, str) for value in item["required_logs"]):
            raise ValueError(f"generation contract milestone #{index} required_logs must be string list")


def _generation_milestones(config: ProjectConfig | None = None) -> tuple[GenerationBatch, ...]:
    milestones: list[GenerationBatch] = []
    for item in _generation_contract(config)["milestones"]:
        milestones.append(
            GenerationBatch(
                name=str(item["name"]),
                title=str(item["title"]),
                file_targets=tuple(str(value) for value in item["file_targets"]),
                instruction=str(item["instruction"]),
                required_logs=tuple(str(value) for value in item["required_logs"]),
                requires_runtime_probe=bool(item["requires_runtime_probe"]),
            )
        )
    return tuple(milestones)


def _contract_bullets(key: str, config: ProjectConfig | None = None) -> str:
    return "\n".join(f"- {item}" for item in _generation_contract(config).get(key, []))


def _json_contract_bullets(filename: str, key: str, config: ProjectConfig | None = None) -> str:
    data = _json_contract(filename, config.target_vendor if config else "", config.target_chip if config else "")
    return "\n".join(f"- {item}" for item in data.get(key, []))


@lru_cache(maxsize=16)
def _json_contract(filename: str, vendor: str = "", chip: str = "") -> dict[str, Any]:
    path = platform_contract_path(filename, vendor, chip)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def _cubemx_overlay_instruction(config: ProjectConfig) -> str:
    if _uses_cubemx_project_base(config):
        return (
            "- 当前 `project_base.type=cubemx_project`，必须把上传工程视为初始化基座；"
            "具体写入边界来自 `.embedded_agent_codegen/context/contracts/cubemx_overlay_contract.json`。\n"
            "- CubeMX overlay 关键约束：\n"
            f"{_json_contract_bullets('cubemx_overlay_contract.json', 'prompt_rules', config)}"
        )
    return "- 当前未启用 CubeMX 工程基座；按当前平台 generation/requirements 契约和内置模板兜底结构工作。"


def generate_driver_project(
    config: ProjectConfig,
    work_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    repair_context_path: Path | None = None,
    round_index: int = 0,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> GeneratedProject:
    backend_name = str(config.code_agent.backend or "deepseek").lower()
    model_name = config.code_agent.model if backend_name == "opencode" else config.models.deepseek_model
    print(f"[generator] editing STM32 project round {round_index} with {backend_name}:{model_name}", flush=True)
    project_dir = generated_project_dir(work_dir)
    if round_index == 0 and project_dir.exists() and not config.reuse_generated_project:
        shutil.rmtree(project_dir)
    project_dir.mkdir(parents=True, exist_ok=True)
    template_written = apply_project_base(config, project_dir) if round_index == 0 else []
    if on_event and template_written:
        base_type = _project_base_type(config)
        on_event(
            "project_base_applied" if base_type == "cubemx_project" else "template_applied",
            {
                "round": round_index,
                "template": _template_name_for_config(config) if base_type != "cubemx_project" else "CubeMX 工程基座",
                "base_type": base_type,
                "toolchain": config.project_base.get("toolchain", "") if isinstance(config.project_base, dict) else "",
                "count": len(template_written),
                "files": [str(path.relative_to(project_dir)) for path in template_written[:80]],
            },
        )
    if not _uses_cubemx_project_base(config):
        materialize_stm32_sdk(config, project_dir)

    input_files = [hardware_knowledge_path, pin_map_path, sdk_manifest_path, sdk_api_index_path]
    input_files.extend(config.module_docs)
    if repair_context_path:
        input_files.append(repair_context_path)

    response_prefix = "opencode" if _use_opencode_backend(config) else "deepseek"
    response_path = model_output_path(work_dir, f"{response_prefix}_response_round_{round_index}.md")
    response_path.parent.mkdir(parents=True, exist_ok=True)
    files_written = list(template_written)
    write_records: list[dict[str, Any]] = []

    if _use_opencode_backend(config):
        response_text, model_written, write_records = _generate_project_with_opencode(
            config,
            work_dir,
            project_dir,
            hardware_knowledge_path,
            pin_map_path,
            sdk_manifest_path,
            sdk_api_index_path,
            input_files,
            repair_context_path,
            round_index,
            on_event,
        )
        response_path.write_text(response_text, encoding="utf-8")
    else:
        client = OpenAICompatibleClient(
            base_url=config.models.deepseek_base_url,
            api_key_env=config.models.deepseek_api_key_env,
            model=config.models.deepseek_model,
            call_log=model_calls_path(work_dir),
            timeout_seconds=config.models.deepseek_timeout_seconds,
        )
        if round_index == 0 and repair_context_path is None:
            response_text, model_written = _generate_initial_project_in_batches(
                client,
                config,
                work_dir,
                project_dir,
                hardware_knowledge_path,
                pin_map_path,
                sdk_manifest_path,
                sdk_api_index_path,
                input_files,
                round_index,
                on_event,
            )
            response_path.write_text(response_text, encoding="utf-8")
        else:
            payload = _deepseek_payload(
                config,
                project_dir,
                hardware_knowledge_path,
                pin_map_path,
                sdk_manifest_path,
                sdk_api_index_path,
                repair_context_path,
                round_index,
            )
            response = _chat_with_generation_tools(
                client,
                payload,
                input_files,
                config,
                work_dir,
                project_dir,
                round_index,
                on_event,
                phase="repair" if repair_context_path else "single",
                title="编译修复" if repair_context_path else "单次生成",
            )
            response_text = response.content
            response_path.write_text(response_text, encoding="utf-8")
            if repair_context_path:
                model_written = []
                rejected_blocks = _file_block_summary(response_text)
                if rejected_blocks and on_event:
                    on_event(
                        "repair_file_block_rejected",
                        {
                            "round": round_index,
                            "reason": "修复轮只允许 apply_patch 工具小改，完整 file block 已拒绝写入。",
                            "files": rejected_blocks,
                        },
                    )
            else:
                model_written = parse_and_write_file_blocks(response_text, project_dir, on_write=write_records.append)
            model_written.extend(response.written)
            write_records.extend(response.write_records)
            _append_write_records(
                work_dir,
                round_index=round_index,
                phase="repair" if repair_context_path else "single",
                batch=None,
                records=write_records,
            )
    files_written.extend(model_written)
    if model_written:
        mark_project_template_modified(project_dir, round_index=round_index, files=model_written)
        if _uses_cubemx_project_base(config):
            overlay_snapshot = snapshot_agent_overlay(config.output_dir, project_dir)
            if on_event:
                on_event(
                    "agent_overlay_snapshotted",
                    {
                        "round": round_index,
                        "status": overlay_snapshot.get("status"),
                        "count": overlay_snapshot.get("file_count", 0),
                        "path": overlay_snapshot.get("path", ""),
                    },
                )
    if not model_written:
        (project_dir / "MODEL_RESPONSE.md").write_text(response_text, encoding="utf-8")
    if not _uses_cubemx_project_base(config):
        files_written.extend(materialize_stm32_sdk(config, project_dir))
        files_written.extend(postprocess_generated_project(project_dir))
    if on_event:
        on_event(
            "files_written",
            {
                "round": round_index,
                "count": len(files_written),
                "files": [str(path.relative_to(project_dir)) if path.is_relative_to(project_dir) else str(path) for path in files_written[:80]],
                "write_modes": _write_mode_counts(write_records),
                "model_writes": write_records[:80],
            },
        )
    return GeneratedProject(project_dir=project_dir, response_path=response_path, files_written=tuple(files_written))


def _use_opencode_backend(config: ProjectConfig) -> bool:
    return str(config.code_agent.backend or "").lower() in {"opencode", "open_code"}


def _generate_project_with_opencode(
    config: ProjectConfig,
    work_dir: Path,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    input_files: list[Path],
    repair_context_path: Path | None,
    round_index: int,
    on_event: Callable[[str, dict[str, Any]], None] | None,
) -> tuple[str, list[Path], list[dict[str, Any]]]:
    backend = OpenCodeBackend(config.code_agent)
    title = "OpenCode 编译修复" if repair_context_path else "OpenCode 完整工程生成"
    phase = "opencode_repair" if repair_context_path else "opencode_single"
    _write_opencode_project_state(
        project_dir,
        config,
        (),
        [],
        current_batch=None,
        records=[],
    )
    task = _opencode_repair_or_single_task(
        config,
        project_dir,
        hardware_knowledge_path,
        pin_map_path,
        sdk_manifest_path,
        sdk_api_index_path,
        repair_context_path,
        round_index,
    )
    result = _run_opencode_generation_task(
        backend,
        config,
        work_dir,
        project_dir,
        hardware_knowledge_path,
        pin_map_path,
        sdk_manifest_path,
        sdk_api_index_path,
        input_files,
        repair_context_path,
        task,
        round_index,
        phase,
        title,
        None,
        None,
        None,
        on_event,
    )
    _append_write_records(work_dir, round_index=round_index, phase=phase, batch=None, records=result.write_records)
    _write_opencode_project_state(
        project_dir,
        config,
        (),
        [],
        current_batch=None,
        records=result.write_records,
    )
    content = result.content
    if round_index == 0 and repair_context_path is None:
        content = "# OpenCode 开源智能体工程生成记录\n\n" + (content or "OpenCode 未输出文本摘要；请查看事件日志。")
    return content, result.written, result.write_records


def _opencode_use_module_milestones(config: ProjectConfig) -> bool:
    variant = str(config.code_agent.variant or "").strip().lower()
    tokens = {token for token in re.split(r"[\s,;+]+", variant) if token}
    single_variants = {"", "agent", "single", "full", "full_project", "full-project", "monolithic", "none", "off", "disabled"}
    if variant in single_variants or tokens.intersection(single_variants):
        return False
    milestone_variants = {"milestone", "milestones", "module", "module_milestone", "module-milestone"}
    return bool(tokens.intersection(milestone_variants))


def _generate_initial_project_with_opencode(
    backend: OpenCodeBackend,
    config: ProjectConfig,
    work_dir: Path,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    input_files: list[Path],
    round_index: int,
    on_event: Callable[[str, dict[str, Any]], None] | None,
) -> tuple[str, list[Path], list[dict[str, Any]]]:
    sections = [
        "# OpenCode 模块里程碑生成记录",
        "",
        "本轮使用 OpenCode 作为开源代码生成智能体后端。",
        "缓存策略：AGENTS.md/opencode.json 保持稳定；硬件资料、SDK 摘要和任务说明写入固定路径，由 OpenCode 通过读文件工具按需读取。",
    ]
    written: list[Path] = []
    records: list[dict[str, Any]] = []
    milestones = _module_milestones_for_project(config, hardware_knowledge_path, pin_map_path)
    completed_modules: list[dict[str, Any]] = []
    all_records: list[dict[str, Any]] = []
    total = len(milestones)
    for index, batch in enumerate(milestones, start=1):
        _write_opencode_project_state(
            project_dir,
            config,
            milestones,
            completed_modules,
            current_batch=batch,
            records=all_records,
        )
        batch_sections, batch_written, batch_records, passed = _run_opencode_milestone_until_verified(
            backend,
            config,
            work_dir,
            project_dir,
            hardware_knowledge_path,
            pin_map_path,
            sdk_manifest_path,
            sdk_api_index_path,
            input_files,
            round_index,
            batch,
            index,
            total,
            on_event,
        )
        sections.extend(batch_sections)
        written.extend(batch_written)
        records.extend(batch_records)
        all_records.extend(batch_records)
        if passed:
            completed_modules.append(
                _opencode_completed_module_state(batch, index, batch_written, batch_records, project_dir)
            )
        _write_opencode_project_state(
            project_dir,
            config,
            milestones,
            completed_modules,
            current_batch=None,
            records=all_records,
        )
        if not passed:
            break
    return "\n".join(sections).strip() + "\n", written, records


def _run_opencode_milestone_until_verified(
    backend: OpenCodeBackend,
    config: ProjectConfig,
    work_dir: Path,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    input_files: list[Path],
    round_index: int,
    batch: GenerationBatch,
    batch_index: int,
    batch_total: int,
    on_event: Callable[[str, dict[str, Any]], None] | None,
) -> tuple[list[str], list[Path], list[dict[str, Any]], bool]:
    sections: list[str] = []
    written: list[Path] = []
    records: list[dict[str, Any]] = []
    repair_context_path: Path | None = None
    last_response = ""
    max_attempts = 1
    if config.module_milestone_debug:
        max_attempts += max(1, min(MAX_MODULE_MILESTONE_REPAIR_ROUNDS, config.max_repair_rounds or 1))

    for attempt in range(max_attempts):
        phase = "opencode_module_milestone" if attempt == 0 else "opencode_module_milestone_repair"
        title = batch.title if attempt == 0 else f"{batch.title} 修复 {attempt}/{max_attempts - 1}"
        if on_event:
            on_event(
                "llm_batch_start" if attempt == 0 else "llm_batch_repair_start",
                {
                    "round": round_index,
                    "phase": phase,
                    "batch": batch.name,
                    "batch_title": batch.title,
                    "batch_index": batch_index,
                    "batch_total": batch_total,
                    "attempt": attempt,
                    "file_targets": list(batch.file_targets),
                    "required_logs": list(batch.required_logs),
                    "requires_runtime_probe": batch.requires_runtime_probe,
                    "backend": "opencode",
                },
            )
        if attempt == 0:
            task = _opencode_module_task(config, project_dir, batch, batch_index, batch_total)
        else:
            task = _opencode_module_repair_task(
                config,
                project_dir,
                batch,
                batch_index,
                batch_total,
                repair_context_path,
                last_response,
                attempt,
                max_attempts - 1,
            )
        result = _run_opencode_generation_task(
            backend,
            config,
            work_dir,
            project_dir,
            hardware_knowledge_path,
            pin_map_path,
            sdk_manifest_path,
            sdk_api_index_path,
            input_files,
            repair_context_path,
            task,
            round_index,
            phase,
            title,
            batch.name,
            batch_index,
            batch_total,
            on_event,
        )
        last_response = result.content
        suffix = "" if attempt == 0 else f"_repair_{attempt:02d}"
        batch_path = model_output_path(work_dir, f"opencode_response_round_{round_index}_batch_{batch_index:02d}_{batch.name}{suffix}.md")
        batch_path.parent.mkdir(parents=True, exist_ok=True)
        batch_path.write_text(result.content, encoding="utf-8")
        _append_write_records(work_dir, round_index=round_index, phase=phase, batch=batch.name, records=result.write_records)
        written.extend(result.written)
        records.extend(result.write_records)
        _emit_module_batch_done(on_event, round_index, phase, batch, batch_index, batch_total, project_dir, result.written, result.write_records)
        _append_module_debug_event(
            work_dir,
            batch.name,
            {
                "kind": "opencode_model_done" if attempt == 0 else "opencode_repair_model_done",
                "round": round_index,
                "milestone": batch.name,
                "title": batch.title,
                "index": batch_index,
                "total": batch_total,
                "attempt": attempt,
                "response_path": str(batch_path),
                "event_log": str(result.event_log_path),
                "files_written": [
                    str(path.relative_to(project_dir)) if path.is_relative_to(project_dir) else str(path)
                    for path in result.written[:80]
                ],
                "write_modes": _write_mode_counts(result.write_records),
            },
        )
        sections.extend(
            [
                "",
                f"## OpenCode 模块里程碑 {batch_index}/{batch_total}: {batch.title}" + ("" if attempt == 0 else f" 修复 {attempt}"),
                "",
                result.content or "OpenCode 未输出文本摘要；请查看事件日志。",
            ]
        )
        if not config.module_milestone_debug:
            return sections, written, records, True

        verification = _verify_module_milestone(config, work_dir, project_dir, round_index, batch, batch_index, on_event)
        if verification.passed:
            return sections, written, records, True

        repair_context_path = _write_module_repair_context(
            work_dir,
            project_dir,
            batch,
            round_index,
            batch_index,
            attempt,
            verification,
            result.content,
        )
        _record_module_experience(work_dir, config, batch, verification, repair_context_path, on_event)
        if on_event:
            on_event(
                "module_milestone_repair_needed",
                {
                    "round": round_index,
                    "batch": batch.name,
                    "batch_title": batch.title,
                    "batch_index": batch_index,
                    "failed_step": verification.failed_step,
                    "reports": [str(path) for path in verification.reports],
                    "repair_context": str(repair_context_path),
                    "attempt": attempt,
                    "max_attempts": max_attempts - 1,
                    "backend": "opencode",
                },
            )
        if attempt + 1 >= max_attempts:
            sections.extend(
                [
                    "",
                    f"## OpenCode 模块里程碑 {batch_index}/{batch_total}: {batch.title} 未完成",
                    "",
                    "本模块没有达到编译/静态检查/串口日志验收要求，系统已停止后续模块生成。",
                ]
            )
            return sections, written, records, False

    return sections, written, records, False


def _write_opencode_project_state(
    project_dir: Path,
    config: ProjectConfig,
    milestones: tuple[GenerationBatch, ...],
    completed_modules: list[dict[str, Any]],
    *,
    current_batch: GenerationBatch | None,
    records: list[dict[str, Any]],
) -> Path:
    state_path = project_dir / OPENCODE_CONTEXT_DIR / "state" / "project_state.json"
    completed_names = {str(module.get("name") or "") for module in completed_modules}
    payload = {
        "project": config.project_name,
        "purpose": "给 OpenCode 后续生成/修复读取的轻量工程状态摘要，避免重复扫描全工程。",
        "read_strategy": [
            "先读当前 task.md 和本 project_state.json。",
            "若文件摘要已经在 source_files/recent_writes 中，只有准备修改、验证或排错该文件时才再次 read。",
            "允许按需读取 ThirdParty/STM32Cube 的头文件、源码或示例来确认 HAL/CMSIS 接口；禁止修改 ThirdParty。",
            "不要读取 build、无关源码或刚刚写过但不需要继续修改的文件。",
        ],
        "completed_modules": completed_modules,
        "current_module": _opencode_batch_state(current_batch) if current_batch else None,
        "remaining_modules": [
            _opencode_batch_state(batch)
            for batch in milestones
            if batch.name not in completed_names and (not current_batch or batch.name != current_batch.name)
        ],
        "recent_writes": records[-40:],
        "source_files": _opencode_source_file_state(project_dir),
    }
    _write_text_if_changed(state_path, dumps_pretty(payload))
    return state_path


def _opencode_batch_state(batch: GenerationBatch | None) -> dict[str, Any]:
    if batch is None:
        return {}
    return {
        "name": batch.name,
        "title": batch.title,
        "file_targets": list(batch.file_targets),
        "required_logs": list(batch.required_logs),
        "requires_runtime_probe": batch.requires_runtime_probe,
    }


def _opencode_completed_module_state(
    batch: GenerationBatch,
    batch_index: int,
    written: list[Path],
    records: list[dict[str, Any]],
    project_dir: Path,
) -> dict[str, Any]:
    return {
        "name": batch.name,
        "title": batch.title,
        "index": batch_index,
        "file_targets": list(batch.file_targets),
        "required_logs": list(batch.required_logs),
        "written_files": [
            str(path.relative_to(project_dir)) if path.is_relative_to(project_dir) else str(path)
            for path in written[:80]
        ],
        "write_records": records[-20:],
    }


def _opencode_source_file_state(project_dir: Path) -> list[dict[str, Any]]:
    files: list[dict[str, Any]] = []
    if not project_dir.exists():
        return files
    for root, dirnames, filenames in os.walk(project_dir):
        dirnames[:] = [
            name
            for name in dirnames
            if name not in {".git", "build", "ThirdParty", "__pycache__", ".opencode", OPENCODE_CONTEXT_DIR}
        ]
        root_path = Path(root)
        for filename in sorted(filenames):
            path = root_path / filename
            relative = path.relative_to(project_dir).as_posix()
            if path.suffix.lower() not in {".c", ".h", ".s", ".ld", ".md", ".sh"} and filename != "Makefile":
                continue
            try:
                data = path.read_bytes()
            except OSError:
                continue
            files.append(
                {
                    "path": relative,
                    "bytes": len(data),
                    "sha1": hashlib.sha1(data).hexdigest()[:12],
                }
            )
    return files[:160]


def _run_opencode_generation_task(
    backend: OpenCodeBackend,
    config: ProjectConfig,
    work_dir: Path,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    input_files: list[Path],
    repair_context_path: Path | None,
    task_text: str,
    round_index: int,
    phase: str,
    title: str,
    batch: str | None,
    batch_index: int | None,
    batch_total: int | None,
    on_event: Callable[[str, dict[str, Any]], None] | None,
) -> OpenCodeRunResult:
    context_files = _prepare_opencode_context(
        config,
        project_dir,
        hardware_knowledge_path,
        pin_map_path,
        sdk_manifest_path,
        sdk_api_index_path,
        repair_context_path,
    )
    agent_context_files = _publish_agent_context_package(project_dir, work_dir, context_files)
    task_path = project_dir / OPENCODE_CONTEXT_DIR / "context" / "task.md"
    _write_text_if_changed(task_path, task_text)
    if on_event:
        on_event(
            "opencode_context_ready",
            {
                "round": round_index,
                "phase": phase,
                "batch": batch,
                "batch_index": batch_index,
                "batch_total": batch_total,
                "task": str(task_path.relative_to(project_dir)),
                "context_files": context_files,
                "agent_context_dir": str((work_dir / "agent_context").resolve()),
                "agent_context_files": agent_context_files,
                "cache_strategy": "固定提示词 + 固定上下文路径；大文件由 OpenCode read/grep/list 工具按需读取",
            },
        )
    prompt = (
        "请读取 `.embedded_agent_codegen/context/task.md`，"
        "再按 `AGENTS.md` 的嵌入式工程约束完成当前任务。"
        "不要在最终回答中粘贴完整文件；完成后用中文简要说明修改和验证结果。"
    )
    return backend.run_task(
        project_dir=project_dir,
        work_dir=work_dir,
        round_index=round_index,
        phase=phase,
        title=title,
        prompt=prompt,
        batch=batch,
        on_event=on_event,
    )


def _publish_agent_context_package(project_dir: Path, work_dir: Path, context_files: list[str]) -> list[str]:
    """Expose the OpenCode context outside stm32_project for UI/user inspection."""

    package_dir = work_dir / "agent_context"
    package_dir.mkdir(parents=True, exist_ok=True)
    exported: list[str] = []
    prefix = f"{OPENCODE_CONTEXT_DIR}/context/"
    for relative in context_files:
        if not relative.startswith(prefix):
            continue
        source = project_dir / relative
        if not source.is_file():
            continue
        target = package_dir / relative[len(prefix):]
        target.parent.mkdir(parents=True, exist_ok=True)
        text = source.read_text(encoding="utf-8", errors="ignore")
        _write_text_if_changed(target, text)
        exported.append(target.relative_to(work_dir).as_posix())
    readme = package_dir / "README.md"
    _write_text_if_changed(
        readme,
        "# OpenCode Agent Context\n\n"
        "此目录由 embedded-agent 生成，用于给开源代码生成 agent 提供项目信息。\n"
        "代码生成、修改、构建和调试修复由 OpenCode 在 `stm32_project` 中完成。\n",
    )
    exported.append(readme.relative_to(work_dir).as_posix())
    return exported


def _prepare_opencode_context(
    config: ProjectConfig,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    repair_context_path: Path | None,
) -> list[str]:
    context_dir = project_dir / OPENCODE_CONTEXT_DIR / "context"
    module_dir = context_dir / "module_docs"
    module_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []

    def write(name: str, text: str) -> None:
        path = context_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_text_if_changed(path, text)
        written.append(path.relative_to(project_dir).as_posix())

    write(
        "project_metadata.json",
        dumps_pretty(
            {
                "project": config.project_name,
                "target_vendor": config.target_vendor,
                "target_chip": config.target_chip,
                "target_package": config.target_package,
                "build_command": config.make_build.command,
                "reset_command": config.make_reset.command,
                "flash_command": config.make_flash.command,
                "verify_command": config.make_verify.command,
                "quality_gates_command": "PYTHONPATH=$EMBEDDED_AGENT_ROOT python3 -m embedded_driver_pipeline opencode-tool quality-gates --cwd .",
                "note": "具体项目元数据在本文件中维护；任务提示不内嵌具体硬件事实。",
            }
        ),
    )
    requirements_text = _primary_requirements_text(config.module_docs)
    if requirements_text:
        write("requirements.md", requirements_text)
    write("agent_context_contract.md", _agent_context_contract())
    board_profile_file = pin_map_path.parent / "board_profile.json"
    if board_profile_file.exists():
        write("board_profile.json", _read_limited(board_profile_file, 120_000))
    else:
        write(
            "board_profile.json",
            dumps_pretty(
                {
                    "version": 1,
                    "available": False,
                    "note": "未找到 board_profile.json；代码智能体必须回退读取 pin_map.json 和 hardware_knowledge.md，并要求人工确认时钟、下载方式和日志串口。",
                    "target": {
                        "vendor": config.target_vendor,
                        "chip": config.target_chip,
                        "package": config.target_package,
                    },
                }
            ),
        )
    write("mcu_capability.json", dumps_pretty(platform_context(config.target_vendor, config.target_chip)))
    write("hardware_summary.json", dumps_pretty(_hardware_summary_from_pin_map(pin_map_path)))
    write("hardware_knowledge.md", _read_limited(hardware_knowledge_path, 180_000))
    write("pin_map.json", _read_limited(pin_map_path, 80_000))
    write("sdk_manifest.json", _read_limited(sdk_manifest_path, 80_000))
    write("sdk_relevant_api.md", _build_relevant_sdk_context(pin_map_path, sdk_api_index_path))
    platform_guide = _platform_development_guide_context(config, 80_000)
    write("platform_development_guide.md", platform_guide)
    if platform_display_name(config.target_vendor, config.target_chip) == "STM32":
        write("stm32_development_guide.md", platform_guide)
    cubemx_manifest_file = cubemx_project_manifest_path(config.output_dir)
    cubemx_ioc_file = cubemx_ioc_summary_path(config.output_dir)
    project_base_file = project_base_path(config.output_dir)
    overlay_manifest_file = agent_overlay_manifest_path(config.output_dir)
    if project_base_file.exists():
        write("project_base.json", _read_limited(project_base_file, 80_000))
    else:
        write("project_base.json", dumps_pretty(config.project_base))
    if cubemx_manifest_file.exists():
        write("cubemx_project_manifest.json", _read_limited(cubemx_manifest_file, 160_000))
    else:
        write("cubemx_project_manifest.json", dumps_pretty({"available": False, "reason": "未上传 CubeMX 工程基座"}))
    if cubemx_ioc_file.exists():
        write("cubemx_ioc_summary.json", _read_limited(cubemx_ioc_file, 120_000))
    else:
        write("cubemx_ioc_summary.json", dumps_pretty({"available": False, "reason": "未上传 CubeMX .ioc"}))
    if overlay_manifest_file.exists():
        write("agent_overlay_manifest.json", _read_limited(overlay_manifest_file, 80_000))
    else:
        write("agent_overlay_manifest.json", dumps_pretty({"available": False, "reason": "尚未生成 embedded-agent overlay"}))
    write("power_profile.json", dumps_pretty(config.power_profile))
    write("resource_budget.json", dumps_pretty(config.resource_budget))
    write("rtos_profile.json", dumps_pretty(config.rtos_profile))
    for contract_name, contract_path in iter_context_contract_paths(config.target_vendor, config.target_chip):
        write(f"contracts/{contract_name}", _read_limited(contract_path, 80_000))
    codegen_skill_entries: list[dict[str, str]] = []
    for layer in _selected_codegen_skill_layers(config):
        skill_id = str(layer["id"])
        title = str(layer.get("title") or skill_id)
        context_name = f"codegen_skills/{skill_id}.md"
        write(context_name, _read_limited(layer["source_path"], 80_000))
        codegen_skill_entries.append(
            {
                "id": skill_id,
                "title": title,
                "context_path": f".embedded_agent_codegen/context/{context_name}",
            }
        )
    write("codegen_skills/index.md", _codegen_skills_index(config, codegen_skill_entries))
    if repair_context_path:
        write("repair_context.json", _read_limited(repair_context_path, 80_000))

    module_paths: list[str] = []
    for index, path in enumerate(config.module_docs, start=1):
        if not path.exists() or not path.is_file():
            continue
        name = f"{index:02d}_{_safe_context_filename(path.name)}"
        dest = module_dir / name
        _write_text_if_changed(dest, _read_limited(path, 180_000))
        module_paths.append(dest.relative_to(project_dir).as_posix())
        written.append(dest.relative_to(project_dir).as_posix())

    state_path = project_dir / OPENCODE_CONTEXT_DIR / "state" / "project_state.json"
    if state_path.exists():
        written.append(state_path.relative_to(project_dir).as_posix())

    primary_inputs = {
        "project_metadata": ".embedded_agent_codegen/context/project_metadata.json",
        "agent_context_contract": ".embedded_agent_codegen/context/agent_context_contract.md",
        "requirements": ".embedded_agent_codegen/context/requirements.md",
        "board_profile": ".embedded_agent_codegen/context/board_profile.json",
        "mcu_capability": ".embedded_agent_codegen/context/mcu_capability.json",
        "hardware_summary": ".embedded_agent_codegen/context/hardware_summary.json",
        "hardware_knowledge": ".embedded_agent_codegen/context/hardware_knowledge.md",
        "pin_map": ".embedded_agent_codegen/context/pin_map.json",
        "sdk_relevant_api": ".embedded_agent_codegen/context/sdk_relevant_api.md",
        "platform_development_guide": ".embedded_agent_codegen/context/platform_development_guide.md",
        "project_base": ".embedded_agent_codegen/context/project_base.json",
        "cubemx_project_manifest": ".embedded_agent_codegen/context/cubemx_project_manifest.json",
        "cubemx_ioc_summary": ".embedded_agent_codegen/context/cubemx_ioc_summary.json",
        "agent_overlay_manifest": ".embedded_agent_codegen/context/agent_overlay_manifest.json",
        "power_profile": ".embedded_agent_codegen/context/power_profile.json",
        "resource_budget": ".embedded_agent_codegen/context/resource_budget.json",
        "rtos_profile": ".embedded_agent_codegen/context/rtos_profile.json",
        "contracts": ".embedded_agent_codegen/context/contracts/",
        "codegen_skills": ".embedded_agent_codegen/context/codegen_skills/index.md",
        "module_docs": ".embedded_agent_codegen/context/module_docs/",
    }
    if platform_display_name(config.target_vendor, config.target_chip) == "STM32":
        primary_inputs["stm32_development_guide"] = ".embedded_agent_codegen/context/stm32_development_guide.md"

    manifest = {
        "context_files": written,
        "primary_inputs": primary_inputs,
        "codegen_skills": codegen_skill_entries,
        "module_docs": module_paths,
        "cache_note": "任务提示只引用固定 task.md；具体需求、硬件和项目元数据都在固定上下文文件中，由 OpenCode 按需读取，以提高缓存命中率。",
    }
    write("manifest.json", dumps_pretty(manifest))
    return written


def _primary_requirements_text(module_docs: tuple[Path, ...]) -> str:
    for path in module_docs:
        if path.name == "requirements.md" and path.exists() and path.is_file():
            return _read_limited(path, 120_000)
    return ""


def _hardware_summary_from_pin_map(pin_map_path: Path) -> dict[str, Any]:
    try:
        pin_map = json.loads(pin_map_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"source": str(pin_map_path), "available": False}
    if not isinstance(pin_map, dict):
        return {"source": str(pin_map_path), "available": False}
    return {
        "source": str(pin_map_path),
        "available": True,
        "target": pin_map.get("target", {}),
        "modules": _compact_context_records(pin_map.get("modules"), 80),
        "peripherals": _compact_context_records(pin_map.get("peripherals"), 120),
        "pins": _compact_context_records(pin_map.get("pins"), 180),
        "circuits": _compact_context_records(pin_map.get("circuits"), 120),
        "led_circuits": _compact_context_records(pin_map.get("led_circuits"), 80),
        "note": "这是通用硬件事实摘要；完整证据以 pin_map.json 和 hardware_knowledge.md 为准。",
    }


def _compact_context_records(value: Any, limit: int) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    records: list[dict[str, Any]] = []
    keep = (
        "name",
        "refdes",
        "interface",
        "type",
        "pins",
        "pin",
        "gpio_pin",
        "signal",
        "net",
        "gpio_net",
        "anode_net",
        "cathode_net",
        "series_resistor",
        "resistor_value",
        "drive_polarity",
        "on_level",
        "active_level",
        "connection",
        "evidence",
    )
    for item in value[:limit]:
        if isinstance(item, dict):
            records.append({key: item[key] for key in keep if key in item})
    return records


def _opencode_module_task(config: ProjectConfig, project_dir: Path, batch: GenerationBatch, batch_index: int, batch_total: int) -> str:
    return f"""
# OpenCode 嵌入式模块任务

阶段：初始工程生成，第 {batch_index}/{batch_total} 个模块
本地工程目录：{project_dir}

分层输入：
- 具体项目元数据：`.embedded_agent_codegen/context/project_metadata.json`
- 具体需求和生成文件树：`.embedded_agent_codegen/context/requirements.md`
- 通用硬件事实摘要：`.embedded_agent_codegen/context/hardware_summary.json`
- 完整硬件证据：`.embedded_agent_codegen/context/pin_map.json`、`.embedded_agent_codegen/context/hardware_knowledge.md`
- SDK 摘要：`.embedded_agent_codegen/context/sdk_relevant_api.md`
- 平台开发指南：`.embedded_agent_codegen/context/platform_development_guide.md`
- 代码生成安全技能：`.embedded_agent_codegen/context/codegen_skills/index.md`
- 工程基座：`.embedded_agent_codegen/context/project_base.json`
- CubeMX 工程清单：`.embedded_agent_codegen/context/cubemx_project_manifest.json`、`.embedded_agent_codegen/context/cubemx_ioc_summary.json`
- embedded-agent overlay：`.embedded_agent_codegen/context/agent_overlay_manifest.json`
- 低功耗/资源/RTOS 约束：`.embedded_agent_codegen/context/power_profile.json`、`.embedded_agent_codegen/context/resource_budget.json`、`.embedded_agent_codegen/context/rtos_profile.json`
- 契约定义：`.embedded_agent_codegen/context/contracts/`
- 其他模块资料：`.embedded_agent_codegen/context/module_docs/`

缓存要求：
- 先读取本文件、`.embedded_agent_codegen/context/manifest.json` 和 `.embedded_agent_codegen/state/project_state.json`。
- `project_state.json` 是上个模块后的轻量工程摘要；如果其中已有文件摘要或最近写入记录，不要为了熟悉工程重复读取。
- 只读取当前模块确实要修改/验证的项目文件，以及必要的硬件知识、pin_map、SDK 摘要和模块资料；需要确认 HAL/CMSIS/厂商 SDK 接口时允许按需读取 `ThirdParty` 下的相关单个文件，但禁止修改；不要读取 `build/` 或无关模块源码。
- `platform_development_guide.md` 只提供当前平台工程经验；不得覆盖 `requirements.md`、`pin_map.json` 和 `hardware_knowledge.md` 中的具体项目事实。
- `codegen_skills/index.md` 是质量和平台安全约束；不得把它当作业务功能来源。
- `power_profile/resource_budget/rtos_profile` 只约束工程属性；未启用低功耗或 RTOS 时不要自行引入相关复杂度。
{_cubemx_overlay_instruction(config)}
- `requirements.md` 的“结构化需求摘要”和“生成文件树”是需求主入口；除非摘要缺失或明确冲突，不要读取或复述完整 `chat_history.jsonl`。
- 优先使用 OpenCode 的 read/grep/glob/list/edit/bash 工具小步修改，以保持高缓存命中率。

当前里程碑：{batch.title}
模块标识：{batch.name}
允许/预期修改文件：
{_bullet_lines(batch.file_targets)}

模块要求：
{batch.instruction}

通用代码结构要求：
{_contract_bullets("opencode_module_structure_rules", config)}

本模块串口验收日志：
{_milestone_log_contract(batch)}

统一构建命令：
{config.make_build.command}

质量检查：
- 构建通过后尽量运行 `embedded_quality_gates`，至少覆盖危险 C 用法、Makefile 源文件、资源预算、低功耗和 RTOS 基础规则。

硬性要求：
{_contract_bullets("opencode_module_hard_requirements", config)}
""".strip()


def _opencode_module_repair_task(
    config: ProjectConfig,
    project_dir: Path,
    batch: GenerationBatch,
    batch_index: int,
    batch_total: int,
    repair_context_path: Path | None,
    last_response: str,
    attempt: int,
    max_attempts: int,
) -> str:
    return f"""
# OpenCode 嵌入式模块修复任务

阶段：模块里程碑修复，第 {batch_index}/{batch_total} 个模块，修复 {attempt}/{max_attempts}
本地工程目录：{project_dir}

具体项目元数据、需求、生成文件树和硬件事实均在 `.embedded_agent_codegen/context/` 下，先读 manifest 和 repair_context，再按需读取具体文件。
平台开发指南在 `.embedded_agent_codegen/context/platform_development_guide.md`，只用于工程方法和常见坑排查，不得覆盖项目事实。

当前模块：{batch.title}
模块标识：{batch.name}
允许/预期修改文件：
{_bullet_lines(batch.file_targets)}

修复上下文文件：
- `.embedded_agent_codegen/context/repair_context.json`

上一轮 OpenCode 摘要：
{_limit_text(last_response, 6000, "上一轮 OpenCode 摘要")}

请继续修复当前模块：
1. 读取 `.embedded_agent_codegen/context/repair_context.json`、`.embedded_agent_codegen/state/project_state.json` 和 `.embedded_agent_codegen/context/requirements.md`；
2. 先根据 repair_context 中的 reports/focus_files/read_strategy 和 project_state 的文件摘要判断问题位置；
3. 读取策略：
{_contract_bullets("opencode_repair_strategy", config)}
4. 只做阻塞问题需要的最小修改；
5. 运行 `{config.make_build.command}`；
5.1 构建通过后尽量运行 `embedded_quality_gates` 或 `PYTHONPATH=$EMBEDDED_AGENT_ROOT python3 -m embedded_driver_pipeline opencode-tool quality-gates --cwd .`；
6. 如果本模块要求串口日志，保证真实执行路径会输出要求日志；
7. 不能进入后续模块，不能用总结代替代码修改。

严禁修改 `ThirdParty` 下的厂商 SDK、`AGENTS.md`、`opencode.json` 和 `.embedded_agent_codegen/`。
""".strip()


def _opencode_repair_or_single_task(
    config: ProjectConfig,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    repair_context_path: Path | None,
    round_index: int,
) -> str:
    phase = f"第 {round_index} 轮小范围修复" if repair_context_path else "单次工程生成"
    if repair_context_path:
        initial_reads = """
- `.embedded_agent_codegen/context/repair_context.json`
- `.embedded_agent_codegen/state/project_state.json`
- `.embedded_agent_codegen/context/agent_context_contract.md`
- `.embedded_agent_codegen/context/codegen_skills/index.md`
- `.embedded_agent_codegen/context/requirements.md`
- `.embedded_agent_codegen/context/project_base.json`
- `.embedded_agent_codegen/context/power_profile.json`
- `.embedded_agent_codegen/context/resource_budget.json`
- `.embedded_agent_codegen/context/rtos_profile.json`
- repair_context 的 `focus_files` 中与本次现象直接相关的少数文件

只有在确认硬件事实、引脚、SDK 接口、低功耗/RTOS/资源规则或通用工程方法时，才继续读取 `pin_map.json`、`hardware_knowledge.md`、`sdk_relevant_api.md`、`platform_development_guide.md`、`contracts/`、`codegen_skills/` 下的具体规则或厂商 SDK 里的相关单个文件。
""".strip()
        execution_contract = f"""
修复轮执行闭环：
- 当前是实际调试修复，不是规划咨询；给出根因假设后必须继续完成文件修改和验证。
- 根因假设必须短，最多 5 行；如果 repair_context.latest_reports 里已有 static_quality findings，优先按 finding 的 path/line/kind 定点读取和修改。
- 本轮最多读取 8 个项目文件；不得重复读取同一文件，除非修改后验证失败需要二次确认。
- 如果已经能定位为软件问题，必须调用 edit/patch 做最小修改，不能只输出分析。
- 如果判断更可能是硬件连接/供电/串口线序问题，输出明确核查项并结束，不能静默等待。
- 修改后必须运行 `{config.make_build.command}`；构建失败则继续小范围修复一次。

通用串口/协议类故障规则：
{_contract_bullets("serial_protocol_repair_contract", config)}
""".strip()
    else:
        initial_reads = """
- `.embedded_agent_codegen/context/manifest.json`
- `.embedded_agent_codegen/context/agent_context_contract.md`
- `.embedded_agent_codegen/context/project_metadata.json`
- `.embedded_agent_codegen/context/requirements.md`
- `.embedded_agent_codegen/context/project_base.json`
- `.embedded_agent_codegen/context/hardware_summary.json`
- `.embedded_agent_codegen/context/pin_map.json` 和 `.embedded_agent_codegen/context/hardware_knowledge.md`
- `.embedded_agent_codegen/context/sdk_relevant_api.md`
- `.embedded_agent_codegen/context/platform_development_guide.md`
- `.embedded_agent_codegen/context/codegen_skills/index.md`
- `.embedded_agent_codegen/context/power_profile.json`
- `.embedded_agent_codegen/context/resource_budget.json`
- `.embedded_agent_codegen/context/rtos_profile.json`
- 如果 `project_base.type=cubemx_project`，继续读取 `.embedded_agent_codegen/context/cubemx_project_manifest.json` 和 `.embedded_agent_codegen/context/cubemx_ioc_summary.json`
- 如果 `project_base.type=cubemx_project`，继续读取 `.embedded_agent_codegen/context/agent_overlay_manifest.json`，已有 overlay 文件优先复用，不要重写无关模块。
- `.embedded_agent_codegen/context/contracts/validation_contract.json`
- 模块资料目录：`.embedded_agent_codegen/context/module_docs/`
""".strip()
        execution_contract = ""
    module_plan = "" if repair_context_path else _opencode_full_project_module_plan(config, hardware_knowledge_path, pin_map_path)
    work_scope = (
        "修复轮只解决 repair context 中的阻塞问题，不要重写整个工程。"
        if repair_context_path
        else "本轮要一次性完成完整嵌入式工程代码；不要只给计划，也不要把功能留到后续模块。"
    )
    return f"""
# OpenCode 嵌入式 {phase}

本地工程目录：{project_dir}

请先读取：
{initial_reads}

完整工程目标：
{module_plan}

工作要求：
- 使用 OpenCode 工具读取当前工程和上下文包，按 OpenCode 自己的 agent 流程自主规划并完成必要文件修改。
- embedded-agent 当前只提供项目信息，不再拆分代码生成步骤；不要把本任务提示当作业务需求来源。
- 必须先判断 `project_base.json`：
  - `type=template`：以 embedded-agent 内置模板为基座生成完整工程。
  - `type=cubemx_project`：以用户上传的 CubeMX Makefile/CMake 工程为基座做增量开发，不重新生成 CubeMX 初始化代码。
{_cubemx_overlay_instruction(config)}
- 代码生成安全技能只约束实现质量和平台边界，不能替代 `requirements.md` 的业务功能规划。
- 低功耗、低资源占用、RTOS 目标必须由对应 profile 启用；未启用时不要主动引入 Stop/Standby/FreeRTOS/CMSIS-RTOS2 等复杂度。
- 只能修改项目特有文件；禁止修改 `ThirdParty` 下的厂商 SDK、`AGENTS.md`、`opencode.json` 和 `.embedded_agent_codegen/`。
- CubeMX 基座模式下只按 cubemx_overlay_contract.json 维护 overlay；如果必须突破契约边界，先说明触发原因并保持最小 diff。
- 新增和修改的源码注释、接口说明和 README 说明必须使用中文；代码标识符、路径、宏名、寄存器名保持原样。
- 延时、超时和周期任务必须优先使用定时器 tick 或 TIM 状态机实现，禁止在主循环、协议解析、回调和 ISR 中新增阻塞式 `HAL_Delay` 或忙等延时。
- 必须运行 `{config.make_build.command}`，目标是 0 warning / 0 error。
- 构建通过后尽量运行 `embedded_quality_gates`；如果该 OpenCode 工具不可用，可在工程目录执行 `PYTHONPATH=$EMBEDDED_AGENT_ROOT python3 -m embedded_driver_pipeline opencode-tool quality-gates --cwd .` 或 `$EMBEDDED_AGENT_ROOT/scripts/check_*.py` 中的对应脚本。
- {work_scope}
- 修复轮按“现象驱动自动诊断”工作：用户可能只描述板上现象，不会指出具体根因；必须先读取 repair_context 中的 user_observation、manual_serial_log、latest_reports、project_state，再自行定位问题范围。
- 开始修改前先给出根因假设和待读文件清单；如果信息不足，优先读取 focus_files、报告指向文件和必要 SDK 接口文件。
- 如果 repair_context.latest_reports 包含 static_quality findings，先处理这些确定缺陷；不要重新展开长篇推理。
- 修复轮读取策略：
{_contract_bullets("opencode_repair_strategy", config)}
{execution_contract}
- 如果真实串口/烧录环境暂时没有输出，不要无限等待；优先保证工程可编译并在代码中保留清晰调试日志。
- 最终回答只用中文摘要和验证结果。

缓存要求：
- 大上下文都在固定文件路径中，按需读取即可。
- 不要把大段上下文复制进最终回答。
""".strip()


def _opencode_full_project_module_plan(config: ProjectConfig, hardware_knowledge_path: Path, pin_map_path: Path) -> str:
    lines = [
        "- embedded-agent 只提供项目上下文，不再拆分代码生成里程碑，不再替 OpenCode 决定业务模块。",
        "- OpenCode 是完整工程代码生成主体：请读取 `.embedded_agent_codegen/context/manifest.json`，再按其中固定上下文路径完成工程。",
        "- 先读取 `project_base.json`：如果 `type=cubemx_project`，当前目录已经由用户上传的 CubeMX Makefile/CMake 工程复制而来，必须在现有工程上增量开发；如果 `type=template`，才按 embedded-agent 模板工程生成。",
        "- CubeMX 基座模式下，`cubemx_project_manifest.json` 和 `cubemx_ioc_summary.json` 是已有工程结构和配置摘要；不要把内置模板结构强行套到上传工程上。",
        "- CubeMX 基座模式下，必须读取 `.embedded_agent_codegen/context/contracts/cubemx_overlay_contract.json`，按其中 overlay 路径和写入边界维护 AI 生成层。",
        "- `requirements.md` 是业务需求和生成文件树的主入口；具体文件、模块、接口和验收标准必须来自该文件。",
        "- `pin_map.json`、`hardware_knowledge.md`、`manual_chunks/module_docs` 和 `sdk_relevant_api.md` 只提供事实证据；不要因为硬件存在某外设就生成未被需求要求的功能。",
        "- `codegen_skills/index.md` 提供通用嵌入式 C、CPU 架构和目标芯片 SDK 的安全约束；这些约束只限制实现质量，不新增业务功能。",
        "- `power_profile.json`、`resource_budget.json`、`rtos_profile.json` 决定是否启用低功耗、资源预算和 RTOS 约束；未启用时不要自行加入复杂框架。",
        "- 如果 `power_profile.power_goal=normal`，不要宣称低功耗达标；如果 `rtos_profile.enabled=false`，不要自行引入 FreeRTOS 或 CMSIS-RTOS2。",
        "- 可以自主规划读取、编辑、构建、修复流程，但最终必须在当前工程目录中产出可构建工程。",
        "- CubeMX 基座模式下的构建接入方式以 cubemx_overlay_contract.json 为准。",
        "- CubeMX 原生工程不会自带 `embedded_agent.mk`；CubeMX 基座模式下若缺失，必须创建该文件，并让主 Makefile 通过 `-include embedded_agent.mk` 最小接入。",
        "- CubeMX 基座模式下新增源文件和 include 路径优先维护 `embedded_agent.mk`，不要直接维护 CubeMX 主 Makefile 的业务源文件清单。",
        "- `embedded_agent.mk` 中 `embedded-agent managed commands begin/end` 之间的 make help/flash/monitor/verify/doctor 等托管命令块不能删除。",
        "- Makefile 至少保留 help、clean、all、flash、reset、verify 目标；统一使用 `make all` 作为编译入口，不再要求 `make build` 别名。",
        "- 调试串口日志保持短行稳定，覆盖启动、初始化、关键状态和错误；发布时可通过 DEBUG=0 关闭日志。",
    ]
    return "\n".join(lines)


def _bullet_lines(values: tuple[str, ...]) -> str:
    return "\n".join(f"- `{value}`" for value in values) if values else "- （未限定）"


def _safe_context_filename(value: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._")
    return safe or "document.md"


def _write_text_if_changed(path: Path, text: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8", errors="ignore") == text:
        return False
    path.write_text(text, encoding="utf-8")
    return True


def _generate_initial_project_in_batches(
    client: OpenAICompatibleClient,
    config: ProjectConfig,
    work_dir: Path,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    input_files: list[Path],
    round_index: int,
    on_event: Callable[[str, dict[str, Any]], None] | None,
) -> tuple[str, list[Path]]:
    plan_payload = _deepseek_plan_payload(
        config,
        project_dir,
        hardware_knowledge_path,
        pin_map_path,
        sdk_manifest_path,
        sdk_api_index_path,
    )
    plan_response = _chat_completions_with_generator_events(
        client,
        plan_payload,
        input_files,
        config,
        round_index,
        on_event,
        phase="plan",
        title="工程生成计划",
    )
    plan_path = model_output_path(work_dir, f"deepseek_plan_round_{round_index}.md")
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(plan_response.content, encoding="utf-8")
    review_payload = _deepseek_plan_review_payload(
        config,
        project_dir,
        hardware_knowledge_path,
        pin_map_path,
        sdk_manifest_path,
        sdk_api_index_path,
        plan_response.content,
    )
    review_response = _chat_completions_with_generator_events(
        client,
        review_payload,
        input_files,
        config,
        round_index,
        on_event,
        phase="plan_review",
        title="工程生成计划审查",
    )
    review_path = model_output_path(work_dir, f"deepseek_plan_review_round_{round_index}.md")
    review_path.parent.mkdir(parents=True, exist_ok=True)
    review_path.write_text(review_response.content, encoding="utf-8")
    plan_contract = _plan_contract_text(plan_response.content, review_response.content)

    combined_sections = [
        "# DeepSeek 模块里程碑生成记录",
        "",
        "## 工程生成计划",
        "",
        plan_response.content,
        "",
        "## 工程生成计划审查",
        "",
        review_response.content,
    ]
    written: list[Path] = []
    milestones = _module_milestones_for_project(config, hardware_knowledge_path, pin_map_path)
    total = len(milestones)
    for index, batch in enumerate(milestones, start=1):
        sections, batch_written, passed = _run_module_milestone_until_verified(
            client,
            config,
            work_dir,
            project_dir,
            hardware_knowledge_path,
            pin_map_path,
            sdk_manifest_path,
            sdk_api_index_path,
            input_files,
            round_index,
            plan_contract,
            batch,
            index,
            total,
            on_event,
        )
        written.extend(batch_written)
        combined_sections.extend(sections)
        if not passed:
            break
    return "\n".join(combined_sections).strip() + "\n", written


def _run_module_milestone_until_verified(
    client: OpenAICompatibleClient,
    config: ProjectConfig,
    work_dir: Path,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    input_files: list[Path],
    round_index: int,
    plan_contract: str,
    batch: GenerationBatch,
    batch_index: int,
    batch_total: int,
    on_event: Callable[[str, dict[str, Any]], None] | None,
) -> tuple[list[str], list[Path], bool]:
    sections: list[str] = []
    written: list[Path] = []
    repair_context_path: Path | None = None
    last_response = ""
    max_attempts = 1
    if config.module_milestone_debug:
        max_attempts += max(1, min(MAX_MODULE_MILESTONE_REPAIR_ROUNDS, config.max_repair_rounds or 1))

    for attempt in range(max_attempts):
        if attempt == 0:
            if on_event:
                on_event(
                    "llm_batch_start",
                    {
                        "round": round_index,
                        "phase": "module_milestone",
                        "batch": batch.name,
                        "batch_title": batch.title,
                        "batch_index": batch_index,
                        "batch_total": batch_total,
                        "file_targets": list(batch.file_targets),
                        "required_logs": list(batch.required_logs),
                        "requires_runtime_probe": batch.requires_runtime_probe,
                    },
                )
            payload = _deepseek_batch_payload(
                config,
                project_dir,
                hardware_knowledge_path,
                pin_map_path,
                sdk_manifest_path,
                sdk_api_index_path,
                plan_contract,
                batch,
                batch_index,
                batch_total,
            )
            phase = "module_milestone"
            title = batch.title
        else:
            if on_event:
                on_event(
                    "llm_batch_repair_start",
                    {
                        "round": round_index,
                        "phase": "module_milestone_repair",
                        "batch": batch.name,
                        "batch_title": batch.title,
                        "batch_index": batch_index,
                        "batch_total": batch_total,
                        "attempt": attempt,
                        "max_attempts": max_attempts - 1,
                        "repair_context": str(repair_context_path) if repair_context_path else "",
                    },
                )
            payload = _deepseek_module_repair_payload(
                config,
                project_dir,
                hardware_knowledge_path,
                pin_map_path,
                sdk_api_index_path,
                plan_contract,
                batch,
                batch_index,
                batch_total,
                repair_context_path,
                last_response,
                attempt,
                max_attempts - 1,
            )
            phase = "module_milestone_repair"
            title = f"{batch.title} 修复 {attempt}/{max_attempts - 1}"

        response = _chat_with_generation_tools(
            client,
            payload,
            input_files if repair_context_path is None else [*input_files, repair_context_path],
            config,
            work_dir,
            project_dir,
            round_index,
            on_event,
            phase=phase,
            title=title,
            batch=batch.name,
            batch_index=batch_index,
            batch_total=batch_total,
        )
        last_response = response.content
        suffix = "" if attempt == 0 else f"_repair_{attempt:02d}"
        batch_path = model_output_path(work_dir, f"deepseek_response_round_{round_index}_batch_{batch_index:02d}_{batch.name}{suffix}.md")
        batch_path.parent.mkdir(parents=True, exist_ok=True)
        batch_path.write_text(response.content, encoding="utf-8")

        batch_write_records: list[dict[str, Any]] = []
        if attempt > 0:
            batch_written = []
            rejected_blocks = _file_block_summary(response.content)
            if rejected_blocks and on_event:
                on_event(
                    "module_repair_file_block_rejected",
                    {
                        "round": round_index,
                        "batch": batch.name,
                        "attempt": attempt,
                        "reason": "模块修复轮只允许 apply_patch 工具小改，完整 file block 已拒绝写入。",
                        "files": rejected_blocks,
                    },
                )
        else:
            batch_written = parse_and_write_file_blocks(response.content, project_dir, on_write=batch_write_records.append)
        batch_written.extend(response.written)
        batch_write_records.extend(response.write_records)
        _append_write_records(work_dir, round_index=round_index, phase=phase, batch=batch.name, records=batch_write_records)
        written.extend(batch_written)
        _emit_module_batch_done(on_event, round_index, phase, batch, batch_index, batch_total, project_dir, batch_written, batch_write_records)
        _append_module_debug_event(
            work_dir,
            batch.name,
            {
                "kind": "milestone_model_done" if attempt == 0 else "milestone_repair_model_done",
                "round": round_index,
                "milestone": batch.name,
                "title": batch.title,
                "index": batch_index,
                "total": batch_total,
                "attempt": attempt,
                "required_logs": list(batch.required_logs),
                "requires_runtime_probe": batch.requires_runtime_probe,
                "files_written": [
                    str(path.relative_to(project_dir)) if path.is_relative_to(project_dir) else str(path)
                    for path in batch_written[:80]
                ],
                "write_modes": _write_mode_counts(batch_write_records),
                "response_path": str(batch_path),
            },
        )

        sections.extend(
            [
                "",
                f"## 模块里程碑 {batch_index}/{batch_total}: {batch.title}" + ("" if attempt == 0 else f" 修复 {attempt}"),
                "",
                response.content,
            ]
        )
        if not config.module_milestone_debug:
            return sections, written, True

        verification = _verify_module_milestone(
            config,
            work_dir,
            project_dir,
            round_index,
            batch,
            batch_index,
            on_event,
        )
        if verification.passed:
            return sections, written, True

        repair_context_path = _write_module_repair_context(
            work_dir,
            project_dir,
            batch,
            round_index,
            batch_index,
            attempt,
            verification,
            response.content,
        )
        _record_module_experience(
            work_dir,
            config,
            batch,
            verification,
            repair_context_path,
            on_event,
        )
        if on_event:
            on_event(
                "module_milestone_repair_needed",
                {
                    "round": round_index,
                    "batch": batch.name,
                    "batch_title": batch.title,
                    "batch_index": batch_index,
                    "failed_step": verification.failed_step,
                    "reports": [str(path) for path in verification.reports],
                    "repair_context": str(repair_context_path),
                    "attempt": attempt,
                    "max_attempts": max_attempts - 1,
                },
            )
        if attempt + 1 >= max_attempts:
            sections.extend(
                [
                    "",
                    f"## 模块里程碑 {batch_index}/{batch_total}: {batch.title} 未完成",
                    "",
                    "本模块没有达到编译/静态检查/串口日志验收要求，系统已停止后续模块生成，不能标记工程生成完成。",
                ]
            )
            return sections, written, False

    return sections, written, False


def _emit_module_batch_done(
    on_event: Callable[[str, dict[str, Any]], None] | None,
    round_index: int,
    phase: str,
    batch: GenerationBatch,
    batch_index: int,
    batch_total: int,
    project_dir: Path,
    batch_written: list[Path],
    batch_write_records: list[dict[str, Any]],
) -> None:
    if not on_event:
        return
    on_event(
        "llm_batch_done",
        {
            "round": round_index,
            "phase": phase,
            "batch": batch.name,
            "batch_title": batch.title,
            "batch_index": batch_index,
            "batch_total": batch_total,
            "files_written": [
                str(path.relative_to(project_dir)) if path.is_relative_to(project_dir) else str(path)
                for path in batch_written[:80]
            ],
            "write_modes": _write_mode_counts(batch_write_records),
            "model_writes": batch_write_records[:80],
        },
    )


def _record_module_experience(
    work_dir: Path,
    config: ProjectConfig,
    batch: GenerationBatch,
    verification: ModuleVerification,
    repair_context: Path,
    on_event: Callable[[str, dict[str, Any]], None] | None,
) -> None:
    try:
        path = record_experience(
            work_dir,
            source="module_milestone",
            stage=f"module:{batch.name}:{verification.failed_step or 'verify'}",
            outcome="needs_repair",
            project=config.project_name,
            chip=config.target_chip,
            problem=f"模块《{batch.title}》未达到验收要求。",
            resolution_hint="停留在当前模块，读取失败报告和相关文件后用 apply_patch 做最小修复，再重新执行模块验收。",
            reports=verification.reports,
            repair_context=repair_context,
            tags=(batch.name, verification.failed_step, "module_milestone"),
            extra={
                "module": batch.name,
                "title": batch.title,
                "required_logs": list(batch.required_logs),
                "requires_runtime_probe": batch.requires_runtime_probe,
                "details": verification.details or {},
            },
        )
    except Exception as exc:
        if on_event:
            on_event("experience_record_failed", {"stage": batch.name, "outcome": "needs_repair", "error": str(exc)})
        return
    if on_event:
        on_event("experience_recorded", {"stage": batch.name, "outcome": "needs_repair", "path": str(path)})


def _chat_completions_with_generator_events(
    client: OpenAICompatibleClient,
    payload: dict[str, Any],
    input_files: list[Path],
    config: ProjectConfig,
    round_index: int,
    on_event: Callable[[str, dict[str, Any]], None] | None,
    *,
    phase: str,
    title: str,
    batch: str | None = None,
    batch_index: int | None = None,
    batch_total: int | None = None,
):
    event_base: dict[str, Any] = {
        "round": round_index,
        "phase": phase,
        "title": title,
    }
    if batch:
        event_base["batch"] = batch
    if batch_index is not None:
        event_base["batch_index"] = batch_index
    if batch_total is not None:
        event_base["batch_total"] = batch_total
    if on_event:
        on_event(
            "llm_request",
            {
                **event_base,
                "command": f"POST {config.models.deepseek_base_url.rstrip('/')}/chat/completions",
                "model": config.models.deepseek_model,
                "thinking": payload.get("thinking"),
                "reasoning_effort": payload.get("reasoning_effort"),
                "stream": payload.get("stream", False),
                "max_tokens": payload.get("max_tokens"),
                "input_files": [str(path) for path in input_files],
                "tools": _summarize_tools(payload.get("tools", [])),
                "messages": _summarize_messages(payload.get("messages", [])),
            },
        )

    def _delta_callback(delta: dict[str, Any]) -> None:
        if not on_event:
            return
        if delta.get("stream_event"):
            on_event(
                "stream_retry",
                {
                    **event_base,
                    "attempt": delta.get("attempt"),
                    "max_attempts": delta.get("max_attempts"),
                    "reason": delta.get("reason", ""),
                    "prefix_content_chars": delta.get("prefix_content_chars", 0),
                    "prefix_reasoning_chars": delta.get("prefix_reasoning_chars", 0),
                },
            )
            return
        on_event(
            "llm_delta",
            {
                **event_base,
                "content_delta": delta.get("content", ""),
                "reasoning_delta": delta.get("reasoning_content", ""),
            },
        )

    response = client.chat_completions(
        payload,
        input_files=input_files,
        on_stream_delta=_delta_callback if on_event else None,
    )
    if on_event:
        usage = _usage_metrics(response.raw)
        on_event(
            "llm_done",
            {
                **event_base,
                "content_chars": len(response.content),
                "reasoning_chars": len(str((response.raw.get("choices") or [{}])[0].get("message", {}).get("reasoning_content") or "")),
                "finish_reason": (response.raw.get("choices") or [{}])[0].get("finish_reason"),
                "usage": usage,
            },
        )
    return response


def _chat_with_generation_tools(
    client: OpenAICompatibleClient,
    payload: dict[str, Any],
    input_files: list[Path],
    config: ProjectConfig,
    work_dir: Path,
    project_dir: Path,
    round_index: int,
    on_event: Callable[[str, dict[str, Any]], None] | None,
    *,
    phase: str,
    title: str,
    batch: str | None = None,
    batch_index: int | None = None,
    batch_total: int | None = None,
) -> GenerationModelResponse:
    tool_payload = dict(payload)
    tool_payload["tools"] = _generation_tools()
    tool_payload["tool_choice"] = "auto"
    response = _chat_completions_with_generator_events(
        client,
        tool_payload,
        input_files,
        config,
        round_index,
        on_event,
        phase=phase,
        title=title,
        batch=batch,
        batch_index=batch_index,
        batch_total=batch_total,
    )
    messages: list[dict[str, Any]] = list(tool_payload.get("messages") or [])
    written: list[Path] = []
    write_records: list[dict[str, Any]] = []
    tool_rounds = 0
    while _tool_calls(response.raw) and tool_rounds < MAX_GENERATION_TOOL_ROUNDS:
        tool_rounds += 1
        messages = _messages_with_generation_tool_results(
            messages,
            response.raw,
            config,
            work_dir,
            project_dir,
            round_index,
            phase,
            batch,
            tool_rounds,
            written,
            write_records,
            on_event,
        )
        followup_payload = dict(tool_payload)
        followup_payload["messages"] = messages
        response = _chat_completions_with_generator_events(
            client,
            followup_payload,
            input_files,
            config,
            round_index,
            on_event,
            phase=phase,
            title=title,
            batch=batch,
            batch_index=batch_index,
            batch_total=batch_total,
        )

    if _tool_calls(response.raw):
        messages = _messages_with_generation_tool_results(
            messages,
            response.raw,
            config,
            work_dir,
            project_dir,
            round_index,
            phase,
            batch,
            MAX_GENERATION_TOOL_ROUNDS + 1,
            written,
            write_records,
            on_event,
            force_limit=True,
        )
        messages.append(
            {
                "role": "user",
                "content": (
                    "本轮本地工具调用次数已达系统上限。请停止继续调用工具，"
                    "基于已完成的修改和工具返回结果，用中文输出本批次完成情况、仍未完成的问题和下一步建议。"
                ),
            }
        )
        final_payload = {key: value for key, value in tool_payload.items() if key not in {"tools", "tool_choice"}}
        final_payload["messages"] = messages
        response = _chat_completions_with_generator_events(
            client,
            final_payload,
            input_files,
            config,
            round_index,
            on_event,
            phase=phase,
            title=title,
            batch=batch,
            batch_index=batch_index,
            batch_total=batch_total,
        )

    large_blocks = _large_file_block_summary(response.content)
    if large_blocks:
        if on_event:
            on_event(
                "file_block_retry",
                {
                    "round": round_index,
                    "phase": phase,
                    "batch": batch,
                    "reason": "模型输出了过大的完整文件，要求改为本地 patch 工具小步修改。",
                    "files": large_blocks,
                },
            )
        messages.append({"role": "assistant", "content": _limit_text(response.content, 4_000, "过大完整文件输出")})
        messages.append(
            {
                "role": "user",
                "content": (
                    "系统检测到你输出了过大的完整文件块，这容易截断、覆盖无关代码并降低缓存命中率。"
                    "请不要继续输出完整文件。请调用 read_file/search_code 查看必要上下文，"
                    "然后调用 apply_patch 只提交最小必要 diff；必要时调用 build_project 验证。"
                ),
            }
        )
        retry_payload = dict(tool_payload)
        retry_payload["messages"] = messages
        response = _chat_completions_with_generator_events(
            client,
            retry_payload,
            input_files,
            config,
            round_index,
            on_event,
            phase=phase,
            title=title,
            batch=batch,
            batch_index=batch_index,
            batch_total=batch_total,
        )
        while _tool_calls(response.raw) and tool_rounds < MAX_GENERATION_TOOL_ROUNDS:
            tool_rounds += 1
            messages = _messages_with_generation_tool_results(
                messages,
                response.raw,
                config,
                work_dir,
                project_dir,
                round_index,
                phase,
                batch,
                tool_rounds,
                written,
                write_records,
                on_event,
            )
            followup_payload = dict(tool_payload)
            followup_payload["messages"] = messages
            response = _chat_completions_with_generator_events(
                client,
                followup_payload,
                input_files,
                config,
                round_index,
                on_event,
                phase=phase,
                title=title,
                batch=batch,
                batch_index=batch_index,
                batch_total=batch_total,
            )

    return GenerationModelResponse(
        content=response.content,
        raw=response.raw,
        written=written,
        write_records=write_records,
    )


def _messages_with_generation_tool_results(
    messages: list[dict[str, Any]],
    raw: dict[str, Any],
    config: ProjectConfig,
    work_dir: Path,
    project_dir: Path,
    round_index: int,
    phase: str,
    batch: str | None,
    tool_round: int,
    written: list[Path],
    write_records: list[dict[str, Any]],
    on_event: Callable[[str, dict[str, Any]], None] | None,
    *,
    force_limit: bool = False,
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

    calls = _tool_calls(raw)
    for index, call in enumerate(calls):
        function = call.get("function") or {}
        name = str(function.get("name") or "")
        tool_call_id = str(call.get("id") or f"generation-tool-{tool_round}-{index}")
        if force_limit or index >= MAX_GENERATION_TOOL_CALLS_PER_ROUND:
            result = {
                "ok": False,
                "tool": name,
                "error": "本轮工具调用数量已达上限，未执行该工具调用。",
            }
            next_messages.append({"role": "tool", "tool_call_id": tool_call_id, "content": _tool_json(result)})
            continue
        args = _tool_arguments(function.get("arguments"))
        if on_event:
            on_event(
                "local_tool_start",
                {
                    "round": round_index,
                    "phase": phase,
                    "batch": batch,
                    "tool_round": tool_round,
                    "tool": name,
                    "args": _summarize_tool_args(args),
                },
            )
        started = time.time()
        result = _execute_generation_tool(name, args, config, work_dir, project_dir, round_index, phase, batch, tool_round, index)
        elapsed = round(time.time() - started, 3)
        written.extend(result.written)
        write_records.extend(result.write_records)
        _append_module_debug_event(
            work_dir,
            batch,
            {
                "kind": "tool",
                "round": round_index,
                "phase": phase,
                "tool_round": tool_round,
                "tool": name,
                "elapsed_seconds": elapsed,
                "args": _summarize_tool_args(args),
                "written": [
                    str(path.relative_to(project_dir)) if path.is_relative_to(project_dir) else str(path)
                    for path in result.written[:80]
                ],
                "write_modes": _write_mode_counts(result.write_records),
                "result": _safe_tool_result_for_event(result.content),
            },
        )
        if on_event:
            on_event(
                "local_tool_done",
                {
                    "round": round_index,
                    "phase": phase,
                    "batch": batch,
                    "tool_round": tool_round,
                    "tool": name,
                    "elapsed_seconds": elapsed,
                    "written": [
                        str(path.relative_to(project_dir)) if path.is_relative_to(project_dir) else str(path)
                        for path in result.written[:80]
                    ],
                    "write_modes": _write_mode_counts(result.write_records),
                    "result": _safe_tool_result_for_event(result.content),
                },
            )
        next_messages.append({"role": "tool", "tool_call_id": tool_call_id, "content": result.content})
    return next_messages


def _execute_generation_tool(
    name: str,
    args: dict[str, Any],
    config: ProjectConfig,
    work_dir: Path,
    project_dir: Path,
    round_index: int,
    phase: str,
    batch: str | None,
    tool_round: int,
    call_index: int,
) -> GenerationToolResult:
    try:
        if name == "project_tree":
            return GenerationToolResult(_tool_json(_tool_project_tree(project_dir, int(args.get("max_files") or 160))), [], [])
        if name == "read_file":
            relative = _safe_project_relative_path(str(args.get("path") or ""), allow_vendor=True)
            max_chars = max(1_000, min(int(args.get("max_chars") or 20_000), 60_000))
            return GenerationToolResult(_tool_json(_tool_read_file(project_dir, relative, max_chars)), [], [])
        if name == "search_code":
            query = str(args.get("query") or "")
            file_glob = str(args.get("file_glob") or "**/*")
            max_matches = max(1, min(int(args.get("max_matches") or 40), 120))
            include_vendor = _glob_targets_vendor(file_glob)
            return GenerationToolResult(_tool_json(_tool_search_code(project_dir, query, file_glob, max_matches, include_vendor=include_vendor)), [], [])
        if name == "search_docs":
            query = str(args.get("query") or "")
            limit = max(1, min(int(args.get("limit") or 5), 12))
            return GenerationToolResult(_tool_json(_tool_search_docs(config.module_docs, query, limit)), [], [])
        if name == "apply_patch":
            patch_text = str(args.get("patch") or "")
            return _tool_apply_patch(project_dir, patch_text)
        if name == "build_project":
            report_path = work_dir / "reports" / f"tool_build_round_{round_index}_{phase}_{batch or 'single'}_{tool_round}_{call_index}.json"
            report = run_make_target("build", config.make_build, project_dir, report_path)
            return GenerationToolResult(
                _tool_json(
                    {
                        "ok": report.status == "passed",
                        "tool": name,
                        "status": report.status,
                        "returncode": report.returncode,
                        "warnings": report.warnings,
                        "errors": report.errors,
                        "report": str(report.path),
                        "excerpt": _tool_report_excerpt(report.path),
                    }
                ),
                [],
                [],
            )
        if name == "serial_capture":
            capture_seconds = max(0.5, min(float(args.get("capture_seconds") or config.serial_debug.capture_seconds), 30.0))
            serial_config = type(config.serial_debug)(
                enabled=config.serial_debug.enabled,
                port=config.serial_debug.port,
                baud=config.serial_debug.baud,
                capture_seconds=capture_seconds,
                max_bytes=config.serial_debug.max_bytes,
            )
            report_path = work_dir / "reports" / f"tool_serial_round_{round_index}_{phase}_{batch or 'single'}_{tool_round}_{call_index}.json"
            report = capture_serial_debug(serial_config, project_dir, report_path)
            return GenerationToolResult(
                _tool_json(
                    {
                        "ok": report.status == "captured",
                        "tool": name,
                        "status": report.status,
                        "port": report.port,
                        "bytes_read": report.bytes_read,
                        "report": str(report.path),
                        "excerpt": _tool_report_excerpt(report.path),
                    }
                ),
                [],
                [],
            )
        if name == "board_status":
            timeout = max(0.2, min(float(args.get("command_timeout") or 1.0), 5.0))
            return GenerationToolResult(_tool_json({"ok": True, "tool": name, "status": read_board_live_status(command_timeout=timeout)}), [], [])
        return GenerationToolResult(_tool_json({"ok": False, "tool": name, "error": f"未知本地工具: {name}"}), [], [])
    except Exception as exc:
        return GenerationToolResult(_tool_json({"ok": False, "tool": name, "error": str(exc)}), [], [])


def _generation_tools() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "project_tree",
                "description": "查看当前嵌入式工程的文件树。默认隐藏 ThirdParty、build、.git 等目录。",
                "strict": True,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "max_files": {"type": "integer", "minimum": 20, "maximum": 500, "description": "最多返回多少个文件路径。"}
                    },
                    "required": ["max_files"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": "读取当前嵌入式工程内文件。允许按需读取 ThirdParty 下的厂商 SDK 头文件、源码和示例以确认接口，但不能越过工程目录；修改 ThirdParty 仍被禁止。",
                "strict": True,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "相对工程根目录的文件路径，例如 Src/main.c。"},
                        "max_chars": {"type": "integer", "minimum": 1000, "maximum": 60000, "description": "最多返回字符数。"},
                    },
                    "required": ["path", "max_chars"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_code",
                "description": "在当前嵌入式工程中搜索代码或文本。默认跳过 ThirdParty、build、.git；如果 file_glob 指向 ThirdParty/**，则只在匹配的 SDK 文件中按需搜索。",
                "strict": True,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "要搜索的字符串或简单关键词。"},
                        "file_glob": {"type": "string", "description": "文件 glob，例如 **/*.c、Inc/*.h、Makefile。"},
                        "max_matches": {"type": "integer", "minimum": 1, "maximum": 120, "description": "最多返回匹配行数。"},
                    },
                    "required": ["query", "file_glob", "max_matches"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_docs",
                "description": "在项目需求、已选手册摘录、模块资料文本中检索正文片段。适合查 AT 命令、默认波特率、模块约束等。",
                "strict": True,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "检索关键词。"},
                        "limit": {"type": "integer", "minimum": 1, "maximum": 12, "description": "最多返回片段数量。"},
                    },
                    "required": ["query", "limit"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "apply_patch",
                "description": "对当前嵌入式工程应用统一 diff patch。用于小范围修改或新建项目特有文件；禁止修改 ThirdParty 厂商 SDK。",
                "strict": True,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "patch": {"type": "string", "description": "标准 unified diff，例如 diff --git a/Src/main.c b/Src/main.c ..."}
                    },
                    "required": ["patch"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "build_project",
                "description": "在本地嵌入式工程目录执行配置中的构建命令，CubeMX Makefile 默认使用 make all，返回精简编译/链接输出。",
                "strict": True,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "target": {"type": "string", "enum": ["build"], "description": "固定传 build。"}
                    },
                    "required": ["target"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "serial_capture",
                "description": "从配置的真实调试串口采集固件运行日志。通常在烧录后或运行修复阶段使用。",
                "strict": True,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "capture_seconds": {"type": "number", "minimum": 0.5, "maximum": 30, "description": "采集秒数。"}
                    },
                    "required": ["capture_seconds"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "board_status",
                "description": "只读检查当前电脑上的烧录器、ST-Link、串口可见状态。",
                "strict": True,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "command_timeout": {"type": "number", "minimum": 0.2, "maximum": 5, "description": "外部检测命令超时时间。"}
                    },
                    "required": ["command_timeout"],
                    "additionalProperties": False,
                },
            },
        },
    ]


def _usage_metrics(raw: dict[str, Any]) -> dict[str, Any]:
    usage = raw.get("usage") if isinstance(raw, dict) else None
    if not isinstance(usage, dict):
        return {}
    hit = int(usage.get("prompt_cache_hit_tokens") or 0)
    miss = int(usage.get("prompt_cache_miss_tokens") or 0)
    prompt = int(usage.get("prompt_tokens") or hit + miss or 0)
    completion = int(usage.get("completion_tokens") or 0)
    total = int(usage.get("total_tokens") or prompt + completion)
    details = usage.get("completion_tokens_details")
    reasoning = int(details.get("reasoning_tokens") or 0) if isinstance(details, dict) else 0
    cache_total = hit + miss
    return {
        "prompt_tokens": prompt,
        "prompt_cache_hit_tokens": hit,
        "prompt_cache_miss_tokens": miss,
        "prompt_cache_hit_ratio": round(hit / cache_total, 4) if cache_total else None,
        "completion_tokens": completion,
        "reasoning_tokens": reasoning,
        "total_tokens": total,
    }


def _tool_calls(raw: dict[str, Any]) -> list[dict[str, Any]]:
    choices = raw.get("choices") or []
    if not choices:
        return []
    message = choices[0].get("message") or {}
    calls = message.get("tool_calls") or []
    return [call for call in calls if isinstance(call, dict)]


def _large_file_block_summary(text: str) -> list[dict[str, Any]]:
    summary: list[dict[str, Any]] = []
    total_bytes = 0
    for match in FILE_BLOCK_RE.finditer(text):
        path = match.group(1).strip()
        content = match.group(2)
        size = len(content.encode("utf-8"))
        total_bytes += size
        if size > 12_000:
            summary.append({"path": path, "bytes": size, "reason": "single_file_too_large"})
    if total_bytes > 28_000:
        summary.append({"path": "*", "bytes": total_bytes, "reason": "total_file_blocks_too_large"})
    return summary[:8]


def _file_block_summary(text: str) -> list[dict[str, Any]]:
    return [
        {"path": match.group(1).strip(), "bytes": len(match.group(2).encode("utf-8"))}
        for match in FILE_BLOCK_RE.finditer(text)
    ][:20]


def _tool_arguments(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if not value:
        return {}
    try:
        parsed = json.loads(str(value))
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _tool_json(data: dict[str, Any]) -> str:
    return _limit_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2), MAX_TOOL_RESULT_CHARS, "本地工具结果")


def _summarize_tool_args(args: dict[str, Any]) -> dict[str, Any]:
    summarized: dict[str, Any] = {}
    for key, value in args.items():
        if key == "patch":
            summarized[key] = f"{len(str(value))} chars"
        else:
            text = str(value)
            summarized[key] = text if len(text) <= 300 else text[:300] + "...[已截断]"
    return summarized


def _safe_tool_result_for_event(content: str) -> dict[str, Any]:
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        return {"text": _limit_text(content, 6_000, "工具结果")}
    if not isinstance(parsed, dict):
        return {"text": _limit_text(content, 6_000, "工具结果")}
    result = dict(parsed)
    if "matches" in result and isinstance(result["matches"], list):
        result["matches"] = result["matches"][:20]
    if "files" in result and isinstance(result["files"], list):
        result["files"] = result["files"][:80]
    if "excerpt" in result and isinstance(result["excerpt"], dict):
        excerpt = dict(result["excerpt"])
        if "stdout" in excerpt:
            excerpt["stdout"] = str(excerpt["stdout"])[-4_000:]
        if "stderr" in excerpt:
            excerpt["stderr"] = str(excerpt["stderr"])[-4_000:]
        result["excerpt"] = excerpt
    return result


def _tool_project_tree(project_dir: Path, max_files: int) -> dict[str, Any]:
    files: list[str] = []
    truncated = False
    for path in _iter_project_files(project_dir):
        relative = path.relative_to(project_dir)
        files.append(relative.as_posix())
        if len(files) >= max_files:
            truncated = True
            break
    return {"ok": True, "tool": "project_tree", "root": str(project_dir), "files": files, "truncated": truncated}


def _tool_read_file(project_dir: Path, relative: Path, max_chars: int) -> dict[str, Any]:
    path = project_dir / relative
    if not path.exists() or not path.is_file():
        return {"ok": False, "tool": "read_file", "path": relative.as_posix(), "error": "文件不存在"}
    text = path.read_text(encoding="utf-8", errors="ignore")
    return {
        "ok": True,
        "tool": "read_file",
        "path": relative.as_posix(),
        "chars": len(text),
        "truncated": len(text) > max_chars,
        "content": text[:max_chars],
    }


def _tool_search_code(
    project_dir: Path,
    query: str,
    file_glob: str,
    max_matches: int,
    *,
    include_vendor: bool = False,
) -> dict[str, Any]:
    if not query.strip():
        return {"ok": False, "tool": "search_code", "error": "query 不能为空"}
    matches: list[dict[str, Any]] = []
    for path in _iter_project_files(project_dir, include_vendor=include_vendor):
        relative = path.relative_to(project_dir)
        if not _path_matches_glob(relative, file_glob):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for line_no, line in enumerate(text.splitlines(), start=1):
            if query.lower() in line.lower():
                matches.append({"path": relative.as_posix(), "line": line_no, "text": line[:500]})
                if len(matches) >= max_matches:
                    return {"ok": True, "tool": "search_code", "query": query, "matches": matches, "truncated": True}
    return {"ok": True, "tool": "search_code", "query": query, "matches": matches, "truncated": False}


def _glob_targets_vendor(file_glob: str) -> bool:
    normalized = file_glob.replace("\\", "/").lstrip("./")
    return normalized == "ThirdParty" or normalized.startswith("ThirdParty/")


def _path_matches_glob(relative: Path, file_glob: str) -> bool:
    if not file_glob or file_glob == "**/*":
        return True
    normalized = file_glob.replace("\\", "/")
    value = relative.as_posix()
    return fnmatch.fnmatchcase(value, normalized) or relative.match(normalized)


def _iter_project_files(project_dir: Path, *, include_vendor: bool = False) -> list[Path]:
    if not project_dir.exists():
        return []
    files: list[Path] = []
    skip_dirs = set(SKIP_TREE_DIRS)
    if include_vendor:
        skip_dirs.discard("ThirdParty")
    for root, dirnames, filenames in os.walk(project_dir):
        dirnames[:] = [name for name in dirnames if name not in skip_dirs]
        root_path = Path(root)
        for filename in sorted(filenames):
            files.append(root_path / filename)
    return files


def _tool_search_docs(paths: tuple[Path, ...], query: str, limit: int) -> dict[str, Any]:
    if not query.strip():
        return {"ok": False, "tool": "search_docs", "error": "query 不能为空"}
    tokens = [token.lower() for token in re.split(r"\s+", query.strip()) if token.strip()]
    chunks: list[dict[str, Any]] = []
    for path in paths:
        if not path.exists() or not path.is_file():
            continue
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        for index, line in enumerate(lines):
            lowered = line.lower()
            if any(token in lowered for token in tokens):
                start = max(0, index - 3)
                end = min(len(lines), index + 4)
                chunks.append(
                    {
                        "path": str(path),
                        "line": index + 1,
                        "text": "\n".join(lines[start:end])[:3000],
                    }
                )
                if len(chunks) >= limit:
                    return {"ok": True, "tool": "search_docs", "query": query, "chunks": chunks, "truncated": True}
    return {"ok": True, "tool": "search_docs", "query": query, "chunks": chunks, "truncated": False}


def _tool_apply_patch(project_dir: Path, patch_text: str) -> GenerationToolResult:
    if not patch_text.strip():
        return GenerationToolResult(_tool_json({"ok": False, "tool": "apply_patch", "error": "patch 不能为空"}), [], [])
    changed_relatives = _patch_changed_paths(patch_text)
    if not changed_relatives:
        return GenerationToolResult(_tool_json({"ok": False, "tool": "apply_patch", "error": "未识别到 patch 修改路径"}), [], [])
    before_sizes = {relative: _file_size(project_dir / relative) for relative in changed_relatives}
    before_fingerprints = {relative: _file_fingerprint(project_dir / relative) for relative in changed_relatives}
    check = subprocess.run(
        ["patch", "-p1", "--dry-run", "--batch", "--forward"],
        cwd=project_dir,
        input=patch_text,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=30,
    )
    if check.returncode != 0:
        return GenerationToolResult(
            _tool_json(
                {
                    "ok": False,
                    "tool": "apply_patch",
                    "status": "check_failed",
                    "returncode": check.returncode,
                    "stdout": check.stdout[-4000:],
                    "stderr": check.stderr[-4000:],
                    "paths": [path.as_posix() for path in changed_relatives],
                }
            ),
            [],
            [],
        )
    applied = subprocess.run(
        ["patch", "-p1", "--batch", "--forward"],
        cwd=project_dir,
        input=patch_text,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=30,
    )
    if applied.returncode != 0:
        return GenerationToolResult(
            _tool_json(
                {
                    "ok": False,
                    "tool": "apply_patch",
                    "status": "apply_failed",
                    "returncode": applied.returncode,
                    "stdout": applied.stdout[-4000:],
                    "stderr": applied.stderr[-4000:],
                    "paths": [path.as_posix() for path in changed_relatives],
                }
            ),
            [],
            [],
        )
    after_fingerprints = {relative: _file_fingerprint(project_dir / relative) for relative in changed_relatives}
    effective_relatives = [
        relative
        for relative in changed_relatives
        if before_fingerprints.get(relative) != after_fingerprints.get(relative)
    ]
    if not effective_relatives:
        return GenerationToolResult(
            _tool_json(
                {
                    "ok": False,
                    "tool": "apply_patch",
                    "status": "no_effect",
                    "returncode": applied.returncode,
                    "stdout": applied.stdout[-4000:],
                    "stderr": applied.stderr[-4000:],
                    "paths": [path.as_posix() for path in changed_relatives],
                    "error": "patch 命令返回成功，但目标工程文件内容没有变化",
                }
            ),
            [],
            [],
        )
    written = [project_dir / relative for relative in effective_relatives if (project_dir / relative).exists()]
    records = [
        {
            "path": relative.as_posix(),
            "mode": "patch_apply",
            "old_bytes": before_sizes.get(relative, 0),
            "new_bytes": _file_size(project_dir / relative),
        }
        for relative in effective_relatives
    ]
    return GenerationToolResult(
        _tool_json(
            {
                "ok": True,
                "tool": "apply_patch",
                "status": "applied",
                "paths": [path.as_posix() for path in changed_relatives],
                "effective_paths": [path.as_posix() for path in effective_relatives],
                "stdout": applied.stdout[-2000:],
                "stderr": applied.stderr[-2000:],
            }
        ),
        written,
        records,
    )


def _patch_changed_paths(patch_text: str) -> list[Path]:
    candidates: list[str] = []
    for line in patch_text.splitlines():
        if line.startswith("diff --git "):
            parts = line.split()
            if len(parts) >= 4:
                candidates.extend([parts[2], parts[3]])
        elif line.startswith(("--- ", "+++ ")):
            value = line[4:].split("\t", 1)[0].strip()
            candidates.append(value)
    result: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        if candidate == "/dev/null":
            continue
        if candidate.startswith(("a/", "b/")):
            candidate = candidate[2:]
        relative = _safe_project_relative_path(candidate, allow_vendor=False)
        key = relative.as_posix()
        if key not in seen:
            seen.add(key)
            result.append(relative)
    return result


def _safe_project_relative_path(value: str, *, allow_vendor: bool) -> Path:
    relative = _safe_relative_path(value)
    if relative.parts and relative.parts[0] in {".git", "build"}:
        raise ValueError(f"禁止访问生成工程内部目录: {value}")
    if not allow_vendor and relative.parts and relative.parts[0] == "ThirdParty":
        raise ValueError(f"禁止修改 ThirdParty 厂商 SDK 文件: {value}")
    return relative


def _file_size(path: Path) -> int:
    try:
        return path.stat().st_size if path.exists() else 0
    except OSError:
        return 0


def _file_fingerprint(path: Path) -> str | None:
    try:
        if not path.exists() or not path.is_file():
            return None
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _tool_report_excerpt(path: Path, limit: int = 6000) -> dict[str, str]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"text": path.read_text(encoding="utf-8", errors="ignore")[-limit:]}
    stdout = str(data.get("stdout") or "")
    stderr = str(data.get("stderr") or "")
    return {
        "command": str(data.get("command") or ""),
        "cwd": str(data.get("cwd") or ""),
        "stdout": stdout[-limit:],
        "stderr": stderr[-limit:],
    }


def generated_project_dir(work_dir: Path) -> Path:
    return work_dir / "stm32_project"


def apply_project_base(config: ProjectConfig, project_dir: Path) -> list[Path]:
    if _uses_cubemx_project_base(config):
        return apply_cubemx_project_base(config, project_dir)
    return apply_project_template(config, project_dir)


def apply_cubemx_project_base(config: ProjectConfig, project_dir: Path) -> list[Path]:
    project_base = config.project_base if isinstance(config.project_base, dict) else {}
    source_dir = Path(str(project_base.get("project_root") or project_base.get("path") or ""))
    if not source_dir.is_absolute():
        source_dir = (config.output_dir / source_dir).resolve()
    if not source_dir.exists() or not source_dir.is_dir():
        raise FileNotFoundError(f"CubeMX 工程基座不存在：{source_dir}")
    existing_marker = read_project_template_marker(project_dir)
    if existing_marker and existing_marker.get("model_modified"):
        return []
    if project_dir.exists() and any(project_dir.iterdir()):
        shutil.rmtree(project_dir)
    project_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for source in sorted(source_dir.rglob("*")):
        if not source.is_file() or any(part in {".git", "build", "Debug", "Release", "__pycache__"} for part in source.relative_to(source_dir).parts):
            continue
        relative = source.relative_to(source_dir)
        target = project_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        written.append(target)
    overlay_written, overlay_result = apply_agent_overlay(config.output_dir, project_dir)
    written.extend(overlay_written)
    marker = {
        "source": "cubemx_project",
        "template": "CubeMX 工程基座",
        "target_chip": config.target_chip,
        "target_package": config.target_package,
        "toolchain": project_base.get("toolchain", "unknown"),
        "project_base": project_base,
        "agent_overlay": overlay_result,
        "model_modified": False,
    }
    marker_path = project_dir / TEMPLATE_MARKER
    marker_path.write_text(json.dumps(marker, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    written.append(marker_path)
    return written


def apply_project_template(config: ProjectConfig, project_dir: Path) -> list[Path]:
    template_name = _template_name_for_config(config)
    if not template_name:
        return []
    template_dir = TEMPLATE_ROOT / template_name
    if not template_dir.exists():
        return []
    context = _template_context(config)
    existing_marker = read_project_template_marker(project_dir)
    allow_overwrite = not existing_marker or not existing_marker.get("model_modified")
    written: list[Path] = []
    for source in sorted(template_dir.rglob("*")):
        if not source.is_file():
            continue
        relative = _template_relative_target(source.relative_to(template_dir), context)
        target = project_dir / relative
        text = source.read_text(encoding="utf-8")
        rendered = _render_template_text(text, context)
        if target.exists() and target.read_text(encoding="utf-8", errors="ignore") == rendered:
            continue
        if target.exists() and not allow_overwrite:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rendered, encoding="utf-8")
        if target.suffix == ".sh":
            target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        written.append(target)
    marker = {
        "source": "local_template",
        "template": template_name,
        "target_chip": config.target_chip,
        "target_package": config.target_package,
        "device_define": context["DEVICE_DEFINE"],
        "flash_kb": int(context["FLASH_KB"]),
        "ram_kb": int(context["RAM_KB"]),
        "model_modified": bool(existing_marker.get("model_modified")) if existing_marker else False,
    }
    marker_path = project_dir / TEMPLATE_MARKER
    marker_text = json.dumps(marker, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if not marker_path.exists() or marker_path.read_text(encoding="utf-8", errors="ignore") != marker_text:
        marker_path.write_text(marker_text, encoding="utf-8")
        written.append(marker_path)
    return written


def _template_relative_target(relative: Path, context: dict[str, str]) -> Path:
    if relative.name == "stm32_family_hal_conf.h.tmpl":
        relative = relative.with_name(context["HAL_CONF_FILE"])
    rendered = Path(_render_template_text(relative.as_posix(), context))
    if rendered.is_absolute() or ".." in rendered.parts:
        raise ValueError(f"模板目标路径不安全: {relative}")
    return rendered


def project_template_name(config: ProjectConfig) -> str:
    if _uses_cubemx_project_base(config):
        return "cubemx_project"
    return _template_name_for_config(config)


def _project_base_type(config: ProjectConfig) -> str:
    project_base = config.project_base if isinstance(config.project_base, dict) else {}
    return str(project_base.get("type") or "template")


def _uses_cubemx_project_base(config: ProjectConfig) -> bool:
    project_base = config.project_base if isinstance(config.project_base, dict) else {}
    return str(project_base.get("type") or "") == "cubemx_project" and bool(project_base.get("project_root") or project_base.get("path"))


def read_project_template_marker(project_dir: Path) -> dict[str, Any]:
    marker_path = project_dir / TEMPLATE_MARKER
    if not marker_path.exists():
        return {}
    try:
        return json.loads(marker_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def is_template_only_project(project_dir: Path) -> bool:
    marker = read_project_template_marker(project_dir)
    return marker.get("source") in {"local_template", "cubemx_project"} and not marker.get("model_modified")


def mark_project_template_modified(project_dir: Path, *, round_index: int, files: list[Path]) -> None:
    marker = read_project_template_marker(project_dir)
    if not marker:
        return
    marker["model_modified"] = True
    marker["modified_round"] = round_index
    marker["modified_files"] = [
        str(path.relative_to(project_dir)) if path.is_relative_to(project_dir) else str(path)
        for path in files[:80]
    ]
    marker_path = project_dir / TEMPLATE_MARKER
    marker_path.write_text(json.dumps(marker, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _template_name_for_config(config: ProjectConfig) -> str:
    if "st" not in config.target_vendor.lower():
        return ""
    family = _resolved_stm32_family(config)
    template_name = {
        "F1": "f1_gcc_make",
        "F4": "f4_gcc_make",
        "G0": "g0_gcc_make",
        "H7": "h7_gcc_make",
        "L4": "l4_gcc_make",
    }.get(family, "")
    if template_name:
        return template_name
    return "generic_gcc_make" if family else ""


def _template_context(config: ProjectConfig) -> dict[str, str]:
    resolved = _resolved_stm32_chip(config)
    chip = resolved.get("chip")
    family = resolved.get("family") or _resolved_stm32_family(config) or "F1"
    device_define = str(resolved.get("define_symbol") or _fallback_stm32_define(config.target_chip, family))
    family_token = f"STM32{family}xx"
    family_token_lower = family_token.lower()
    memory = _stm32_memory_layout(config.target_chip, family, str(resolved.get("linker_path") or ""))
    startup_src = _startup_source_for_template(config, str(resolved.get("startup_path") or ""), family_token)
    flash_command = config.flash_recipe or 'echo "未配置烧录命令"'
    reset_command = config.reset_recipe or f'openocd -f interface/stlink.cfg -f target/{_openocd_target_for_family(family)} -c "init; reset run; shutdown"'
    verify_command = config.verify_recipe or "./scripts/smoke_verify.sh /dev/ttyUSB0 115200"
    return {
        "PROJECT_NAME": _make_identifier(config.project_name),
        "TARGET_CHIP": config.target_chip,
        "TARGET_PACKAGE": config.target_package,
        "DEVICE_DEFINE": device_define,
        "FAMILY": family,
        "CMSIS_DEVICE_DIR": family_token,
        "FAMILY_TOKEN": family_token,
        "FAMILY_TOKEN_LOWER": family_token_lower,
        "HAL_DRIVER_DIR": f"STM32{family}xx_HAL_Driver",
        "HAL_HEADER": f"{family_token_lower}_hal.h",
        "HAL_CONF_FILE": f"{family_token_lower}_hal_conf.h",
        "SYSTEM_SOURCE": f"$(SDK_BASE)/Drivers/CMSIS/Device/ST/{family_token}/Source/Templates/system_stm32{family.lower()}xx.c",
        "STARTUP_SOURCE": startup_src,
        "LD_SCRIPT": "Linker/memory.ld",
        "CPU_FLAGS": _cpu_flags_for_family(family),
        "FLASH_ORIGIN": memory["flash_origin"],
        "RAM_ORIGIN": memory["ram_origin"],
        "FLASH_KB": str(memory["flash_kb"]),
        "RAM_KB": str(memory["ram_kb"]),
        "FLASH_COMMAND": flash_command,
        "RESET_COMMAND": reset_command,
        "VERIFY_COMMAND": verify_command,
        "OPENOCD_TARGET": _openocd_target_for_family(family),
        "TEMPLATE_NAME": _template_name_for_config(config),
        "TEMPLATE_RULE": "本地模板基座已创建；模型只应增量修改项目特有文件。",
    }


def _render_template_text(text: str, context: dict[str, str]) -> str:
    rendered = text
    for key, value in context.items():
        rendered = rendered.replace("{{" + key + "}}", value)
    return rendered


def _resolved_stm32_chip(config: ProjectConfig) -> dict[str, str]:
    try:
        from .st_catalog import build_st_catalog, load_st_catalog, resolve_st_chip

        catalog = load_st_catalog(config.st_catalog_path) if config.st_catalog_path.exists() else build_st_catalog()
        chip = resolve_st_chip(config.target_chip, catalog).chip
        return {
            "family": chip.family,
            "define_symbol": chip.define_symbol,
            "startup_path": chip.startup_path or "",
            "linker_path": chip.linker_path or "",
            "chip_id": chip.chip_id,
        }
    except Exception:
        return {}


def _resolved_stm32_family(config: ProjectConfig) -> str:
    resolved = _resolved_stm32_chip(config)
    if resolved.get("family"):
        return str(resolved["family"])
    match = re.match(r"^STM32([A-Z]+[0-9]?)", config.target_chip.upper())
    return match.group(1) if match else ""


def _startup_source_for_template(config: ProjectConfig, startup_path: str, family_token: str) -> str:
    source = Path(startup_path) if startup_path else None
    sdk_path = config.sdk_path.resolve()
    if source and source.exists():
        try:
            return "$(SDK_BASE)/" + source.resolve().relative_to(sdk_path).as_posix()
        except ValueError:
            pass
    chip_hint = re.sub(r"[^a-z0-9]", "", config.target_chip.lower())
    chip_hint = re.sub(r"[a-z][0-9x]$", "", chip_hint)
    return (
        "$(firstword $(wildcard "
        f"$(SDK_BASE)/Drivers/CMSIS/Device/ST/{family_token}/Source/Templates/gcc/startup_{chip_hint}*.s"
        "))"
    )


def _fallback_stm32_define(target_chip: str, family: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9]", "", target_chip).upper()
    if family == "F1" and normalized.startswith("STM32F103"):
        memory_code = _stm32_memory_code(normalized)
        density = "B" if memory_code in {"8", "B"} else memory_code or "B"
        return f"STM32F103x{density}"
    orderable = re.match(r"^(STM32[A-Z][0-9]{3})([A-Z])([0-9A-Z])([A-Z])([0-9X])$", normalized)
    if orderable:
        line = orderable.group(1)
        memory_code = orderable.group(3)
        if family in {"F0", "F2", "F3", "F4"}:
            return f"{line}x{memory_code}"
        if family in {"G0", "G4", "H7", "L0", "L1", "L4", "L5", "U5", "WB"}:
            return f"{line}xx"
    return normalized


def _stm32_memory_layout(target_chip: str, family: str, linker_path: str = "") -> dict[str, int | str]:
    flash_kb, ram_kb = _stm32_memory_sizes_kb(target_chip, family)
    layout: dict[str, int | str] = {
        "flash_origin": "0x08000000",
        "ram_origin": "0x20000000",
        "flash_kb": flash_kb,
        "ram_kb": ram_kb,
    }
    path = Path(linker_path) if linker_path else None
    if not path or not path.exists():
        return layout
    text = path.read_text(encoding="utf-8", errors="ignore")
    flash = _parse_linker_memory_region(text, ("FLASH", "ROM"))
    ram = _parse_linker_memory_region(text, ("RAM", "DTCMRAM", "RAM_D1", "SRAM", "SRAM1", "RAM_D2", "RAM_D3", "SRAM2"))
    if flash:
        layout["flash_origin"] = flash["origin"]
        layout["flash_kb"] = flash["length_kb"]
    if ram:
        layout["ram_origin"] = ram["origin"]
        layout["ram_kb"] = ram["length_kb"]
    return layout


def _parse_linker_memory_region(text: str, preferred_names: tuple[str, ...]) -> dict[str, int | str] | None:
    name_rank = {name.upper(): index for index, name in enumerate(preferred_names)}
    regions: list[tuple[int, dict[str, int | str]]] = []
    pattern = re.compile(
        r"^\s*([A-Za-z0-9_]+)\s*\([^)]*\)\s*:\s*ORIGIN\s*=\s*(0x[0-9A-Fa-f]+|\d+)\s*,\s*LENGTH\s*=\s*(\d+)\s*([KkMm]?)",
        flags=re.MULTILINE,
    )
    for match in pattern.finditer(text):
        name = match.group(1).upper()
        if name not in name_rank:
            continue
        regions.append(
            (
                name_rank[name],
                {
                    "origin": match.group(2),
                    "length_kb": _memory_length_to_kb(int(match.group(3)), match.group(4)),
                },
            )
        )
    if not regions:
        return None
    regions.sort(key=lambda item: item[0])
    return regions[0][1]


def _memory_length_to_kb(value: int, unit: str) -> int:
    unit = unit.upper()
    if unit == "M":
        return value * 1024
    return value


def _stm32_memory_sizes_kb(target_chip: str, family: str) -> tuple[int, int]:
    memory_code = _stm32_memory_code(target_chip)
    flash_kb = STM32_FLASH_KB_BY_CODE.get(memory_code, 64)
    if family == "F1":
        ram_kb = STM32F1_RAM_KB_BY_FLASH_CODE.get(memory_code, 20)
    elif family == "F4":
        ram_kb = 64 if flash_kb <= 256 else 128
    elif family == "G0":
        ram_kb = 32 if flash_kb <= 128 else 36
    elif family == "H7":
        ram_kb = 128
    elif family == "L4":
        ram_kb = 96 if flash_kb <= 512 else 128
    else:
        ram_kb = 20
    return flash_kb, ram_kb


def _stm32_memory_code(target_chip: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9]", "", target_chip).upper()
    if len(normalized) >= 2 and re.search(r"[A-Z][0-9X]$", normalized):
        normalized = normalized[:-2]
    return normalized[-1:] if normalized else ""


def _make_identifier(value: str) -> str:
    identifier = re.sub(r"[^A-Za-z0-9_]+", "_", value.strip())
    identifier = identifier.strip("_")
    return identifier or "stm32_app"


def _cpu_flags_for_family(family: str) -> str:
    mapping = {
        "F0": "-mcpu=cortex-m0 -mthumb",
        "G0": "-mcpu=cortex-m0plus -mthumb",
        "L0": "-mcpu=cortex-m0plus -mthumb",
        "F1": "-mcpu=cortex-m3 -mthumb",
        "L1": "-mcpu=cortex-m3 -mthumb",
        "F3": "-mcpu=cortex-m4 -mthumb",
        "F4": "-mcpu=cortex-m4 -mthumb",
        "G4": "-mcpu=cortex-m4 -mthumb",
        "L4": "-mcpu=cortex-m4 -mthumb",
        "L5": "-mcpu=cortex-m33 -mthumb",
        "U5": "-mcpu=cortex-m33 -mthumb",
        "F7": "-mcpu=cortex-m7 -mthumb",
        "H7": "-mcpu=cortex-m7 -mthumb",
    }
    return mapping.get(family.upper(), "-mcpu=cortex-m3 -mthumb")


def _openocd_target_for_family(family: str) -> str:
    mapping = {
        "F0": "stm32f0x",
        "F1": "stm32f1x",
        "F2": "stm32f2x",
        "F3": "stm32f3x",
        "F4": "stm32f4x",
        "F7": "stm32f7x",
        "G0": "stm32g0x",
        "G4": "stm32g4x",
        "H7": "stm32h7x",
        "L0": "stm32l0",
        "L1": "stm32l1",
        "L4": "stm32l4x",
        "L5": "stm32l5x",
        "U5": "stm32u5x",
        "WB": "stm32wbx",
    }
    return mapping.get(family.upper(), "stm32f1x")


def materialize_stm32_sdk(config: ProjectConfig, project_dir: Path) -> list[Path]:
    if "st" not in config.target_vendor.lower():
        return []
    sdk_path = config.sdk_path.resolve()
    if not sdk_path.exists() or not sdk_path.is_dir():
        return []

    target_root = project_dir / "ThirdParty" / "STM32Cube"
    family_token = _stm32_family_token(sdk_path)
    written: list[Path] = []

    copy_dirs = [
        sdk_path / "Drivers" / "CMSIS" / "Include",
        sdk_path / "Drivers" / "CMSIS" / "Device" / "ST" / family_token / "Include",
        sdk_path / "Drivers" / "STM32F1xx_HAL_Driver" / "Inc",
    ]
    hal_driver = _first_existing(sdk_path.glob("Drivers/STM32*xx_HAL_Driver"))
    if hal_driver:
        copy_dirs[-1] = hal_driver / "Inc"
        written.extend(_copy_hal_sources(hal_driver, sdk_path, target_root))

    for source_dir in copy_dirs:
        if source_dir.exists():
            written.extend(_copy_tree(source_dir, target_root / source_dir.relative_to(sdk_path)))

    device_root = sdk_path / "Drivers" / "CMSIS" / "Device" / "ST" / family_token
    written.extend(_copy_first_matching(device_root / "Source" / "Templates", "system_*.c", sdk_path, target_root))
    written.extend(_copy_startup_and_linker(config, sdk_path, target_root, project_dir))
    manifest = {
        "sdk_source": str(sdk_path),
        "sdk_local_root": "ThirdParty/STM32Cube",
        "family": family_token,
        "rule": "厂商 HAL/CMSIS 文件来自本地 STM32Cube SDK。DeepSeek 只能生成项目特有文件，不应改写厂商 SDK 文件。",
    }
    manifest_path = project_dir / "SDK_COPY_MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    written.append(manifest_path)
    return written


def _stm32_family_token(sdk_path: Path) -> str:
    family = sdk_path.name.removeprefix("STM32Cube").upper()
    if re.fullmatch(r"[A-Z]\d[A-Z]?", family):
        return f"STM32{family}xx"
    cmsis = _first_existing(sdk_path.glob("Drivers/CMSIS/Device/ST/STM32*xx"))
    return cmsis.name if cmsis else "STM32F1xx"


def _copy_tree(source_dir: Path, target_dir: Path) -> list[Path]:
    written: list[Path] = []
    for source in sorted(source_dir.rglob("*")):
        if not source.is_file():
            continue
        target = target_dir / source.relative_to(source_dir)
        if _copy_if_changed(source, target):
            written.append(target)
    return written


def _copy_hal_sources(hal_driver: Path, sdk_path: Path, target_root: Path) -> list[Path]:
    src_dir = hal_driver / "Src"
    if not src_dir.exists():
        return []
    written: list[Path] = []
    for source in sorted(src_dir.glob("stm32*hal*.c")):
        target = target_root / source.relative_to(sdk_path)
        if _copy_if_changed(source, target):
            written.append(target)
    return written


def _copy_first_matching(root: Path, pattern: str, sdk_path: Path, target_root: Path) -> list[Path]:
    if not root.exists():
        return []
    source = _first_existing(root.rglob(pattern))
    if not source:
        return []
    target = target_root / source.relative_to(sdk_path)
    return [target] if _copy_if_changed(source, target) else []


def _copy_startup_and_linker(config: ProjectConfig, sdk_path: Path, target_root: Path, project_dir: Path) -> list[Path]:
    sources: list[Path] = []
    try:
        from .st_catalog import build_st_catalog, load_st_catalog, resolve_st_chip

        catalog = load_st_catalog(config.st_catalog_path) if config.st_catalog_path.exists() else build_st_catalog()
        chip = resolve_st_chip(config.target_chip, catalog).chip
        if chip.startup_path:
            sources.append(Path(chip.startup_path))
        if chip.linker_path:
            sources.append(Path(chip.linker_path))
    except Exception:
        sources.extend(sorted(sdk_path.rglob("startup_stm32*.s"))[:1])
        sources.extend(sorted(sdk_path.rglob("*FLASH.ld"))[:1])

    written: list[Path] = []
    for source in sources:
        if not source.exists():
            continue
        if _within_path(source.resolve(), sdk_path):
            target = target_root / source.resolve().relative_to(sdk_path)
            if _copy_if_changed(source, target):
                written.append(target)
        if source.suffix == ".ld":
            linker_target = project_dir / "Linker" / source.name
            if _copy_if_changed(source, linker_target):
                written.append(linker_target)
    return written


def _copy_if_changed(source: Path, target: Path) -> bool:
    data = source.read_bytes()
    if target.exists() and target.read_bytes() == data:
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    shutil.copystat(source, target, follow_symlinks=True)
    return True


def _first_existing(paths) -> Path | None:
    for path in paths:
        if path.exists():
            return path
    return None


def _within_path(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def parse_and_write_file_blocks(
    text: str,
    project_dir: Path,
    on_write: Callable[[dict[str, Any]], None] | None = None,
) -> list[Path]:
    written: list[Path] = []
    for match in FILE_BLOCK_RE.finditer(text):
        raw_path = match.group(1).strip()
        if raw_path.startswith("path="):
            raw_path = raw_path[5:].strip()
        relative = _safe_relative_path(raw_path)
        content = match.group(2)
        target = project_dir / relative
        existed = target.exists()
        old_text = target.read_text(encoding="utf-8", errors="ignore") if existed else ""
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        written.append(target)
        if on_write:
            on_write(
                {
                    "path": relative.as_posix(),
                    "mode": "full_file_replace" if existed else "full_file_create",
                    "old_bytes": len(old_text.encode("utf-8")),
                    "new_bytes": len(content.encode("utf-8")),
                }
            )
    return written


def _write_mode_counts(records: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for record in records:
        mode = str(record.get("mode") or "unknown")
        counts[mode] = counts.get(mode, 0) + 1
    return counts


def _append_write_records(
    work_dir: Path,
    *,
    round_index: int,
    phase: str,
    batch: str | None,
    records: list[dict[str, Any]],
) -> None:
    if not records:
        return
    path = model_write_events_path(work_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "round": round_index,
        "phase": phase,
        "batch": batch,
        "write_modes": _write_mode_counts(records),
        "records": records,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")


def _append_module_debug_event(work_dir: Path, milestone: str | None, payload: dict[str, Any]) -> None:
    if not milestone:
        return
    safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", milestone).strip("_") or "unknown"
    path = work_dir / "module_debug" / safe_name / "events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    event = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **payload}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")


def _verify_module_milestone(
    config: ProjectConfig,
    work_dir: Path,
    project_dir: Path,
    round_index: int,
    batch: GenerationBatch,
    batch_index: int,
    on_event: Callable[[str, dict[str, Any]], None] | None,
) -> ModuleVerification:
    post_written = postprocess_generated_project(project_dir)
    if post_written and on_event:
        on_event(
            "module_postprocess_done",
            {
                "round": round_index,
                "batch": batch.name,
                "batch_index": batch_index,
                "files": [
                    str(path.relative_to(project_dir)) if path.is_relative_to(project_dir) else str(path)
                    for path in post_written[:80]
                ],
            },
        )

    build_report = run_make_target(
        "module_build",
        config.make_build,
        project_dir,
        work_dir / "module_debug" / batch.name / "build_report.json",
    )
    _emit_module_report_event(on_event, "module_build_done", round_index, batch, batch_index, build_report.path)
    if build_report.status != "passed":
        _write_module_verdict(work_dir, batch, "failed", {"failed_step": "build", "report": str(build_report.path)})
        return ModuleVerification(False, "build", (build_report.path,))

    quality_report = run_static_quality_gate(
        project_dir,
        work_dir / "module_debug" / batch.name / "static_quality_report.json",
    )
    if on_event:
        on_event(
            "static_quality_done",
            {
                "round": round_index,
                "batch": batch.name,
                "status": quality_report.status,
                "findings": quality_report.findings,
                "report": str(quality_report.path),
                "excerpt": _tool_report_excerpt(quality_report.path),
            },
        )
    if quality_report.status != "passed":
        _write_module_verdict(work_dir, batch, "failed", {"failed_step": "static_quality", "report": str(quality_report.path)})
        return ModuleVerification(False, "static_quality", (quality_report.path, build_report.path))

    passed_reports: list[Path] = [build_report.path, quality_report.path]
    if batch.requires_runtime_probe:
        flash_report = run_make_target(
            "module_flash",
            config.make_flash,
            project_dir,
            work_dir / "module_debug" / batch.name / "flash_report.json",
        )
        passed_reports.append(flash_report.path)
        _emit_module_report_event(on_event, "module_flash_done", round_index, batch, batch_index, flash_report.path)
        if flash_report.status != "passed":
            _write_module_verdict(work_dir, batch, "failed", {"failed_step": "flash", "report": str(flash_report.path)})
            return ModuleVerification(False, "flash", (flash_report.path, quality_report.path, build_report.path))

        serial_report = capture_serial_debug(
            config.serial_debug,
            project_dir,
            work_dir / "module_debug" / batch.name / "serial_debug_report.json",
        )
        passed_reports.append(serial_report.path)
        if on_event:
            on_event(
                "serial_debug_done",
                {
                    "round": round_index,
                    "batch": batch.name,
                    "status": serial_report.status,
                    "port": serial_report.port,
                    "bytes": serial_report.bytes_read,
                    "report": str(serial_report.path),
                    "excerpt": _tool_report_excerpt(serial_report.path),
                },
            )
        log_gate = run_runtime_log_gate(
            serial_report.path,
            work_dir / "module_debug" / batch.name / "runtime_log_gate_report.json",
            required_events=batch.required_logs or ("[BOOT]", "[INIT]"),
        )
        passed_reports.append(log_gate.path)
        if on_event:
            on_event(
                "runtime_log_gate_done",
                {
                    "round": round_index,
                    "batch": batch.name,
                    "status": log_gate.status,
                    "missing": list(log_gate.missing),
                    "forbidden": list(log_gate.forbidden),
                    "report": str(log_gate.path),
                    "excerpt": _tool_report_excerpt(log_gate.path),
                },
            )
        if log_gate.status != "passed":
            _write_module_verdict(
                work_dir,
                batch,
                "failed",
                {
                    "failed_step": "runtime_log_gate",
                    "serial_report": str(serial_report.path),
                    "report": str(log_gate.path),
                    "missing": list(log_gate.missing),
                    "forbidden": list(log_gate.forbidden),
                },
            )
            return ModuleVerification(
                False,
                "runtime_log_gate",
                (log_gate.path, serial_report.path, flash_report.path, quality_report.path, build_report.path),
                {"missing": list(log_gate.missing), "forbidden": list(log_gate.forbidden)},
            )

    _write_module_verdict(work_dir, batch, "passed", {"required_logs": list(batch.required_logs)})
    return ModuleVerification(True, reports=tuple(passed_reports))


def _emit_module_report_event(
    on_event: Callable[[str, dict[str, Any]], None] | None,
    event: str,
    round_index: int,
    batch: GenerationBatch,
    batch_index: int,
    report_path: Path,
) -> None:
    if not on_event:
        return
    data = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    on_event(
        event,
        {
            "round": round_index,
            "batch": batch.name,
            "batch_index": batch_index,
            "status": data.get("status"),
            "report": str(report_path),
            "excerpt": _tool_report_excerpt(report_path),
        },
    )


def _write_module_verdict(work_dir: Path, batch: GenerationBatch, status: str, extra: dict[str, Any]) -> None:
    path = work_dir / "module_debug" / batch.name / "verdict.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    verdict = {
        "module": batch.name,
        "title": batch.title,
        "status": status,
        "required_logs": list(batch.required_logs),
        "requires_runtime_probe": batch.requires_runtime_probe,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        **extra,
    }
    path.write_text(json.dumps(verdict, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_module_repair_context(
    work_dir: Path,
    project_dir: Path,
    batch: GenerationBatch,
    round_index: int,
    batch_index: int,
    attempt: int,
    verification: ModuleVerification,
    response_text: str,
) -> Path:
    reports: list[dict[str, Any]] = []
    for path in verification.reports:
        if not path.exists():
            continue
        try:
            reports.append(_compact_report_payload(json.loads(path.read_text(encoding="utf-8"))))
        except json.JSONDecodeError:
            reports.append({"path": str(path), "text": path.read_text(encoding="utf-8", errors="ignore")[-8000:]})
    context = {
        "module": batch.name,
        "title": batch.title,
        "round": round_index,
        "batch_index": batch_index,
        "attempt": attempt,
        "status": "module_not_complete",
        "failed_step": verification.failed_step,
        "details": verification.details or {},
        "target_files": list(batch.file_targets),
        "required_logs": list(batch.required_logs),
        "requires_runtime_probe": batch.requires_runtime_probe,
        "reports": reports,
        "previous_model_response_tail": response_text[-6000:],
        "current_focus_snapshot": _module_focus_snapshot(project_dir, batch, 28_000),
        "instruction": (
            "当前模块还没有完成，不能输出“下一步建议”后结束。"
            "必须继续读取相关文件并调用 apply_patch 补齐真实代码；"
            "修复后调用 build_project，若本模块要求上板日志，还必须配合串口日志验收。"
        ),
    }
    path = work_dir / "module_debug" / batch.name / f"repair_context_attempt_{attempt + 1}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(context, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _compact_report_payload(report: dict[str, Any]) -> dict[str, Any]:
    compact = dict(report)
    for key in ("stdout", "stderr"):
        if key in compact:
            compact[key] = str(compact.get(key) or "")[-8000:]
    if isinstance(compact.get("findings"), list):
        compact["findings"] = compact["findings"][:30]
    if isinstance(compact.get("reports"), list):
        compact["reports"] = [_compact_report_payload(item) if isinstance(item, dict) else item for item in compact["reports"][:8]]
    return compact


def _module_focus_snapshot(project_dir: Path, batch: GenerationBatch, limit: int) -> str:
    chunks: list[str] = []
    remaining = limit
    for target in batch.file_targets:
        if remaining <= 0:
            break
        try:
            relative = _safe_project_relative_path(target, allow_vendor=False)
        except ValueError:
            continue
        path = project_dir / relative
        if not path.exists() or not path.is_file():
            chunks.append(f"\n--- {relative.as_posix()} ---\n<文件不存在>\n")
            remaining -= len(chunks[-1])
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        chunk = f"\n--- {relative.as_posix()} ---\n{text[:max(0, remaining)]}\n"
        chunks.append(chunk)
        remaining -= len(chunk)
    return _limit_text("".join(chunks).strip(), limit, "模块相关文件快照")


def postprocess_generated_project(project_dir: Path) -> list[Path]:
    written: list[Path] = []
    written.extend(_ensure_hal_conf(project_dir))
    written.extend(_ensure_linker_script(project_dir))
    written.extend(_ensure_syscalls(project_dir))
    written.extend(_patch_makefile(project_dir))
    written.extend(_ensure_project_git_files(project_dir))
    return written


def _deepseek_plan_payload(
    config: ProjectConfig,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
) -> dict[str, Any]:
    user_content = f"""
项目：{config.project_name}
目标芯片：{config.target_chip}
目标封装：{config.target_package}
本地工程目录：{project_dir}

硬件知识：
{_read_limited(hardware_knowledge_path, 45_000)}

引脚映射：
{_read_limited(pin_map_path, 24_000)}

SDK 清单：
{_read_limited(sdk_manifest_path, 12_000)}

相关 SDK API 子集：
{_build_relevant_sdk_context(pin_map_path, sdk_api_index_path)}

平台开发指南：
{_platform_development_guide_context(config, 24_000)}

项目需求和模块资料：
{_module_docs_context(config.module_docs)}

当前模板工程快照：
{_project_snapshot(project_dir, 36_000)}

{_debug_logging_contract(config)}

请先输出一个简洁、可审查的中文工程生成计划，不要输出任何 file block，不要输出完整代码。
计划必须包含：
1. 要实现的功能拆分；
2. 需要修改或新增的项目文件列表；
3. 每个文件的职责；
4. 硬件事实核对：芯片、关键引脚、外设、有效电平、串口/通信接口；
5. 构建注意事项，例如 Makefile 是否需要加入新增 Src/*.c；
6. 串口调试策略：如果硬件存在调试串口，说明使用哪个 USART、波特率和最小运行日志；
7. 风险点和待确认点。

后续系统会按文件批次让你逐步生成代码，因此本轮只做计划。
要求：
- 只输出最终计划，不展开推理过程。
- 总长度控制在 80 行以内。
- 如果资料不足，明确写“未知/待确认”，不要编造。
""".strip()
    return _deepseek_payload_from_user_content(
        config,
        user_content,
        max_tokens=config.models.deepseek_max_tokens,
        thinking_enabled=False,
        system_suffix="本轮只产出短计划，禁止输出长篇推理。计划会在下一轮由 thinking 模式专门审查。",
    )


def _deepseek_plan_review_payload(
    config: ProjectConfig,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    plan_text: str,
) -> dict[str, Any]:
    user_content = f"""
项目：{config.project_name}
目标芯片：{config.target_chip}
目标封装：{config.target_package}
本地工程目录：{project_dir}

待审查的工程生成计划：
{_limit_text(plan_text, 12_000, "待审查计划")}

硬件知识：
{_read_limited(hardware_knowledge_path, 45_000)}

引脚映射：
{_read_limited(pin_map_path, 24_000)}

SDK 清单：
{_read_limited(sdk_manifest_path, 12_000)}

相关 SDK API 子集：
{_build_relevant_sdk_context(pin_map_path, sdk_api_index_path)}

平台开发指南：
{_platform_development_guide_context(config, 24_000)}

项目需求和模块资料：
{_module_docs_context(config.module_docs)}

当前模板工程快照：
{_project_snapshot(project_dir, 36_000)}

{_debug_logging_contract(config)}

请审查上面的计划是否可以作为后续分批代码生成契约。
只输出中文审查结论，不输出代码，不输出 file block。
必须包含：
1. 结论：通过 / 需要修正；
2. 硬件事实冲突或遗漏；
3. 文件拆分和接口边界问题；
4. 构建风险；
5. 串口调试/运行验证风险；
6. 给后续代码批次必须遵守的修正清单。

要求：重点挑错，控制在 120 行以内。没有问题也要明确写“未发现阻塞问题”。
""".strip()
    return _deepseek_payload_from_user_content(
        config,
        user_content,
        max_tokens=config.models.deepseek_max_tokens,
        thinking_enabled=True,
    )


def _deepseek_batch_payload(
    config: ProjectConfig,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    plan_text: str,
    batch: GenerationBatch,
    batch_index: int,
    batch_total: int,
) -> dict[str, Any]:
    targets = "\n".join(f"- {target}" for target in batch.file_targets)
    shared_context = f"""
项目：{config.project_name}
目标芯片：{config.target_chip}
目标封装：{config.target_package}
本地工程目录：{project_dir}

工程生成计划和审查结论：
{_limit_text(plan_text, 24_000, "工程生成计划和审查结论")}

硬件知识：
{_read_limited(hardware_knowledge_path, 45_000)}

引脚映射：
{_read_limited(pin_map_path, 24_000)}

相关 SDK API 子集：
{_build_relevant_sdk_context(pin_map_path, sdk_api_index_path)}

平台开发指南：
{_platform_development_guide_context(config, 24_000)}

项目需求和模块资料：
{_module_docs_context(config.module_docs)}

{_debug_logging_contract(config)}
""".strip()
    batch_task = f"""
本轮是模块里程碑生成的第 {batch_index}/{batch_total} 个模块：{batch.title}
本模块目标文件范围：
{targets}

本模块任务说明：
{batch.instruction}

本模块串口验收日志：
{_milestone_log_contract(batch)}

当前工程快照（只作初始参考；如需精确内容必须调用 read_file/search_code）：
{_project_snapshot(project_dir, 24_000)}

你可以调用本地工具：project_tree、read_file、search_code、search_docs、apply_patch、build_project、board_status、serial_capture。
本轮请像人类工程师一样小步工作：
1. 先用 project_tree/read_file/search_code 查看当前相关文件，不要声称“无法查看代码”；
2. 只用 apply_patch 对本模块目标范围做小 patch，优先改少量行，不要整文件重写；
3. 做完一个有意义的小改动后，必要时调用 build_project 查看编译结果；
4. 如果本模块需要上板调试，必须让固件通过 debug 串口输出上面的验收日志；烧录运行后可调用 serial_capture 查看真实输出；
5. 如果 build_project 或串口日志失败，根据错误继续小 patch 修复；
6. 只有本模块真实代码已写完且本地验证通过后，才能用中文总结本模块完成情况。

硬性要求：
- 不要输出不属于本模块范围的无关文件。
- 如果本模块不需要修改任何文件，可以只用中文简短说明。
- 不要改写 ThirdParty/STM32Cube 下的厂商文件。
- 只使用 pin_map 和项目需求中给出的引脚分配。
- 必须遵守前文“串口调试代码契约”；如果硬件存在调试串口，相关批次必须生成可编译的调试日志代码或配置。
- 默认不要在最终回答里输出完整文件；真正写文件必须优先调用 apply_patch 工具。
- 只有新建很短的小文件且 patch 工具不适合时，才允许返回 fenced file block 作为兼容兜底。
- 如果新增 Src/*.c，最后的构建批次必须确保 Makefile 把它编译进去。
- 禁止用“未完成/下一步建议/需要后续会话继续”作为本模块结束；如果没有写完，必须继续调用工具小步修复。
""".strip()
    return _deepseek_payload_from_messages(
        config,
        [
            {"role": "user", "content": shared_context},
            {"role": "user", "content": batch_task},
        ],
        max_tokens=config.models.deepseek_max_tokens,
    )


def _deepseek_module_repair_payload(
    config: ProjectConfig,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_api_index_path: Path,
    plan_text: str,
    batch: GenerationBatch,
    batch_index: int,
    batch_total: int,
    repair_context_path: Path | None,
    previous_response: str,
    attempt: int,
    max_attempts: int,
) -> dict[str, Any]:
    targets = "\n".join(f"- {target}" for target in batch.file_targets)
    repair_context = _read_limited(repair_context_path, 32_000) if repair_context_path else "{}"
    user_content = f"""
项目：{config.project_name}
目标芯片：{config.target_chip}
目标封装：{config.target_package}
本地工程目录：{project_dir}

当前处于模块里程碑修复：第 {batch_index}/{batch_total} 个模块《{batch.title}》，修复尝试 {attempt}/{max_attempts}。
本模块还没有达到验收要求，不能进入后续模块，不能输出“后续再做”后结束。

本模块目标文件范围：
{targets}

本模块任务说明：
{batch.instruction}

本模块串口验收日志：
{_milestone_log_contract(batch)}

失败上下文：
{repair_context}

上一轮模型输出尾部：
{_limit_text(previous_response, 8000, "上一轮模型输出")}

工程生成计划和审查结论：
{_limit_text(plan_text, 16_000, "工程生成计划和审查结论")}

硬件知识：
{_read_limited(hardware_knowledge_path, 24_000)}

引脚映射：
{_read_limited(pin_map_path, 18_000)}

相关 SDK API 子集：
{_build_relevant_sdk_context(pin_map_path, sdk_api_index_path)}

当前模块相关文件快照：
{_module_focus_snapshot(project_dir, batch, 28_000)}

请继续像人类工程师一样修复当前模块：
1. 先用 read_file/search_code 查看需要修改的现有代码；
2. 调用 apply_patch 只改当前失败所需的最小代码；
3. 调用 build_project 验证编译；
4. 如果本模块要求上板串口日志，确保代码真实输出要求的日志，必要时调用 serial_capture 查看真实输出；
5. 如果工具返回失败，继续分析并再次小 patch，直到本模块通过。

硬性要求：
- 只能修复当前模块，禁止转去写后续模块。
- 禁止改写 ThirdParty/STM32Cube。
- 禁止输出完整工程或不变完整文件。
- 禁止留下 TODO、空函数、仅 (void)param 的伪实现。
- 禁止把“apply_patch 工具限制/下轮继续/建议后续修改”当作完成；如果 patch 失败，就读文件后生成更小、更合法的 patch。
- 最终回答只能在真实代码已写完并至少 build_project 通过后总结。
""".strip()
    return _deepseek_payload_from_messages(
        config,
        [{"role": "user", "content": user_content}],
        max_tokens=config.models.deepseek_max_tokens,
        thinking_enabled=True,
        system_suffix="当前是模块阻塞修复轮。必须完成当前模块代码和验证，禁止用总结替代实现。",
    )


def _deepseek_payload_from_user_content(
    config: ProjectConfig,
    user_content: str,
    max_tokens: int,
    *,
    thinking_enabled: bool = True,
    system_suffix: str = "",
) -> dict[str, Any]:
    return _deepseek_payload_from_messages(
        config,
        [{"role": "user", "content": user_content}],
        max_tokens=max_tokens,
        thinking_enabled=thinking_enabled,
        system_suffix=system_suffix,
    )


def _deepseek_payload_from_messages(
    config: ProjectConfig,
    messages: list[dict[str, str]],
    max_tokens: int,
    *,
    thinking_enabled: bool = True,
    system_suffix: str = "",
) -> dict[str, Any]:
    system_content = (
        "你是嵌入式固件驱动工程师。默认使用中文思考和回答；"
        "除代码、路径、宏名、寄存器名、JSON 字段名等技术标识符外，所有自然语言必须为中文。"
        f"{CHINESE_VISIBLE_REASONING_RULE}"
        "你正在基于本地 STM32 模板基座按模块里程碑生成工程。"
        "每次只处理当前模块要求的少数文件，具体业务代码由需求文档和用户对话决定，完整构建和运行验证由流水线统一调度。"
        "你可以使用本地工具查看工程文件、搜索代码、检索资料、应用 patch、编译工程、读取串口日志。"
        "必须优先使用 read_file/search_code 获取现有代码，再用 apply_patch 做最小改动；不要谎称无法查看代码。"
        "必须使用已复制到本地的 STM32Cube HAL/CMSIS 文件，绝不要改写厂商 SDK 文件。"
    )
    if system_suffix:
        system_content += system_suffix
    return {
        "model": config.models.deepseek_model,
        "messages": [{"role": "system", "content": system_content}, *messages],
        "thinking": {"type": "enabled" if thinking_enabled else "disabled"},
        "reasoning_effort": config.models.reasoning_effort if thinking_enabled else None,
        "max_tokens": max_tokens,
        "stream": config.models.deepseek_stream,
        "stream_options": {"include_usage": True} if config.models.deepseek_stream else None,
    }


def _plan_contract_text(plan_text: str, review_text: str) -> str:
    return (
        "【工程生成计划】\n"
        f"{_limit_text(plan_text, 12_000, '工程生成计划')}\n\n"
        "【计划审查结论】\n"
        f"{_limit_text(review_text, 12_000, '计划审查结论')}"
    )


def _milestone_log_contract(batch: GenerationBatch) -> str:
    if not batch.required_logs:
        return "（本模块不要求新增上板串口验收日志，但不得破坏已有调试日志。）"
    lines = [f"- 必须出现：{item}" for item in batch.required_logs]
    lines.append("- 禁止出现：[ERROR]、timeout、FAIL，除非最终状态明确进入待修复。")
    lines.append("- 日志必须来自真实模块执行路径，不能只打印假 PASS。")
    return "\n".join(lines)


def _deepseek_payload(
    config: ProjectConfig,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    repair_context_path: Path | None,
    round_index: int,
) -> dict[str, Any]:
    if repair_context_path:
        return _deepseek_repair_payload(
            config,
            project_dir,
            hardware_knowledge_path,
            pin_map_path,
            sdk_api_index_path,
            repair_context_path,
            round_index,
        )

    mode_text = f"""
当前阶段：
- 第 0 轮：本地模板基座已经复制完成，它应当先保持可编译。
- 不要从零重写 Makefile、启动文件、链接脚本、HAL 配置或厂商 SDK 文件。
- 只在用户需求或 pin_map 明确需要时，增量修改 Inc/main.h、Src/main.c、Inc/board_config.h、Src/driver_api.c/.h，或在 Inc/modules/ 与 Src/modules/ 下新增项目特有模块。
- 如果模板已经足够作为第一轮基础工程，可以不返回任何 file block，让系统直接构建模板。

当前模板工程快照：
{_project_snapshot(project_dir, 70_000)}
""".strip()
    user_content = f"""
项目：{config.project_name}
目标厂商：{config.target_vendor}
目标芯片：{config.target_chip}
目标封装：{config.target_package}
本地工程目录：{project_dir}
本地 STM32Cube 副本：{project_dir / "ThirdParty" / "STM32Cube"}

硬件知识：
{_read_limited(hardware_knowledge_path, 80_000)}

引脚映射：
{_read_limited(pin_map_path, 30_000)}

SDK 清单：
{_read_limited(sdk_manifest_path, 20_000)}

相关 SDK API 子集：
下面的 SDK 路径相对于 ThirdParty/STM32Cube，用于说明如何 include 或编译已复制的本地厂商文件。
{_build_relevant_sdk_context(pin_map_path, sdk_api_index_path)}

平台开发指南：
{_platform_development_guide_context(config, 24_000)}

项目需求和模块资料。请把这部分视为最主要的产品需求：
{_module_docs_context(config.module_docs)}

Makefile 的 flash 目标中期望使用的烧录命令：
{config.flash_recipe or "echo configure flash.command in project config"}

Makefile 的 verify 目标中期望使用的验证命令：
{config.verify_recipe or "echo configure verify.command in project config"}

{_debug_logging_contract(config)}

{mode_text}

请根据上述需求增量维护这个可独立构建的嵌入式工程。
你可以调用本地工具查看工程文件、搜索代码、检索资料、应用 patch、编译工程、采集真实串口日志。
默认必须先查看相关文件，再用 apply_patch 做最小改动；不要一次性输出完整工程。

Makefile 必须提供 help、clean、all、flash、verify 目标；统一使用 `make all` 作为编译入口，不再要求 `make build` 别名。
build 目标必须能编译生成工程，并且最终达到 0 warning。
必须使用 ThirdParty 下已经复制好的本地厂商 SDK 文件。
不要重新生成或改写厂商 SDK 文件；不要为了风格原因重写模板基座；只修改确实需要变化的项目特有文件，例如应用代码、板级胶水代码和模块驱动。
按小里程碑实现：先保证最小板级基础工程可编译，再把每个用户要求的模块放在清晰的 C API 后面。
代码注释、驱动接口文档、README 和说明性文本都必须使用中文；代码标识符、路径、宏名、寄存器名等技术标识符保持原样。注释要解释外设初始化、状态机、协议解析、错误处理和关键时序，不要写空泛注释。
业务延时、超时和周期任务必须使用定时器 tick、HAL_GetTick 差值或必要的 TIM 状态机实现；除 HAL 内部初始化依赖外，不要在主循环、协议解析、回调和 ISR 中新增阻塞式 HAL_Delay 或忙等延时。
优先实现用户明确要求的应用行为。除非用户需求明确要求，否则不要添加无关外设初始化、演示例程或冒烟测试功能。
只能使用 pin_map 和项目需求中给出的引脚分配，不要套用常见开发板默认引脚。
对于 STM32 HAL 工程，必须包含完整 HAL conf，并避免 Makefile 目标名冲突，例如不要让构建命令目标和构建目录使用同一个目标名。
默认使用中文思考和回答；除代码、路径、宏名、JSON 字段名等必要技术标识符外，所有自然语言必须为中文。
{CHINESE_VISIBLE_REASONING_RULE}
""".strip()
    return {
        "model": config.models.deepseek_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是嵌入式固件驱动工程师。默认使用中文思考和回答；"
                    "除代码、路径、宏名、寄存器名、JSON 字段名等技术标识符外，所有自然语言必须为中文。"
                    f"{CHINESE_VISIBLE_REASONING_RULE}"
                    "请根据原理图知识和 SDK 证据生成可维护的 C/C++ 驱动代码，优先使用官方 HAL、LL 或 SDK API。"
                    "必须使用已复制到本地的厂商 SDK 文件，绝不要改写厂商 SDK 文件。"
                    "只修改与本地 SDK 和本地模板基座不同的项目特有文件。"
                    "你正在增量维护一个本地嵌入式工程：检查当前文件和构建错误，"
                    "优先通过本地工具读取文件并调用 apply_patch 做最小修改。"
                ),
            },
            {"role": "user", "content": user_content},
        ],
        "thinking": {"type": "enabled"},
        "reasoning_effort": config.models.reasoning_effort,
        "max_tokens": config.models.deepseek_max_tokens,
        "stream": config.models.deepseek_stream,
        "stream_options": {"include_usage": True} if config.models.deepseek_stream else None,
    }


def _deepseek_repair_payload(
    config: ProjectConfig,
    project_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_api_index_path: Path,
    repair_context_path: Path,
    round_index: int,
) -> dict[str, Any]:
    user_content = f"""
项目：{config.project_name}
目标芯片：{config.target_chip}
目标封装：{config.target_package}
本地工程目录：{project_dir}

    当前阶段：
    - 第 {round_index} 轮：只做小范围编译/链接/串口运行修复。
    - 目标是修复修复上下文中的第一组阻塞问题，不是重新生成工程。
    - 不要重写无关文件，不要重新输出 README，不要重新输出已经可工作的模块。
    - 先根据修复上下文中的 reports/focus_files/read_strategy 和当前相关文件快照判断问题位置；如果仍不确定或准备修改，再用 read_file/search_code 查看相关代码。
    - 不要输出完整文件；如果只需改 1 个函数、1 个 typedef 或 1 个变量名，就只提交对应小 patch。
    - 如果修复上下文包含 target=serial_debug 的串口捕获报告，请结合串口输出判断固件运行行为。
    - 调试日志能力是工程契约的一部分：不得删除既有 debug_log 或等价实现；缺失时只补齐相关文件。

修复上下文：
{_read_limited(repair_context_path, 24_000)}

当前相关文件快照：
{_repair_project_snapshot(project_dir, repair_context_path, 24_000)}

硬件事实摘要：
{_read_limited(hardware_knowledge_path, 24_000)}

引脚映射摘要：
{_read_limited(pin_map_path, 18_000)}

相关 SDK API 子集：
{_build_relevant_sdk_context(pin_map_path, sdk_api_index_path)}

平台开发指南：
{_platform_development_guide_context(config, 18_000)}

{_debug_logging_contract(config)}

    请按下面方式工作：
    1. 先基于修复上下文、focus_files 和当前相关文件快照判断；
    2. 如果当前快照不足，调用 read_file/search_code 查看相关文件；
    3. 调用 apply_patch 做最小修复；
    4. 调用 build_project 验证编译；如果是运行修复且已经烧录过，可调用 serial_capture 查看真实串口日志；
    5. 最终只用中文输出 3 行以内修复摘要和验证结果。

硬性要求：
- 只能修改和错误直接相关的项目特有文件；严禁改写 ThirdParty/STM32Cube。
- 不要把前一轮工程重新生成一遍。
- 不要输出不变的完整文件。
- 不要为了清理风格重构代码。
- build 必须达到 0 warning，因此可以顺手修复同一文件内的 warning，但不要扩大范围。
- 默认使用中文说明；代码标识符、路径、宏名等技术标识符保持原样。
{CHINESE_VISIBLE_REASONING_RULE}
""".strip()
    return {
        "model": config.models.deepseek_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是嵌入式固件维护工程师，现在处于小范围修复模式。"
                    "你的任务是根据编译/链接/串口报告精确修复现有代码。"
                    "你可以使用本地工具读取代码、搜索代码、应用 patch、编译工程和采集串口日志。"
                    "必须优先使用 apply_patch 做最小修改；严禁重新生成整个工程；严禁输出无关文件。"
                    "默认使用中文思考和回答；技术标识符保持原样。"
                    f"{CHINESE_VISIBLE_REASONING_RULE}"
                ),
            },
            {"role": "user", "content": user_content},
        ],
        "thinking": {"type": "enabled"},
        "reasoning_effort": config.models.reasoning_effort,
        "max_tokens": config.models.deepseek_max_tokens,
        "stream": config.models.deepseek_stream,
        "stream_options": {"include_usage": True} if config.models.deepseek_stream else None,
    }


def _summarize_messages(messages: Any) -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    if not isinstance(messages, list):
        return result
    for message in messages:
        if not isinstance(message, dict):
            continue
        content = str(message.get("content", ""))
        if len(content) > 5000:
            content = content[:5000] + "\n...[窗口显示已截断，不代表实际请求体在这里截断]..."
        result.append({"role": str(message.get("role", "")), "content": content})
    return result


def _summarize_tools(tools: Any) -> list[str]:
    if not isinstance(tools, list):
        return []
    names: list[str] = []
    for tool in tools:
        if not isinstance(tool, dict):
            continue
        function = tool.get("function") or {}
        name = function.get("name")
        if name:
            names.append(str(name))
    return names


def _read_limited(path: Path, limit: int) -> str:
    text = path.read_text(encoding="utf-8", errors="ignore")
    return _limit_text(text, limit, "内容")


def _limit_text(text: str, limit: int, label: str) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n...[{label}已截断]..."


def _module_docs_context(paths: tuple[Path, ...]) -> str:
    if not paths:
        return "（无）"
    sections = []
    remaining = 60_000
    for path in paths:
        if remaining <= 0:
            sections.append("...[模块资料已截断]...")
            break
        text = _read_limited(path, min(20_000, remaining))
        remaining -= len(text)
        sections.append(f"## {path.name}\n{text}")
    return "\n\n".join(sections)


def _project_snapshot(project_dir: Path, limit: int) -> str:
    if not project_dir.exists():
        return "（空工程）"
    allowed_names = {"Makefile"}
    allowed_suffixes = {".c", ".h", ".s", ".S", ".ld", ".mk", ".md", ".sh"}
    sections: list[str] = []
    remaining = limit
    for path in _iter_project_files(project_dir):
        relative = path.relative_to(project_dir)
        if path.name not in allowed_names and path.suffix not in allowed_suffixes:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        header = f"\n```file: {relative}\n"
        footer = "\n```\n"
        budget = remaining - len(header) - len(footer)
        if budget <= 0:
            sections.append("...[工程快照已截断]...")
            break
        if len(text) > budget:
            text = text[:budget] + "\n...[内容已截断]..."
        sections.append(f"{header}{text}{footer}")
        remaining -= len(header) + len(text) + len(footer)
        if remaining <= 0:
            sections.append("...[工程快照已截断]...")
            break
    return "\n".join(sections) if sections else "（空工程）"


def _repair_project_snapshot(project_dir: Path, repair_context_path: Path, limit: int) -> str:
    focus_paths = _repair_focus_paths(project_dir, repair_context_path)
    if not focus_paths:
        return _project_snapshot(project_dir, limit)
    sections: list[str] = []
    remaining = limit
    for relative in focus_paths:
        path = project_dir / relative
        if not path.exists() or not path.is_file():
            sections.append(f"\n```text\n# {relative} 不存在，可能需要新建\n```\n")
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        header = f"\n```file: {relative}\n"
        footer = "\n```\n"
        budget = remaining - len(header) - len(footer)
        if budget <= 0:
            sections.append("...[修复相关文件快照已截断]...")
            break
        if len(text) > budget:
            text = text[:budget] + "\n...[内容已截断]..."
        sections.append(f"{header}{text}{footer}")
        remaining -= len(header) + len(text) + len(footer)
    return "\n".join(sections) if sections else "（无相关文件）"


def _repair_focus_paths(project_dir: Path, repair_context_path: Path) -> list[Path]:
    report_text = _repair_report_text(repair_context_path)
    candidates: set[str] = {"Makefile"}
    for match in re.finditer(r"\b(?:Src|Inc|Linker|scripts|ThirdParty)/[A-Za-z0-9_./+-]+\.(?:c|h|ld|s|S|sh)\b", report_text):
        candidates.add(match.group(0).strip())
    for match in re.finditer(r"\bbuild/(Src/[A-Za-z0-9_./+-]+)\.o\b", report_text):
        candidates.add(match.group(1) + ".c")
    if "没有规则可制作目标" in report_text or "No rule to make target" in report_text:
        candidates.add("Makefile")

    expanded: set[str] = set()
    for item in candidates:
        expanded.add(item)
        path = Path(item)
        if len(path.parts) == 2 and path.parts[0] == "Src" and path.suffix == ".c":
            expanded.add(f"Inc/{path.stem}.h")
        if len(path.parts) == 2 and path.parts[0] == "Inc" and path.suffix == ".h":
            expanded.add(f"Src/{path.stem}.c")
    for stable in ("Inc/main.h", "Src/main.c", "Inc/board_config.h", "Inc/driver_api.h", "Src/driver_api.c"):
        if (project_dir / stable).exists():
            expanded.add(stable)
    ordered = []
    for item in sorted(expanded, key=lambda value: (value != "Makefile", value)):
        rel = Path(item)
        if rel.is_absolute() or ".." in rel.parts:
            continue
        if rel.parts and rel.parts[0] in {"build", ".git"}:
            continue
        ordered.append(rel)
    return ordered[:16]


def _repair_report_text(repair_context_path: Path) -> str:
    try:
        payload = json.loads(repair_context_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return repair_context_path.read_text(encoding="utf-8", errors="ignore")
    chunks: list[str] = []
    for report in payload.get("reports", []):
        if not isinstance(report, dict):
            continue
        for key in ("target", "command", "stdout", "stderr"):
            value = report.get(key)
            if value:
                chunks.append(str(value))
    return "\n".join(chunks)


def _ensure_hal_conf(project_dir: Path) -> list[Path]:
    inc_dir = project_dir / "Inc"
    source_paths = [
        path
        for path in _iter_project_files(project_dir)
        if path.suffix in {".c", ".h"} or path.name == "Makefile"
    ]
    uses_stm32f1_hal = any("stm32f1xx_hal" in path.read_text(encoding="utf-8", errors="ignore") for path in source_paths)
    if not uses_stm32f1_hal:
        return []
    target = inc_dir / "stm32f1xx_hal_conf.h"
    if target.exists() and _hal_conf_is_complete(target):
        return []
    inc_dir.mkdir(parents=True, exist_ok=True)
    target.write_text(_stm32f1_hal_conf(), encoding="utf-8")
    return [target]


def _hal_conf_is_complete(path: Path) -> bool:
    text = path.read_text(encoding="utf-8", errors="ignore")
    required_tokens = (
        "stm32f1xx_hal_def.h",
        "stm32f1xx_hal_rcc.h",
        "stm32f1xx_hal_gpio.h",
        "stm32f1xx_hal_uart.h",
        "HAL_RCC_MODULE_ENABLED",
        "HAL_GPIO_MODULE_ENABLED",
        "HAL_UART_MODULE_ENABLED",
        "USE_HAL_UART_REGISTER_CALLBACKS",
    )
    return all(token in text for token in required_tokens)


def _patch_makefile(project_dir: Path) -> list[Path]:
    makefile = project_dir / "Makefile"
    if not makefile.exists():
        return []
    text = makefile.read_text(encoding="utf-8", errors="ignore")
    patched = text
    patched = _patch_sdk_base_to_local(patched)
    patched = re.sub(r"\|\s*\$\(BUILD_DIR\)(?=\s|$)", "| $(BUILD_DIR)/.dir", patched)
    patched = patched.replace("$(BUILD_DIR):\n\tmkdir -p $@", "$(BUILD_DIR)/.dir:\n\tmkdir -p $(BUILD_DIR)\n\ttouch $@")
    patched = patched.replace("$(BUILD_DIR):\n\t@mkdir -p $@", "$(BUILD_DIR)/.dir:\n\t@mkdir -p $(BUILD_DIR)\n\t@touch $@")
    patched = _patch_link_libraries_after_objects(patched)
    patched = _patch_stm32f1_makefile_sources(project_dir, patched)
    patched = _patch_warning_flags(patched)
    if patched == text:
        return []
    makefile.write_text(patched, encoding="utf-8")
    return [makefile]


def _ensure_linker_script(project_dir: Path) -> list[Path]:
    makefile = project_dir / "Makefile"
    if not makefile.exists():
        return []
    text = makefile.read_text(encoding="utf-8", errors="ignore")
    configured = re.search(r"^LD_SCRIPT\s*=\s*(.+)$", text, flags=re.MULTILINE)
    if configured:
        configured_path = configured.group(1).strip()
        if "$" not in configured_path and (project_dir / configured_path).exists():
            return []
    linker_dir = project_dir / "Linker"
    copied_linker = _first_existing(linker_dir.glob("*FLASH.ld")) if linker_dir.exists() else None
    if copied_linker:
        patched = re.sub(r"^LD_SCRIPT\s*=.*$", f"LD_SCRIPT = Linker/{copied_linker.name}", text, flags=re.MULTILINE)
        if patched != text:
            makefile.write_text(patched, encoding="utf-8")
            return [makefile]
        return []
    if "STM32F103" not in text.upper() and "STM32F103" not in _read_project_text(project_dir).upper():
        return []
    linker = linker_dir / "stm32f103c8.ld"
    linker_dir.mkdir(parents=True, exist_ok=True)
    if not linker.exists():
        linker.write_text(_stm32f103c8_linker_script(), encoding="utf-8")

    patched = re.sub(r"^LD_SCRIPT\s*=.*$", "LD_SCRIPT = Linker/stm32f103c8.ld", text, flags=re.MULTILINE)
    if patched != text:
        makefile.write_text(patched, encoding="utf-8")
        return [linker, makefile]
    return [linker]


def _ensure_syscalls(project_dir: Path) -> list[Path]:
    source_paths = [
        path
        for path in _iter_project_files(project_dir)
        if path.suffix == ".c" or path.name == "Makefile"
    ]
    text = "\n".join(path.read_text(encoding="utf-8", errors="ignore")[:8000] for path in source_paths)
    if "arm-none-eabi" not in text and "stm32f1xx_hal" not in text:
        return []
    target = project_dir / "Src" / "syscalls.c"
    if target.exists():
        return []
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_syscalls_c(), encoding="utf-8")
    return [target]


def _patch_link_libraries_after_objects(text: str) -> str:
    if "LDLIBS" not in text and "-lc" in text:
        text = re.sub(
            r"^(LDFLAGS\s*=.*?)(\s+-Wl,--start-group\s+-lc\s+-lm(?:\s+-lnosys)?\s+-Wl,--end-group)(.*)$",
            r"\1\3\nLDLIBS   = -Wl,--start-group -lc -lm -lnosys -Wl,--end-group",
            text,
            flags=re.MULTILINE,
        )
    text = re.sub(
        r"^(\s*\$\(CC\)\s+\$\(LDFLAGS\)\s+-T\$\(LD_SCRIPT\)\s+-o\s+\$@\s+\$\(OBJS\))(?!\s+\$\(LDLIBS\))\s*$",
        r"\1 $(LDLIBS)",
        text,
        flags=re.MULTILINE,
    )
    return text


def _patch_sdk_base_to_local(text: str) -> str:
    local = "SDK_BASE = ThirdParty/STM32Cube"
    if re.search(r"^SDK_BASE\s*=", text, flags=re.MULTILINE):
        return re.sub(r"^SDK_BASE\s*=.*$", local, text, flags=re.MULTILINE)
    if "STM32Cube" in text or "STM32F1xx_HAL_Driver" in text:
        return local + "\n" + text
    return text


def _patch_stm32f1_makefile_sources(project_dir: Path, text: str) -> str:
    uses_stm32f1 = "stm32f1xx_hal" in text or "STM32CubeF1" in text or "stm32f1xx_hal" in _read_project_text(project_dir)
    if not uses_stm32f1:
        return text
    patched = text
    project_sources = tuple(
        sorted(path.relative_to(project_dir).as_posix() for path in (project_dir / "Src").glob("*.c"))
    )
    if project_sources:
        patched = _append_make_variable_entries(patched, ("PROJECT_SRC", "SRC", "SRCS", "SOURCES", "C_SOURCES"), project_sources)
    if (project_dir / "Src" / "syscalls.c").exists():
        patched = _append_make_variable_entries(patched, ("PROJECT_SRC", "SRC", "SRCS", "SOURCES", "C_SOURCES"), ("Src/syscalls.c",))
    if "SDK_BASE" in patched and ("STM32CubeF1" in patched or "STM32F1xx_HAL_Driver" in patched):
        patched = _append_make_variable_entries(patched, ("HAL_SRC", "SRC", "SRCS", "SOURCES", "C_SOURCES"), STM32F1_HAL_SOURCE_ENTRIES)
    return patched


def _append_make_variable_entries(text: str, variable_names: tuple[str, ...], entries: tuple[str, ...]) -> str:
    missing = [entry for entry in entries if entry not in text]
    if not missing:
        return text
    for variable in variable_names:
        patched = _append_make_variable_block(text, variable, tuple(missing))
        if patched != text:
            return patched
    return text


def _append_make_variable_block(text: str, variable: str, entries: tuple[str, ...]) -> str:
    lines = text.splitlines()
    assign_re = re.compile(rf"^{re.escape(variable)}\s*(?:[:+?]?=)")
    for index, line in enumerate(lines):
        if not assign_re.match(line):
            continue
        end = index
        while end + 1 < len(lines) and lines[end].rstrip().endswith("\\"):
            end += 1
        if not lines[end].rstrip().endswith("\\"):
            lines[end] = lines[end].rstrip() + " \\"
        insert_lines = []
        for entry_index, entry in enumerate(entries):
            suffix = " \\" if entry_index < len(entries) - 1 else ""
            insert_lines.append(f"    {entry}{suffix}")
        lines[end + 1 : end + 1] = insert_lines
        suffix = "\n" if text.endswith("\n") else ""
        return "\n".join(lines) + suffix
    return text


def _patch_warning_flags(text: str) -> str:
    patched = re.sub(r"(?<!no-)-Wundef\b", "-Wno-undef", text)
    if "-Wno-discarded-qualifiers" not in patched:
        patched = patched.replace("-Wno-pointer-sign", "-Wno-pointer-sign -Wno-discarded-qualifiers")
    return patched


def _ensure_project_git_files(project_dir: Path) -> list[Path]:
    written: list[Path] = []
    gitignore = project_dir / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("build/\n*.elf\n*.bin\n*.hex\n*.map\n*.lst\n*.o\n.opencode/\n.embedded_agent_codegen/\n", encoding="utf-8")
        written.append(gitignore)
    else:
        text = gitignore.read_text(encoding="utf-8", errors="ignore")
        additions = [item for item in (".opencode/", ".embedded_agent_codegen/") if item not in text]
        if additions:
            suffix = "" if text.endswith("\n") or not text else "\n"
            gitignore.write_text(text + suffix + "\n".join(additions) + "\n", encoding="utf-8")
            written.append(gitignore)

    script = project_dir / "scripts" / "project_git.sh"
    script.parent.mkdir(parents=True, exist_ok=True)
    content = _project_git_script()
    if not script.exists() or script.read_text(encoding="utf-8", errors="ignore") != content:
        script.write_text(content, encoding="utf-8")
        script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        written.append(script)
    return written


def _project_git_script() -> str:
    return """#!/usr/bin/env sh
set -eu

# 这个脚本只管理当前生成的 STM32 工程仓库。
# 流水线会在构建、烧录、验证等里程碑调用同样的 git 操作。
cd "$(dirname "$0")/.."

cmd="${1:-status}"

ensure_repo() {
    if [ ! -d .git ]; then
        git init
    fi
    git config user.name "embedded-agent"
    git config user.email "embedded-agent@local"
}

case "$cmd" in
    init)
        ensure_repo
        ;;
    commit)
        ensure_repo
        msg="${2:-工程里程碑}"
        git add .
        if git diff --cached --quiet; then
            echo "没有需要提交的改动"
        else
            git commit -m "$msg"
        fi
        ;;
    branch)
        ensure_repo
        branch="${2:?需要分支名}"
        git checkout -B "$branch"
        ;;
    status)
        ensure_repo
        git status --short --branch
        ;;
    log)
        ensure_repo
        git log --oneline --decorate -12
        ;;
    *)
        echo "用法: $0 init|commit <消息>|branch <分支>|status|log" >&2
        exit 2
        ;;
esac
"""


def _read_project_text(project_dir: Path) -> str:
    parts = []
    for path in list(project_dir.glob("*.md")) + list((project_dir / "Inc").glob("*.h")) + list((project_dir / "Src").glob("*.c")):
        parts.append(path.read_text(encoding="utf-8", errors="ignore")[:4000])
    return "\n".join(parts)


def _stm32f1_hal_conf() -> str:
    return """#ifndef __STM32F1xx_HAL_CONF_H
#define __STM32F1xx_HAL_CONF_H

#define HAL_MODULE_ENABLED
#define HAL_ADC_MODULE_ENABLED
#define HAL_CORTEX_MODULE_ENABLED
#define HAL_DMA_MODULE_ENABLED
#define HAL_FLASH_MODULE_ENABLED
#define HAL_GPIO_MODULE_ENABLED
#define HAL_I2C_MODULE_ENABLED
#define HAL_PWR_MODULE_ENABLED
#define HAL_RCC_MODULE_ENABLED
#define HAL_SPI_MODULE_ENABLED
#define HAL_TIM_MODULE_ENABLED
#define HAL_UART_MODULE_ENABLED

#define HSE_VALUE               8000000U
#define HSE_STARTUP_TIMEOUT     100U
#define HSI_VALUE               8000000U
#define LSE_VALUE               32768U
#define LSE_STARTUP_TIMEOUT     5000U
#define LSI_VALUE               40000U
#define VDD_VALUE               3300U
#define TICK_INT_PRIORITY       0U
#define USE_RTOS                0U
#define PREFETCH_ENABLE         1U
#define USE_HAL_ADC_REGISTER_CALLBACKS    0U
#define USE_HAL_I2C_REGISTER_CALLBACKS    0U
#define USE_HAL_SPI_REGISTER_CALLBACKS    0U
#define USE_HAL_TIM_REGISTER_CALLBACKS    0U
#define USE_HAL_UART_REGISTER_CALLBACKS   0U
#define USE_HAL_USART_REGISTER_CALLBACKS  0U
#define USE_SPI_CRC                       1U

#include "stm32f1xx_hal_def.h"

#ifdef HAL_RCC_MODULE_ENABLED
#include "stm32f1xx_hal_rcc.h"
#endif
#ifdef HAL_GPIO_MODULE_ENABLED
#include "stm32f1xx_hal_gpio.h"
#endif
#ifdef HAL_DMA_MODULE_ENABLED
#include "stm32f1xx_hal_dma.h"
#endif
#ifdef HAL_CORTEX_MODULE_ENABLED
#include "stm32f1xx_hal_cortex.h"
#endif
#ifdef HAL_ADC_MODULE_ENABLED
#include "stm32f1xx_hal_adc.h"
#endif
#ifdef HAL_FLASH_MODULE_ENABLED
#include "stm32f1xx_hal_flash.h"
#endif
#ifdef HAL_I2C_MODULE_ENABLED
#include "stm32f1xx_hal_i2c.h"
#endif
#ifdef HAL_PWR_MODULE_ENABLED
#include "stm32f1xx_hal_pwr.h"
#endif
#ifdef HAL_SPI_MODULE_ENABLED
#include "stm32f1xx_hal_spi.h"
#endif
#ifdef HAL_TIM_MODULE_ENABLED
#include "stm32f1xx_hal_tim.h"
#endif
#ifdef HAL_UART_MODULE_ENABLED
#include "stm32f1xx_hal_uart.h"
#endif

#define assert_param(expr) ((void)0U)

#endif
"""


def _stm32f103c8_linker_script() -> str:
    return """ENTRY(Reset_Handler)

_estack = ORIGIN(RAM) + LENGTH(RAM);
_Min_Heap_Size = 0x200;
_Min_Stack_Size = 0x400;

MEMORY
{
  RAM (xrw)  : ORIGIN = 0x20000000, LENGTH = 20K
  FLASH (rx) : ORIGIN = 0x08000000, LENGTH = 64K
}

SECTIONS
{
  .isr_vector :
  {
    . = ALIGN(4);
    KEEP(*(.isr_vector))
    . = ALIGN(4);
  } >FLASH

  .text :
  {
    . = ALIGN(4);
    *(.text)
    *(.text*)
    *(.glue_7)
    *(.glue_7t)
    *(.eh_frame)
    KEEP(*(.init))
    KEEP(*(.fini))
    . = ALIGN(4);
    _etext = .;
  } >FLASH

  .rodata :
  {
    . = ALIGN(4);
    *(.rodata)
    *(.rodata*)
    . = ALIGN(4);
  } >FLASH

  .ARM.extab : { *(.ARM.extab* .gnu.linkonce.armextab.*) } >FLASH
  .ARM : {
    __exidx_start = .;
    *(.ARM.exidx*)
    __exidx_end = .;
  } >FLASH

  _sidata = LOADADDR(.data);

  .data :
  {
    . = ALIGN(4);
    _sdata = .;
    *(.data)
    *(.data*)
    . = ALIGN(4);
    _edata = .;
  } >RAM AT> FLASH

  .bss :
  {
    . = ALIGN(4);
    _sbss = .;
    __bss_start__ = _sbss;
    *(.bss)
    *(.bss*)
    *(COMMON)
    . = ALIGN(4);
    _ebss = .;
    __bss_end__ = _ebss;
  } >RAM

  ._user_heap_stack :
  {
    . = ALIGN(8);
    PROVIDE(end = .);
    PROVIDE(_end = .);
    . = . + _Min_Heap_Size;
    . = . + _Min_Stack_Size;
    . = ALIGN(8);
  } >RAM

  /DISCARD/ :
  {
    libc.a ( * )
    libm.a ( * )
    libgcc.a ( * )
  }
}
"""


def _syscalls_c() -> str:
    return """#include <errno.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

int _close(int file)
{
    (void)file;
    return -1;
}

int _fstat(int file, struct stat *st)
{
    (void)file;
    st->st_mode = S_IFCHR;
    return 0;
}

int _getpid(void)
{
    return 1;
}

int _isatty(int file)
{
    (void)file;
    return 1;
}

int _kill(int pid, int sig)
{
    (void)pid;
    (void)sig;
    errno = EINVAL;
    return -1;
}

off_t _lseek(int file, off_t ptr, int dir)
{
    (void)file;
    (void)ptr;
    (void)dir;
    return 0;
}

ssize_t _read(int file, void *ptr, size_t len)
{
    (void)file;
    (void)ptr;
    (void)len;
    return 0;
}

ssize_t _write(int file, const void *ptr, size_t len)
{
    (void)file;
    (void)ptr;
    return (ssize_t)len;
}
"""


def _build_relevant_sdk_context(pin_map_path: Path, sdk_api_index_path: Path) -> str:
    pin_map = json.loads(pin_map_path.read_text(encoding="utf-8"))
    sdk_index = json.loads(sdk_api_index_path.read_text(encoding="utf-8"))
    keywords = _keywords_from_pin_map(pin_map)

    selected: dict[str, list[dict[str, str] | str]] = {
        "headers": [],
        "sources": [],
        "functions": [],
        "macros": [],
        "examples": [],
        "build_files": [],
    }
    for key in ("headers", "sources", "build_files"):
        for value in sdk_index.get(key, []):
            if _matches_keywords(str(value), keywords):
                selected[key].append(value)
            if len(selected[key]) >= 120:
                break
    for key in ("functions", "macros"):
        for item in sdk_index.get(key, []):
            haystack = f"{item.get('name', '')} {item.get('path', '')}"
            if _matches_keywords(haystack, keywords):
                selected[key].append(item)
            if len(selected[key]) >= 240:
                break
    for item in sdk_index.get("examples", []):
        haystack = f"{item.get('kind', '')} {item.get('path', '')}"
        if _matches_keywords(haystack, keywords):
            selected["examples"].append(item)
        if len(selected["examples"]) >= 50:
            break

    return json.dumps(selected, ensure_ascii=False, indent=2, sort_keys=True)


def _keywords_from_pin_map(pin_map: dict[str, object]) -> set[str]:
    keywords = {"gpio", "rcc", "cortex", "flash", "dma", "pwr"}
    for peripheral in pin_map.get("peripherals", []):
        if not isinstance(peripheral, dict):
            continue
        for field in ("name", "type"):
            value = str(peripheral.get(field, "")).lower()
            if "uart" in value or "usart" in value:
                keywords.update({"uart", "usart"})
            if "spi" in value:
                keywords.add("spi")
            if "i2c" in value:
                keywords.add("i2c")
            if "tim" in value or "timer" in value:
                keywords.add("tim")
            if "usb" in value:
                keywords.update({"usb", "pcd"})
            if "rtc" in value:
                keywords.add("rtc")
    return keywords


def _matches_keywords(value: str, keywords: set[str]) -> bool:
    lowered = value.lower()
    return any(keyword in lowered for keyword in keywords)


def _safe_relative_path(value: str) -> Path:
    cleaned = value.strip().strip("`").strip()
    # Drop optional language hints such as "c path=Src/main.c".
    if " path=" in cleaned:
        cleaned = cleaned.split(" path=", 1)[1]
    path = Path(cleaned)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"unsafe generated file path: {value}")
    if not path.parts:
        raise ValueError("empty generated file path")
    return path
