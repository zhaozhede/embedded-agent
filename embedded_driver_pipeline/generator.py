from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import ProjectConfig
from .llm import OpenAICompatibleClient


FILE_BLOCK_RE = re.compile(
    r"^```(?:file|text)?[:=]\s*([^\n]+)\n(.*?)^```",
    re.MULTILINE | re.DOTALL,
)


@dataclass(frozen=True)
class GeneratedProject:
    project_dir: Path
    response_path: Path
    files_written: tuple[Path, ...]


def generate_driver_project(
    config: ProjectConfig,
    work_dir: Path,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    repair_context_path: Path | None = None,
    round_index: int = 0,
) -> GeneratedProject:
    client = OpenAICompatibleClient(
        base_url=config.models.deepseek_base_url,
        api_key_env=config.models.deepseek_api_key_env,
        model=config.models.deepseek_model,
        call_log=work_dir / "logs" / "model_calls.jsonl",
        timeout_seconds=config.models.deepseek_timeout_seconds,
    )

    print(f"[generator] generating driver project round {round_index} with {config.models.deepseek_model}", flush=True)
    payload = _deepseek_payload(
        config,
        hardware_knowledge_path,
        pin_map_path,
        sdk_manifest_path,
        sdk_api_index_path,
        repair_context_path,
    )
    input_files = [hardware_knowledge_path, pin_map_path, sdk_manifest_path, sdk_api_index_path]
    input_files.extend(config.module_docs)
    if repair_context_path:
        input_files.append(repair_context_path)
    response = client.chat_completions(payload, input_files=input_files)

    response_path = work_dir / f"deepseek_response_round_{round_index}.md"
    response_path.write_text(response.content, encoding="utf-8")

    project_dir = work_dir / f"generated_project_round_{round_index}"
    if project_dir.exists():
        shutil.rmtree(project_dir)
    project_dir.mkdir(parents=True)
    files_written = parse_and_write_file_blocks(response.content, project_dir)
    if not files_written:
        (project_dir / "MODEL_RESPONSE.md").write_text(response.content, encoding="utf-8")
    return GeneratedProject(project_dir=project_dir, response_path=response_path, files_written=tuple(files_written))


def parse_and_write_file_blocks(text: str, project_dir: Path) -> list[Path]:
    written: list[Path] = []
    for match in FILE_BLOCK_RE.finditer(text):
        raw_path = match.group(1).strip()
        if raw_path.startswith("path="):
            raw_path = raw_path[5:].strip()
        relative = _safe_relative_path(raw_path)
        content = match.group(2)
        target = project_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        written.append(target)
    return written


def _deepseek_payload(
    config: ProjectConfig,
    hardware_knowledge_path: Path,
    pin_map_path: Path,
    sdk_manifest_path: Path,
    sdk_api_index_path: Path,
    repair_context_path: Path | None,
) -> dict[str, Any]:
    repair_text = ""
    if repair_context_path:
        repair_text = f"\n\nRepair context:\n{_read_limited(repair_context_path, 30_000)}"
    user_content = f"""
Project: {config.project_name}
Target vendor: {config.target_vendor}
Target chip: {config.target_chip}
Target package: {config.target_package}

Hardware knowledge:
{_read_limited(hardware_knowledge_path, 80_000)}

Pin map:
{_read_limited(pin_map_path, 30_000)}

SDK manifest:
{_read_limited(sdk_manifest_path, 20_000)}

Relevant SDK API subset:
{_build_relevant_sdk_context(pin_map_path, sdk_api_index_path)}

Project requirements and module notes:
{_module_docs_context(config.module_docs)}

Flash command expected inside Makefile target 'flash':
{config.flash_recipe or "echo configure flash.command in project config"}

Verify command expected inside Makefile target 'verify':
{config.verify_recipe or "echo configure verify.command in project config"}

Output a minimal standalone driver project for the detected board peripherals. Use file blocks only:
```file: Makefile
...
```
```file: Inc/driver_api.h
...
```
```file: Src/driver_api.c
...
```

The Makefile must provide help, clean, build, flash, and verify targets.
The build target must compile the generated project and finish with zero warnings.
Keep the first version small: board init, GPIO, UART, I2C EEPROM, SPI Flash chip ID smoke test stubs, and verification script hooks are enough.
{repair_text}
""".strip()
    return {
        "model": config.models.deepseek_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an embedded firmware driver engineer. Generate maintainable C/C++ driver code "
                    "from schematic knowledge and SDK evidence. Prefer official HAL, LL, or SDK APIs. "
                    "Return complete files in fenced file blocks only."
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


def _read_limited(path: Path, limit: int) -> str:
    text = path.read_text(encoding="utf-8", errors="ignore")
    if len(text) <= limit:
        return text
    return text[:limit] + "\n...[truncated]..."


def _module_docs_context(paths: tuple[Path, ...]) -> str:
    if not paths:
        return "(none)"
    sections = []
    remaining = 60_000
    for path in paths:
        if remaining <= 0:
            sections.append("...[module docs truncated]...")
            break
        text = _read_limited(path, min(20_000, remaining))
        remaining -= len(text)
        sections.append(f"## {path.name}\n{text}")
    return "\n\n".join(sections)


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
