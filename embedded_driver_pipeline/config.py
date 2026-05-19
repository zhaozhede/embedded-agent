from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .codegen_profiles import (
    default_power_profile,
    default_project_base,
    default_resource_budget,
    default_rtos_profile,
    merged_profile,
)


@dataclass(frozen=True)
class CommandConfig:
    command: str
    timeout_seconds: int = 300


@dataclass(frozen=True)
class SerialDebugConfig:
    enabled: bool = True
    port: str = "auto"
    baud: int = 115200
    capture_seconds: float = 5.0
    max_bytes: int = 20000


@dataclass(frozen=True)
class ModelConfig:
    kimi_model: str = "kimi-k2.6"
    kimi_base_url: str = "https://api.moonshot.cn/v1"
    kimi_api_key_env: str = "MOONSHOT_API_KEY"
    deepseek_model: str = "deepseek-v4-pro"
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_api_key_env: str = "DEEPSEEK_API_KEY"
    reasoning_effort: str = "high"
    kimi_timeout_seconds: int = 600
    deepseek_timeout_seconds: int = 900
    kimi_thinking_enabled: bool = False
    kimi_max_completion_tokens: int = 4096
    kimi_image_input_mode: str = "base64"
    deepseek_max_tokens: int = 32000
    deepseek_stream: bool = True


def _default_opencode_command() -> str:
    return str((Path(__file__).resolve().parent.parent / "scripts" / "run_opencode_source_bridge.sh").resolve())


@dataclass(frozen=True)
class CodeAgentConfig:
    backend: str = "opencode"
    command: str = field(default_factory=_default_opencode_command)
    model: str = "deepseek/deepseek-v4-pro"
    agent: str = "embedded-stm32"
    variant: str = "agent"
    timeout_seconds: int = 1200
    idle_timeout_seconds: int = 180
    dangerously_skip_permissions: bool = True


