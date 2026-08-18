from __future__ import annotations

import base64
import json
import mimetypes
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import ProjectConfig
from .hardware_rules import apply_hardware_topology_rules
from .json_tools import dumps_pretty, extract_json_object
from .llm import OpenAICompatibleClient
from .output_layout import hardware_knowledge_path, model_calls_path, pin_map_path, raw_schematic_pages_path, schematic_pages_dir


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


@dataclass(frozen=True)
class SchematicArtifacts:
    hardware_knowledge_path: Path
    pin_map_path: Path
    raw_pages_path: Path


def analyze_schematics(
    config: ProjectConfig,
    work_dir: Path,
    on_event: Callable[[str, dict[str, Any]], None] | None = None,
) -> SchematicArtifacts:
    page_dir = schematic_pages_dir(work_dir)
    page_dir.mkdir(parents=True, exist_ok=True)
    pages = render_schematic_pages(config.schematic_files, page_dir, config.pdf_dpi)

    client = OpenAICompatibleClient(
        base_url=config.models.kimi_base_url,
        api_key_env=config.models.kimi_api_key_env,
        model=config.models.kimi_model,
        call_log=model_calls_path(work_dir),
        timeout_seconds=config.models.kimi_timeout_seconds,
    )

    raw_pages: list[dict[str, Any]] = []
    for index, page in enumerate(pages, start=1):
        if on_event:
            on_event("page_start", {"page": index, "total": len(pages), "file": str(page.name)})
        print(f"[schematic] analyzing page {index}/{len(pages)} with {config.models.kimi_model}: {page}", flush=True)

        try:
            image_ref = None
            if config.models.kimi_image_input_mode in {"file", "auto"}:
                print(f"[schematic] uploading page {index}/{len(pages)} to Kimi file API", flush=True)
                try:
                    upload = client.upload_file(page, purpose="image")
                    file_id = upload.get("id")
                    if not file_id:
                        raise RuntimeError(f"Kimi file upload did not return id: {upload}")
                    image_ref = f"ms://{file_id}"
                except RuntimeError as exc:
                    print(
                        f"[schematic] Kimi file upload failed, falling back to base64 image input: {exc}",
                        flush=True,
                    )
                    image_ref = None
            elif config.models.kimi_image_input_mode != "base64":
                raise ValueError(f"unsupported kimi_image_input_mode: {config.models.kimi_image_input_mode}")

            payload = _kimi_payload(config, page, index, image_ref=image_ref)
            payload["stream"] = bool(on_event)
            if on_event:
                on_event(
                    "request",
                    {
                        "page": index,
                        "total": len(pages),
                        "command": f"POST {config.models.kimi_base_url.rstrip('/')}/chat/completions",
                        "model": config.models.kimi_model,
                        "thinking": payload.get("thinking"),
                        "stream": payload.get("stream", False),
                        "max_completion_tokens": payload.get("max_completion_tokens"),
                        "response_format": payload.get("response_format"),
                        "image_input_mode": config.models.kimi_image_input_mode,
                        "image_ref": _summarize_image_ref(image_ref),
                        "messages": _summarize_messages(payload.get("messages", [])),
                    },
                )

            def _delta_callback(delta: dict[str, Any]) -> None:
                if on_event:
                    if delta.get("stream_event"):
                        on_event("stream_retry", {
                            "page": index,
                            "attempt": delta.get("attempt"),
                            "max_attempts": delta.get("max_attempts"),
                            "reason": delta.get("reason", ""),
                            "prefix_content_chars": delta.get("prefix_content_chars", 0),
                            "prefix_reasoning_chars": delta.get("prefix_reasoning_chars", 0),
                        })
                        return
                    on_event("reasoning", {
                        "page": index,
                        "content_delta": delta.get("content", ""),
                        "reasoning_delta": delta.get("reasoning_content", ""),
                    })

            response = client.chat_completions(
                payload,
                input_files=[page],
                on_stream_delta=_delta_callback if on_event else None,
            )
            try:
                parsed = extract_json_object(response.content)
            except ValueError as exc:
                print(f"[schematic] page {index} JSON parse failed, saving raw response: {exc}", flush=True)
                parsed = {
                    "page_index": index,
                    "source_image": str(page),
                    "_parse_error": str(exc),
                    "_raw_response": response.content[:5000],
                }
            parsed.setdefault("page_index", index)
            parsed.setdefault("source_image", str(page))
            raw_pages.append(parsed)
            if on_event:
                on_event("page_done", {
                    "page": index,
                    "total": len(pages),
                    "chip": parsed.get("chip", ""),
                    "pins": len(parsed.get("pins") or []),
                    "peripherals": len(parsed.get("peripherals") or []),
                    "status": "parse_failed" if parsed.get("_parse_error") else "ok",
                    "parse_error": parsed.get("_parse_error", ""),
                })
        except Exception as exc:
            print(f"[schematic] page {index} failed: {exc}", flush=True)
            error_page = {
                "page_index": index,
                "source_image": str(page),
                "_error": str(exc),
            }
            raw_pages.append(error_page)
            if on_event:
                on_event("page_done", {
                    "page": index,
                    "total": len(pages),
                    "chip": "",
                    "pins": 0,
                    "peripherals": 0,
                    "error": str(exc),
                })

    pin_map = build_pin_map(config, raw_pages)
    hardware = build_hardware_knowledge(config, raw_pages, pin_map=pin_map)

    hardware_path = hardware_knowledge_path(work_dir)
    pin_map_file = pin_map_path(work_dir)
    raw_pages_path = raw_schematic_pages_path(work_dir)
    hardware_path.parent.mkdir(parents=True, exist_ok=True)
    hardware_path.write_text(hardware, encoding="utf-8")
    pin_map_file.write_text(dumps_pretty(pin_map), encoding="utf-8")
    raw_pages_path.write_text(dumps_pretty(raw_pages), encoding="utf-8")

    return SchematicArtifacts(
        hardware_knowledge_path=hardware_path,
        pin_map_path=pin_map_file,
        raw_pages_path=raw_pages_path,
    )


