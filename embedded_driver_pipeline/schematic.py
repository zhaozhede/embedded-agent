from __future__ import annotations

import base64
import json
import mimetypes
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import ProjectConfig
from .json_tools import dumps_pretty, extract_json_object
from .llm import OpenAICompatibleClient


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


@dataclass(frozen=True)
class SchematicArtifacts:
    hardware_knowledge_path: Path
    pin_map_path: Path
    raw_pages_path: Path


def analyze_schematics(config: ProjectConfig, work_dir: Path) -> SchematicArtifacts:
    page_dir = work_dir / "schematic_pages"
    page_dir.mkdir(parents=True, exist_ok=True)
    pages = render_schematic_pages(config.schematic_files, page_dir, config.pdf_dpi)

    client = OpenAICompatibleClient(
        base_url=config.models.kimi_base_url,
        api_key_env=config.models.kimi_api_key_env,
        model=config.models.kimi_model,
        call_log=work_dir / "logs" / "model_calls.jsonl",
        timeout_seconds=config.models.kimi_timeout_seconds,
    )

    raw_pages: list[dict[str, Any]] = []
    for index, page in enumerate(pages, start=1):
        print(f"[schematic] analyzing page {index}/{len(pages)} with {config.models.kimi_model}: {page}", flush=True)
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
        response = client.chat_completions(
            _kimi_payload(config, page, index, image_ref=image_ref),
            input_files=[page],
        )
        parsed = extract_json_object(response.content)
        parsed.setdefault("page_index", index)
        parsed.setdefault("source_image", str(page))
        raw_pages.append(parsed)

    hardware = build_hardware_knowledge(config, raw_pages)
    pin_map = build_pin_map(config, raw_pages)

    hardware_path = work_dir / "hardware_knowledge.md"
    pin_map_path = work_dir / "pin_map.json"
    raw_pages_path = work_dir / "raw_schematic_pages.json"
    hardware_path.write_text(hardware, encoding="utf-8")
    pin_map_path.write_text(dumps_pretty(pin_map), encoding="utf-8")
    raw_pages_path.write_text(dumps_pretty(raw_pages), encoding="utf-8")

    return SchematicArtifacts(
        hardware_knowledge_path=hardware_path,
        pin_map_path=pin_map_path,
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


def build_hardware_knowledge(config: ProjectConfig, pages: list[dict[str, Any]]) -> str:
    lines = [
        f"# Hardware Knowledge: {config.project_name}",
        "",
        f"- Target vendor: {config.target_vendor}",
        f"- Target chip: {config.target_chip}",
        f"- Target package: {config.target_package}",
        "",
        "## Extracted Pages",
    ]
    for page in pages:
        lines.extend(
            [
                "",
                f"### Page {page.get('page_index')}",
                "",
                "```json",
                json.dumps(page, ensure_ascii=False, indent=2, sort_keys=True),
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

    return {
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
                "pin": "PA9",
                "signal": "USART1_TX",
                "net": "string",
                "connected_to": "component pin or net",
                "circuit_role": "UART/GPIO/LED/RESET/etc",
                "active_level": "high|low|unknown",
                "evidence": "string",
            }
        ],
        "peripherals": [{"name": "USART1", "type": "UART", "pins": ["PA9", "PA10"]}],
        "modules": [{"name": "module name", "interface": "I2C/SPI/UART/GPIO", "evidence": "string"}],
        "led_circuits": [
            {
                "name": "USER_LED/D2/etc",
                "refdes": "D2",
                "gpio_pin": "PA1",
                "gpio_net": "PA1 or LED net name",
                "anode_net": "VCC/3V3/PA1/etc",
                "cathode_net": "GND/PA1/etc",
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
                    "You are an embedded hardware schematic analysis expert. "
                    "Extract chip, package, pins, peripherals, modules, interfaces, circuits, and evidence. "
                    "For every LED connected to an MCU GPIO, explicitly report led_circuits with GPIO pin, "
                    "LED reference designator, resistor, anode/cathode nets, drive polarity, and on_level. "
                    "Infer active_high when GPIO drives LED/resistor toward GND, and active_low when GPIO sinks current from VCC. "
                    "If polarity is unclear, set unknown and explain the missing evidence in open_questions. "
                    "Return strict JSON only."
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
                            f"Analyze schematic page {page_index}. "
                            f"Target vendor: {config.target_vendor}; chip: {config.target_chip}; "
                            f"package: {config.target_package}. "
                            "Pay special attention to user LEDs such as PA1/D2/LED nets and describe exactly how the LED circuit is connected. "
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
