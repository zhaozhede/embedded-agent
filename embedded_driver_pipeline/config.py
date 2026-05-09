from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CommandConfig:
    command: str
    timeout_seconds: int = 300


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
    kimi_image_input_mode: str = "file"
    deepseek_max_tokens: int = 32000
    deepseek_stream: bool = True


@dataclass(frozen=True)
class ProjectConfig:
    project_name: str
    schematic_files: tuple[Path, ...]
    target_vendor: str
    target_chip: str
    target_package: str
    sdk_path: Path
    output_dir: Path
    module_docs: tuple[Path, ...] = ()
    flash_recipe: str = ""
    verify_recipe: str = ""
    make_build: CommandConfig = field(default_factory=lambda: CommandConfig("make build"))
    make_flash: CommandConfig = field(default_factory=lambda: CommandConfig("make flash"))
    make_verify: CommandConfig = field(default_factory=lambda: CommandConfig("make verify"))
    models: ModelConfig = field(default_factory=ModelConfig)
    pdf_dpi: int = 220
    max_repair_rounds: int = 2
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
        return ProjectConfig(
            project_name=str(data["project_name"]),
            schematic_files=tuple(rel(v) for v in data.get("schematic_files", [])),
            target_vendor=str(data["target_vendor"]),
            target_chip=str(data["target_chip"]),
            target_package=str(data["target_package"]),
            sdk_path=rel(data["sdk_path"]),
            output_dir=rel(data["output_dir"]),
            module_docs=tuple(rel(v) for v in data.get("module_docs", [])),
            flash_recipe=str(data.get("flash", {}).get("command", "")),
            verify_recipe=str(data.get("verify", {}).get("command", "")),
            make_build=_command_config(data.get("make_build", {"command": "make build"})),
            make_flash=_command_config(data.get("make_flash", {"command": "make flash"})),
            make_verify=_command_config(data.get("make_verify", {"command": "make verify"})),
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
                kimi_image_input_mode=str(models.get("kimi_image_input_mode", "file")),
                deepseek_max_tokens=int(models.get("deepseek_max_tokens", 32000)),
                deepseek_stream=bool(models.get("deepseek_stream", True)),
            ),
            pdf_dpi=int(data.get("pdf_dpi", 220)),
            max_repair_rounds=int(data.get("max_repair_rounds", 2)),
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