def render_schematic_pages(files: tuple[Path, ...], page_dir: Path, dpi: int) -> list[Path]:
    if not files:
        raise ValueError("at least one schematic file is required")

    rendered: list[Path] = []
    for source in files:
        if not source.exists():
            raise FileNotFoundError(source)
        suffix = source.suffix.lower()
        if suffix in IMAGE_EXTENSIONS:
            target = page_dir / source.name
            if target.resolve() != source.resolve():
                shutil.copy2(source, target)
            rendered.append(target)
        elif suffix == ".pdf":
            rendered.extend(_render_pdf(source, page_dir, dpi))
        else:
            raise ValueError(f"unsupported schematic format: {source}")
    return sorted(rendered)


def build_hardware_knowledge(
    config: ProjectConfig,
    pages: list[dict[str, Any]],
    *,
    pin_map: dict[str, Any] | None = None,
) -> str:
    lines = [
        f"# 硬件知识：{config.project_name}",
        "",
        f"- 目标厂商：{config.target_vendor}",
        f"- 目标芯片：{config.target_chip}",
        f"- 目标封装：{config.target_package}",
        "",
        "## 已解析页面",
    ]
    for page in pages:
        lines.extend(
            [
                "",
                f"### 第 {page.get('page_index')} 页",
                "",
                "```json",
                json.dumps(page, ensure_ascii=False, indent=2, sort_keys=True),
                "```",
            ]
        )
    if pin_map:
        corrected_leds = [
            item
            for item in pin_map.get("led_circuits", [])
            if isinstance(item, dict) and item.get("topology_rule")
        ]
        if corrected_leds:
            lines.extend(
                [
                    "",
                    "## 硬件拓扑规则修正",
                    "",
                    "以下内容由通用电路拓扑规则从原理图连接关系推断，用于覆盖模型保守输出的 unknown：",
                    "",
                    "```json",
                    json.dumps(corrected_leds, ensure_ascii=False, indent=2, sort_keys=True),
                    "```",
                ]
            )
    lines.append("")
    return "\n".join(lines)