@dataclass(frozen=True)
class ProjectConfig:
    project_name: str
    schematic_files: tuple[Path, ...]
    target_vendor: str
    target_chip: str
    target_package: str
    sdk_path: Path
    output_dir: Path
    st_catalog_path: Path = field(default_factory=lambda: Path("out/stm32_catalog.json"))
    auto_resolve_st_sdk: bool = True
    module_docs: tuple[Path, ...] = ()
    flash_recipe: str = ""
    reset_recipe: str = ""
    verify_recipe: str = ""
    make_build: CommandConfig = field(default_factory=lambda: CommandConfig("make build"))
    make_reset: CommandConfig = field(default_factory=lambda: CommandConfig("make reset"))
    make_flash: CommandConfig = field(default_factory=lambda: CommandConfig("make flash"))
    make_verify: CommandConfig = field(default_factory=lambda: CommandConfig("make verify"))
    serial_debug: SerialDebugConfig = field(default_factory=SerialDebugConfig)
    models: ModelConfig = field(default_factory=ModelConfig)
    code_agent: CodeAgentConfig = field(default_factory=CodeAgentConfig)
    project_base: dict[str, Any] = field(default_factory=default_project_base)
    power_profile: dict[str, Any] = field(default_factory=default_power_profile)
    resource_budget: dict[str, Any] = field(default_factory=default_resource_budget)
    rtos_profile: dict[str, Any] = field(default_factory=default_rtos_profile)
    pdf_dpi: int = 220
    max_repair_rounds: int = 2
    module_milestone_debug: bool = False
    sdk_max_files: int = 5000
    sdk_max_api_entries: int = 2500
    reuse_schematic_artifacts: bool = True
    reuse_sdk_index: bool = True
    reuse_generated_project: bool = True

    @staticmethod
    def from_json(path: str | Path) -> "ProjectConfig":
        config_path = Path(path)
        data = json.loads(config_path.read_text(encoding="utf-8"))
        base = config_path.parent

        def rel(value: str) -> Path:
            candidate = Path(value)
            return candidate if candidate.is_absolute() else (base / candidate).resolve()

        models = data.get("models", {})
        code_agent = data.get("code_agent", {})
        st_catalog_path = rel(data.get("st_catalog_path", "../out/stm32_catalog.json"))
        sdk_raw = str(data.get("sdk_path", "auto"))
        auto_resolve_st_sdk = bool(data.get("auto_resolve_st_sdk", True))
        sdk_path = _resolve_sdk_path(
            sdk_raw=sdk_raw,
            target_vendor=str(data["target_vendor"]),
            target_chip=str(data["target_chip"]),
            st_catalog_path=st_catalog_path,
            auto_resolve=auto_resolve_st_sdk,
        )

        return ProjectConfig(
            project_name=str(data["project_name"]),
            schematic_files=tuple(rel(v) for v in data.get("schematic_files", [])),
            target_vendor=str(data["target_vendor"]),
            target_chip=str(data["target_chip"]),
            target_package=str(data["target_package"]),
            sdk_path=sdk_path if sdk_path.is_absolute() else rel(str(sdk_path)),
            output_dir=rel(data["output_dir"]),
            st_catalog_path=st_catalog_path,
            auto_resolve_st_sdk=auto_resolve_st_sdk,
            module_docs=tuple(rel(v) for v in data.get("module_docs", [])),
            flash_recipe=str(data.get("flash", {}).get("command", "")),
            reset_recipe=str(data.get("reset", {}).get("command", "")),
            verify_recipe=str(data.get("verify", {}).get("command", "")),
            make_build=_command_config(data.get("make_build", {"command": "make build"})),
            make_reset=_command_config(data.get("make_reset", {"command": "make reset"})),
            make_flash=_command_config(data.get("make_flash", {"command": "make flash"})),
            make_verify=_command_config(data.get("make_verify", {"command": "make verify"})),
            serial_debug=_serial_debug_config(data.get("serial_debug", {})),
            models=ModelConfig(
                kimi_model=models.get("kimi_model", "kimi-k2.6"),
                kimi_base_url=models.get("kimi_base_url", "https://api.moonshot.cn/v1"),
                kimi_api_key_env=models.get("kimi_api_key_env", "MOONSHOT_API_KEY"),
                deepseek_model=models.get("deepseek_model", "deepseek-v4-pro"),
                deepseek_base_url=models.get("deepseek_base_url", "https://api.deepseek.com"),
                deepseek_api_key_env=models.get("deepseek_api_key_env", "DEEPSEEK_API_KEY"),
                reasoning_effort=models.get("reasoning_effort", "high"),
                kimi_timeout_seconds=int(models.get("kimi_timeout_seconds", 600)),
                deepseek_timeout_seconds=int(models.get("deepseek_timeout_seconds", 900)),
                kimi_thinking_enabled=bool(models.get("kimi_thinking_enabled", False)),
                kimi_max_completion_tokens=int(models.get("kimi_max_completion_tokens", models.get("kimi_max_tokens", 4096))),
                kimi_image_input_mode=str(models.get("kimi_image_input_mode", "base64")),
                deepseek_max_tokens=int(models.get("deepseek_max_tokens", 32000)),
                deepseek_stream=bool(models.get("deepseek_stream", True)),
            ),
            code_agent=CodeAgentConfig(
                backend=str(code_agent.get("backend", "opencode")),
                command=str(code_agent.get("command", _default_opencode_command())),
                model=str(code_agent.get("model", "deepseek/deepseek-v4-pro")),
                agent=str(code_agent.get("agent", "embedded-stm32")),
                variant=str(code_agent.get("variant", "agent")),
                timeout_seconds=int(code_agent.get("timeout_seconds", 1200)),
                idle_timeout_seconds=int(code_agent.get("idle_timeout_seconds", 180)),
                dangerously_skip_permissions=bool(code_agent.get("dangerously_skip_permissions", True)),
            ),
            project_base=merged_profile(data.get("project_base"), default_project_base()),
            power_profile=merged_profile(data.get("power_profile"), default_power_profile()),
            resource_budget=merged_profile(data.get("resource_budget"), default_resource_budget()),
            rtos_profile=merged_profile(data.get("rtos_profile"), default_rtos_profile()),
            pdf_dpi=int(data.get("pdf_dpi", 220)),
            max_repair_rounds=int(data.get("max_repair_rounds", 2)),
            module_milestone_debug=bool(data.get("module_milestone_debug", False)),
            sdk_max_files=int(data.get("sdk_max_files", 5000)),
            sdk_max_api_entries=int(data.get("sdk_max_api_entries", 2500)),
            reuse_schematic_artifacts=bool(data.get("reuse_schematic_artifacts", True)),
            reuse_sdk_index=bool(data.get("reuse_sdk_index", True)),
            reuse_generated_project=bool(data.get("reuse_generated_project", True)),
        )


def _command_config(data: dict[str, Any]) -> CommandConfig:
    return CommandConfig(
        command=str(data["command"]),
        timeout_seconds=int(data.get("timeout_seconds", 300)),
    )


def _serial_debug_config(data: dict[str, Any]) -> SerialDebugConfig:
    return SerialDebugConfig(
        enabled=bool(data.get("enabled", True)),
        port=str(data.get("port", "auto")),
        baud=int(data.get("baud", 115200)),
        capture_seconds=float(data.get("capture_seconds", 5.0)),
        max_bytes=int(data.get("max_bytes", 20000)),
    )


def _resolve_sdk_path(
    sdk_raw: str,
    target_vendor: str,
    target_chip: str,
    st_catalog_path: Path,
    auto_resolve: bool,
) -> Path:
    if sdk_raw.lower() not in {"", "auto"}:
        return Path(sdk_raw)
    if not auto_resolve or "st" not in target_vendor.lower():
        raise ValueError("sdk_path is auto, but ST SDK auto resolution is disabled or target_vendor is not ST")

    from .st_catalog import build_st_catalog, load_st_catalog, resolve_st_chip

    catalog = load_st_catalog(st_catalog_path) if st_catalog_path.exists() else build_st_catalog()
    if not st_catalog_path.exists():
        catalog.write(st_catalog_path)
    resolved = resolve_st_chip(target_chip, catalog)
    if not resolved.chip.sdk_path:
        raise ValueError(f"resolved {target_chip} to {resolved.chip.chip_id}, but no downloaded SDK is available")
    return Path(resolved.chip.sdk_path)