def build_pin_map(config: ProjectConfig, pages: list[dict[str, Any]]) -> dict[str, Any]:
    pins: list[dict[str, Any]] = []
    peripherals: list[dict[str, Any]] = []
    modules: list[dict[str, Any]] = []
    led_circuits: list[dict[str, Any]] = []
    circuits: list[dict[str, Any]] = []

    for page in pages:
        pins.extend(_list_field(page, "pins"))
        pins.extend(_list_field(page, "pin_map"))
        peripherals.extend(_list_field(page, "peripherals"))
        modules.extend(_list_field(page, "modules"))
        modules.extend(_list_field(page, "external_modules"))
        led_circuits.extend(_list_field(page, "led_circuits"))
        circuits.extend(_list_field(page, "circuits"))

    pin_map = {
        "target": {
            "vendor": config.target_vendor,
            "chip": config.target_chip,
            "package": config.target_package,
        },
        "pins": _dedupe_dicts(pins),
        "peripherals": _dedupe_dicts(peripherals),
        "modules": _dedupe_dicts(modules),
        "led_circuits": _dedupe_dicts(led_circuits),
        "circuits": _dedupe_dicts(circuits),
    }
    return apply_hardware_topology_rules(pin_map)


def _render_pdf(source: Path, page_dir: Path, dpi: int) -> list[Path]:
    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        raise RuntimeError("PDF schematic rendering requires 'pdftoppm' on PATH")
    prefix = page_dir / source.stem
    command = [pdftoppm, "-png", "-r", str(dpi), str(source), str(prefix)]
    subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return sorted(page_dir.glob(f"{source.stem}-*.png"))


def _kimi_payload(config: ProjectConfig, image_path: Path, page_index: int, image_ref: str | None = None) -> dict[str, Any]:
    if image_ref is None:
        media_type = mimetypes.guess_type(image_path.name)[0] or "image/png"
        encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
        image_ref = f"data:{media_type};base64,{encoded}"
    schema = {
        "chip": "string",
        "package": "string",
        "pins": [
            {
                "pin": "MCU_PIN",
                "signal": "SIGNAL_NAME",
                "net": "string",
                "connected_to": "component pin or net",
                "circuit_role": "UART/GPIO/LED/KEY/RESET/POWER/BOOT/other",
                "active_level": "high|low|unknown",
                "evidence": "string",
            }
        ],
        "peripherals": [{"name": "peripheral name", "type": "UART/I2C/SPI/GPIO/TIM/ADC/other", "pins": ["MCU_PIN"]}],
        "modules": [{"name": "module name", "interface": "I2C/SPI/UART/GPIO", "evidence": "string"}],
        "led_circuits": [
            {
                "name": "LED name or reference",
                "refdes": "LED reference",
                "gpio_pin": "MCU GPIO pin or unknown",
                "gpio_net": "GPIO or LED net name",
                "anode_net": "anode net",
                "cathode_net": "cathode net",
                "series_resistor": "Rxx",
                "resistor_value": "string or unknown",
                "drive_polarity": "active_high|active_low|unknown",
                "on_level": "GPIO_HIGH|GPIO_LOW|unknown",
                "evidence": "include visible net labels and component path",
            }
        ],
        "circuits": [
            {
                "type": "LED/button/power/reset/boot/etc",
                "name": "string",
                "gpio_pin": "string or unknown",
                "connection": "concise electrical connection",
                "active_level": "high|low|unknown",
                "evidence": "string",
            }
        ],
        "confidence": "high|medium|low",
        "open_questions": ["string"],
    }
    thinking_type = "enabled" if config.models.kimi_thinking_enabled else "disabled"
    return {
        "model": config.models.kimi_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是嵌入式硬件原理图解析专家。默认使用中文分析和返回；"
                    "除 JSON 字段名、芯片型号、引脚名、网络名、外设名等技术标识符外，所有自然语言内容必须使用中文。"
                    "不要输出推理过程，不要展开思维链；只在内部快速判断，最终输出紧凑 JSON。"
                    "请从原理图中提取芯片、封装、引脚、外设、外接模块、接口、电路和证据。"
                    "只提取与 MCU 引脚、外设接口、用户可控制电路或项目生成代码相关的内容；"
                    "不要枚举普通去耦电容、无 GPIO 关系的阻容细节或重复电源网络。"
                    "对于每一个连接到 MCU GPIO 的 LED，必须在 led_circuits 中明确给出 GPIO 引脚、"
                    "LED 位号、串联电阻、阳极/阴极网络、驱动极性 drive_polarity 和点亮电平 on_level。"
                    "当拓扑为 GPIO -> 电阻/LED -> GND 时推断为 active_high；"
                    "当拓扑为 VCC/3V3 -> LED/电阻 -> GPIO 时推断为 active_low。"
                    "如果极性不清楚，设置为 unknown，并在 open_questions 中用中文说明缺失的证据。"
                    "每个 evidence 控制在一句话内，open_questions 最多 5 条。"
                    "只返回严格 JSON，不要使用 markdown 代码块、解释性段落或额外文本。"
                    "最终答案第一个字符必须是 {，最后一个字符必须是 }。"
                ),
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": image_ref},
                    },
                    {
                        "type": "text",
                        "text": (
                            f"请解析第 {page_index} 页原理图。"
                            f"目标厂商: {config.target_vendor}; 目标芯片: {config.target_chip}; "
                            f"目标封装: {config.target_package}。"
                            "请特别关注所有连接到 MCU GPIO 的用户可控电路、外接模块、通信接口、复位/启动/电源控制信号。"
                            "不要假设固定开发板、固定外设或固定引脚；只根据图中可见网络和器件标注输出。"
                            "输出要短而完整，避免长篇分析。"
                            "只返回一个 JSON 对象，JSON 字段名保持 schema 中的英文标识符，字段值中的说明、证据和疑问默认用中文。"
                            f"JSON schema: {json.dumps(schema, ensure_ascii=False)}"
                        ),
                    },
                ],
            },
        ],
        "thinking": {"type": thinking_type},
        "max_completion_tokens": config.models.kimi_max_completion_tokens,
        "response_format": {"type": "json_object"},
    }


def _summarize_image_ref(image_ref: str | None) -> dict[str, Any]:
    if not image_ref:
        return {"kind": "base64_data_url"}
    if image_ref.startswith("data:"):
        media_type = image_ref.split(";", 1)[0].removeprefix("data:")
        return {"kind": "base64_data_url", "media_type": media_type, "chars": len(image_ref)}
    if image_ref.startswith("ms://"):
        return {"kind": "kimi_file_ref", "ref": image_ref}
    return {"kind": "url_or_ref", "ref": image_ref[:200]}


def _summarize_messages(messages: Any) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    if not isinstance(messages, list):
        return result
    for message in messages:
        if not isinstance(message, dict):
            continue
        content = message.get("content")
        if isinstance(content, list):
            parts = []
            for item in content:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "image_url":
                    url = str((item.get("image_url") or {}).get("url", ""))
                    parts.append({"type": "image_url", "image_url": _summarize_image_ref(url)})
                elif item.get("type") == "text":
                    parts.append({"type": "text", "text": str(item.get("text", ""))})
                else:
                    parts.append({"type": str(item.get("type", "unknown"))})
            result.append({"role": message.get("role", ""), "content": parts})
        else:
            result.append({"role": message.get("role", ""), "content": str(content or "")})
    return result


def _list_field(page: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = page.get(key)
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def _dedupe_dicts(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    output: list[dict[str, Any]] = []
    for item in items:
        key = json.dumps(item, ensure_ascii=False, sort_keys=True)
        if key not in seen:
            seen.add(key)
            output.append(item)
    return output
