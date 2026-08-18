from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .agent_overlay import ensure_embedded_agent_build_overlay
from .config import CommandConfig, ProjectConfig, SerialDebugConfig
from .json_tools import dumps_pretty
from .manual_library import search_manual_chunks, search_project_manuals
from .pipeline import run_pipeline
from .port_guard import release_owned_web_port
from .output_layout import latest_report_path
from .project_workspace import hardware_facts, refresh_project_context, workspace_for
from .runner import capture_serial_debug, capture_serial_debug_after_reset, run_make_target, run_runtime_log_gate
from .sdk_indexer import index_sdk
from .sdk_downloader import fix_st_sdk_submodules, has_failures, run_stm32_sdk_download, summarize_results
from .st_catalog import build_st_catalog, load_st_catalog, resolve_st_chip
from .web_server import run_web_server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="embedded-driver-pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="run schematic -> SDK -> driver -> verify pipeline")
    run_parser.add_argument("--config", required=True, help="project config JSON path")

    index_parser = subparsers.add_parser("index-sdk", help="index an SDK directory only")
    index_parser.add_argument("--sdk-path", required=True)
    index_parser.add_argument("--out-dir", required=True)
    index_parser.add_argument("--max-files", type=int, default=5000)
    index_parser.add_argument("--max-api-entries", type=int, default=2500)

    catalog_parser = subparsers.add_parser("st-catalog", help="scan downloaded STM32 Cube/CMSIS data")
    catalog_parser.add_argument("--sdk-root", default="sdks/stm32/st_sdks")
    catalog_parser.add_argument("--chip-data-root", default="sdks/stm32/chip_data/chip-data")
    catalog_parser.add_argument("--out", default="out/stm32_catalog.json")

    resolve_parser = subparsers.add_parser("resolve-chip", help="resolve an STM32 part number")
    resolve_parser.add_argument("--chip", required=True)
    resolve_parser.add_argument("--catalog", default="out/stm32_catalog.json")
    resolve_parser.add_argument("--sdk-root", default="sdks/stm32/st_sdks")
    resolve_parser.add_argument("--chip-data-root", default="sdks/stm32/chip_data/chip-data")

    download_parser = subparsers.add_parser("download-st-sdk", help="download STM32Cube SDK and chip data")
    download_parser.add_argument("--sdk-root", default="sdks/stm32/st_sdks")
    download_parser.add_argument("--chip-data-root", default="sdks/stm32/chip_data/chip-data")
    download_parser.add_argument("--families", default="F1", help="comma/space separated STM32 families, e.g. F1,F4 or all")
    download_parser.add_argument("--no-chip-data", action="store_true", help="only download STM32Cube SDKs")
    download_parser.add_argument("--include-cmsis-svd", action="store_true", help="also download posborne/cmsis-svd")
    download_parser.add_argument("--fix-submodules", action="store_true", help="repair missing STM32Cube submodules after download")
    download_parser.add_argument("--keep-git", action="store_true", help="keep .git metadata in downloaded repositories")
    download_parser.add_argument("--dry-run", action="store_true", help="show planned downloads without cloning")

    fix_submodules_parser = subparsers.add_parser("fix-st-sdk-submodules", help="repair missing submodules in downloaded STM32Cube SDKs")
    fix_submodules_parser.add_argument("--sdk-root", default="sdks/stm32/st_sdks")
    fix_submodules_parser.add_argument("--families", default="all", help="comma/space separated STM32 families, e.g. F1,F4 or all")
    fix_submodules_parser.add_argument("--keep-git", action="store_true")
    fix_submodules_parser.add_argument("--dry-run", action="store_true")

    web_parser = subparsers.add_parser("web", help="serve local visualization UI")
    web_parser.add_argument("--host", default="127.0.0.1")
    web_parser.add_argument("--port", type=int, default=4173)
    web_parser.add_argument("--catalog", default="out/stm32_catalog.json")
    web_parser.add_argument("--config", default="examples/project_config.json")
    web_parser.add_argument("--output-dir", default="out/demo-stm32-driver")
    web_parser.add_argument("--user-file-root", default="user_file")
    web_parser.add_argument("--manual-root", default="manual_library")

    tool_parser = subparsers.add_parser("opencode-tool", help="tool backend used by OpenCode embedded-agent plugin")
    tool_subparsers = tool_parser.add_subparsers(dest="tool_command", required=True)

    manual_search = tool_subparsers.add_parser("manual-search", help="search selected or explicit parsed manuals")
    manual_search.add_argument("--cwd", default=".", help="current OpenCode project directory")
    manual_search.add_argument("--manual-root", default="manual_library")
    manual_search.add_argument("--query", required=True)
    manual_search.add_argument("--limit", type=int, default=6)
    manual_search.add_argument("--max-chars", type=int, default=12000)
    manual_search.add_argument("--manual-id", action="append", default=[])

    context_tool = tool_subparsers.add_parser("project-context", help="return current embedded-agent project context")
    context_tool.add_argument("--cwd", default=".", help="current OpenCode project directory")
    context_tool.add_argument("--max-chars", type=int, default=32000)

    overlay_tool = tool_subparsers.add_parser("ensure-overlay", help="create/connect embedded_agent.mk overlay")
    overlay_tool.add_argument("--cwd", default=".", help="current OpenCode project directory")

    build_tool = tool_subparsers.add_parser("build", help="run project build command and return JSON report")
    build_tool.add_argument("--cwd", default=".")
    build_tool.add_argument("--command", dest="build_command", default="make all")
    build_tool.add_argument("--timeout", type=int, default=300)

    flash_tool = tool_subparsers.add_parser("flash", help="flash firmware through project Makefile")
    flash_tool.add_argument("--cwd", default=".")
    flash_tool.add_argument("--command", dest="flash_command", default="make flash")
    flash_tool.add_argument("--timeout", type=int, default=300)

    quality_tool = tool_subparsers.add_parser("quality-gates", help="run embedded-agent source/resource/power/rtos gates")
    quality_tool.add_argument("--cwd", default=".")
    quality_tool.add_argument("--timeout", type=int, default=120)

    serial_tool = tool_subparsers.add_parser("serial-capture", help="capture serial output for OpenCode")
    serial_tool.add_argument("--cwd", default=".")
    serial_tool.add_argument("--port", default="auto")
    serial_tool.add_argument("--baud", type=int, default=115200)
    serial_tool.add_argument("--seconds", type=float, default=5.0)
    serial_tool.add_argument("--max-bytes", type=int, default=20000)
    serial_tool.add_argument("--reset-command", default="")
    serial_tool.add_argument("--reset-timeout", type=int, default=30)

    runtime_tool = tool_subparsers.add_parser("runtime-validate", help="flash, reset, capture serial and validate runtime logs")
    runtime_tool.add_argument("--cwd", default=".")
    runtime_tool.add_argument("--no-flash", action="store_true")
    runtime_tool.add_argument("--flash-command", default="make flash")
    runtime_tool.add_argument("--flash-timeout", type=int, default=300)
    runtime_tool.add_argument("--reset-command", default="make reset")
    runtime_tool.add_argument("--reset-timeout", type=int, default=60)
    runtime_tool.add_argument("--port", default="auto")
    runtime_tool.add_argument("--baud", type=int, default=115200)
    runtime_tool.add_argument("--seconds", type=float, default=8.0)
    runtime_tool.add_argument("--max-bytes", type=int, default=30000)
    runtime_tool.add_argument("--required-event", action="append", default=[])
    runtime_tool.add_argument("--interaction", choices=("none", "button"), default="none")

    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            config = ProjectConfig.from_json(args.config)
            result = run_pipeline(config)
            print(f"status={result.status}")
            print(f"work_dir={result.work_dir}")
            if result.generated_project_dir:
                print(f"generated_project_dir={result.generated_project_dir}")
            return 0 if result.status == "passed" else 2
        if args.command == "index-sdk":
            artifacts = index_sdk(Path(args.sdk_path), Path(args.out_dir), args.max_files, args.max_api_entries)
            print(f"sdk_manifest={artifacts.manifest_path}")
            print(f"sdk_api_index={artifacts.api_index_path}")
            return 0
        if args.command == "st-catalog":
            catalog = build_st_catalog(Path(args.sdk_root), Path(args.chip_data_root))
            output = catalog.write(Path(args.out))
            print(f"catalog={output}")
            print(f"families={len(catalog.families)}")
            print(f"chips={len(catalog.chips)}")
            return 0
        if args.command == "resolve-chip":
            catalog_path = Path(args.catalog)
            catalog = load_st_catalog(catalog_path) if catalog_path.exists() else build_st_catalog(Path(args.sdk_root), Path(args.chip_data_root))
            resolved = resolve_st_chip(args.chip, catalog)
            print(f"query={resolved.query}")
            print(f"chip_id={resolved.chip.chip_id}")
            print(f"define_symbol={resolved.chip.define_symbol}")
            print(f"family={resolved.chip.family}")
            print(f"sdk_path={resolved.chip.sdk_path}")
            print(f"startup_path={resolved.chip.startup_path}")
            print(f"linker_path={resolved.chip.linker_path}")
            print(f"confidence={resolved.confidence}")
            print(f"reason={resolved.reason}")
            return 0
        if args.command == "download-st-sdk":
            results = run_stm32_sdk_download(
                sdk_root=Path(args.sdk_root),
                chip_data_root=Path(args.chip_data_root),
                families=args.families,
                include_chip_data=not args.no_chip_data,
                include_cmsis_svd=args.include_cmsis_svd,
                fix_submodules=args.fix_submodules,
                keep_git=args.keep_git,
                dry_run=args.dry_run,
            )
            for result in results:
                suffix = f" ({result.message})" if result.message else ""
                print(f"[{result.status}] {result.name}: {result.target}{suffix}")
            print(f"summary={summarize_results(results)}")
            return 1 if has_failures(results) else 0
        if args.command == "fix-st-sdk-submodules":
            results = fix_st_sdk_submodules(
                Path(args.sdk_root),
                families=args.families,
                keep_git=args.keep_git,
                dry_run=args.dry_run,
            )
            for result in results:
                suffix = f" ({result.message})" if result.message else ""
                print(f"[{result.status}] {result.name}: {result.target}{suffix}")
            print(f"summary={summarize_results(results)}")
            return 1 if has_failures(results) else 0
        if args.command == "web":
            release_owned_web_port(args.host, args.port, Path.cwd())
            run_web_server(
                host=args.host,
                port=args.port,
                catalog_path=Path(args.catalog),
                config_path=Path(args.config),
                output_dir=Path(args.output_dir),
                user_file_root=Path(args.user_file_root),
                manual_root=Path(args.manual_root),
            )
            return 0
        if args.command == "opencode-tool":
            return _run_opencode_tool(args)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 1


def _run_opencode_tool(args: argparse.Namespace) -> int:
    if args.tool_command == "project-context":
        cwd = Path(args.cwd).resolve()
        workspace = _infer_workspace_from_cwd(cwd)
        if not workspace:
            print(dumps_pretty({"tool": "project-context", "status": "missing_workspace", "cwd": str(cwd)}))
            return 2
        context = refresh_project_context(workspace)
        facts = hardware_facts(workspace)
        payload = {
            "tool": "project-context",
            "status": "ok",
            "cwd": str(cwd),
            "workspace": str(workspace.root),
            "context_digest": context.get("digest"),
            "context_generated_at": context.get("generated_at"),
            "platform": context.get("platform", {}),
            "project_base": context.get("project_base", {}),
            "cubemx_ioc_summary": context.get("cubemx_ioc_summary", {}),
            "parsed_artifacts": context.get("parsed_artifacts", []),
            "hardware_facts": facts,
            "recommended_files": [
                ".embedded_agent_codegen/context/manifest.json",
                ".embedded_agent_codegen/context/requirements.md",
                ".embedded_agent_codegen/context/board_profile.json",
                ".embedded_agent_codegen/context/pin_map.json",
                ".embedded_agent_codegen/context/hardware_knowledge.md",
                ".embedded_agent_codegen/context/selected_manuals.md",
                ".embedded_agent_codegen/context/project_context.json",
                "embedded_agent.mk",
            ],
            "workspace_source_files": [
                "requirements.md",
                "output/analysis/board_profile.json",
                "output/analysis/pin_map.json",
                "output/analysis/hardware_knowledge.md",
                "derived/selected_manuals.md",
                "project_context.json",
            ],
        }
        text = dumps_pretty(payload)
        if len(text) > max(1000, args.max_chars):
            text = text[: max(1000, args.max_chars)] + "\n...[embedded-agent project-context truncated]...\n"
        print(text)
        return 0

    if args.tool_command == "ensure-overlay":
        cwd = Path(args.cwd).resolve()
        written = ensure_embedded_agent_build_overlay(cwd)
        print(
            dumps_pretty(
                {
                    "tool": "ensure-overlay",
                    "status": "ok",
                    "cwd": str(cwd),
                    "written": [str(path.relative_to(cwd)) if path.is_relative_to(cwd) else str(path) for path in written],
                    "embedded_agent_mk": str(cwd / "embedded_agent.mk"),
                    "message": "已确认 embedded_agent.mk 存在，并已让 Makefile/CMakeLists.txt 接入 overlay。",
                }
            )
        )
        return 0

    if args.tool_command == "manual-search":
        cwd = Path(args.cwd).resolve()
        manual_root = Path(args.manual_root).resolve()
        manual_ids = [str(item).strip() for item in args.manual_id if str(item).strip()]
        workspace = _infer_workspace_from_cwd(cwd)
        if manual_ids:
            results = search_manual_chunks(
                manual_root,
                manual_ids,
                args.query,
                limit=max(1, args.limit),
                max_chars=max(1000, args.max_chars),
            )
        elif workspace:
            results = search_project_manuals(
                workspace,
                manual_root,
                args.query,
                limit=max(1, args.limit),
                max_chars=max(1000, args.max_chars),
            )
        else:
            results = []
        print(
            dumps_pretty(
                {
                    "tool": "manual-search",
                    "status": "ok",
                    "cwd": str(cwd),
                    "workspace": str(workspace.root) if workspace else "",
                    "query": args.query,
                    "count": len(results),
                    "results": results,
                }
            )
        )
        return 0

    if args.tool_command == "build":
        cwd = Path(args.cwd).resolve()
        report_path = _opencode_tool_report_path(cwd, "build")
        report = run_make_target(
            "opencode_build",
            CommandConfig(args.build_command, timeout_seconds=max(1, args.timeout)),
            cwd,
            report_path,
        )
        payload = _read_json(report.path)
        _sync_workspace_report(cwd, report.path, "build")
        print(dumps_pretty({"tool": "build", "report": str(report.path), **payload}))
        return 0 if report.status == "passed" else 2

    if args.tool_command == "flash":
        cwd = Path(args.cwd).resolve()
        report_path = _opencode_tool_report_path(cwd, "flash")
        report = run_make_target(
            "opencode_flash",
            CommandConfig(args.flash_command, timeout_seconds=max(1, args.timeout)),
            cwd,
            report_path,
        )
        payload = _read_json(report.path)
        _sync_workspace_report(cwd, report.path, "flash")
        print(dumps_pretty({"tool": "flash", "report": str(report.path), **payload}))
        return 0 if report.status == "passed" else 2

    if args.tool_command == "quality-gates":
        cwd = Path(args.cwd).resolve()
        payload = _run_quality_gates(cwd, max(1, args.timeout))
        _sync_workspace_payload(cwd, payload, "static_quality")
        print(dumps_pretty(payload))
        return 0 if payload["status"] == "passed" else 2

    if args.tool_command == "serial-capture":
        cwd = Path(args.cwd).resolve()
        report_path = _opencode_tool_report_path(cwd, "serial_capture")
        config = SerialDebugConfig(
            enabled=True,
            port=args.port,
            baud=args.baud,
            capture_seconds=max(0.1, args.seconds),
            max_bytes=max(1, args.max_bytes),
        )
        reset_command = (
            CommandConfig(args.reset_command, timeout_seconds=max(1, args.reset_timeout))
            if str(args.reset_command or "").strip()
            else None
        )
        report = (
            capture_serial_debug_after_reset(config, cwd, report_path, reset_command=reset_command)
            if reset_command
            else capture_serial_debug(config, cwd, report_path)
        )
        payload = _read_json(report.path)
        _sync_workspace_report(cwd, report.path, "serial_debug")
        print(dumps_pretty({"tool": "serial-capture", "report": str(report.path), **payload}))
        return 0 if report.status in {"captured", "no_data", "missing"} else 2

    if args.tool_command == "runtime-validate":
        cwd = Path(args.cwd).resolve()
        payload = _run_runtime_validate(args, cwd)
        print(dumps_pretty(payload))
        return 0 if payload["status"] == "passed" else 2

    raise ValueError(f"unknown opencode tool command: {args.tool_command}")


def _opencode_tool_report_path(cwd: Path, name: str) -> Path:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    return cwd / ".embedded_agent_tools" / "reports" / f"{name}_{stamp}.json"


def _run_runtime_validate(args: argparse.Namespace, cwd: Path) -> dict:
    reports: dict[str, dict] = {}
    if not args.no_flash:
        flash_report_path = _opencode_tool_report_path(cwd, "flash")
        flash_report = run_make_target(
            "opencode_flash",
            CommandConfig(args.flash_command, timeout_seconds=max(1, args.flash_timeout)),
            cwd,
            flash_report_path,
        )
        _sync_workspace_report(cwd, flash_report.path, "flash")
        reports["flash"] = _read_json(flash_report.path)
        if flash_report.status != "passed":
            return {
                "tool": "runtime-validate",
                "status": "failed",
                "failed_step": "flash",
                "cwd": str(cwd),
                "reports": reports,
            }

    capture_seconds = max(10.0 if args.interaction == "button" else 0.1, float(args.seconds))
    serial_report_path = _opencode_tool_report_path(cwd, "serial_capture")
    serial_config = SerialDebugConfig(
        enabled=True,
        port=args.port,
        baud=args.baud,
        capture_seconds=capture_seconds,
        max_bytes=max(1, args.max_bytes),
    )
    reset_command = (
        CommandConfig(args.reset_command, timeout_seconds=max(1, args.reset_timeout))
        if str(args.reset_command or "").strip()
        else None
    )
    serial_report = capture_serial_debug_after_reset(
        serial_config,
        cwd,
        serial_report_path,
        reset_command=reset_command,
    )
    _sync_workspace_report(cwd, serial_report.path, "serial_debug")
    reports["serial_debug"] = _read_json(serial_report.path)

    required_events = [str(item).strip() for item in args.required_event if str(item).strip()]
    if not required_events:
        required_events = ["[BOOT]", "[INIT]", "[STATE]"]
    runtime_report_path = _opencode_tool_report_path(cwd, "runtime_log_gate")
    runtime_report = run_runtime_log_gate(
        serial_report.path,
        runtime_report_path,
        required_events=tuple(dict.fromkeys(required_events)),
    )
    _sync_workspace_report(cwd, runtime_report.path, "runtime_log_gate")
    reports["runtime_log_gate"] = _read_json(runtime_report.path)

    status = "passed" if serial_report.status == "captured" and runtime_report.status == "passed" else "failed"
    return {
        "tool": "runtime-validate",
        "status": status,
        "cwd": str(cwd),
        "interaction": args.interaction,
        "instruction": _interaction_instruction(args.interaction, capture_seconds),
        "reports": reports,
    }


def _interaction_instruction(interaction: str, seconds: float) -> str:
    if interaction == "button":
        return f"调用本工具前应先提示用户：请在接下来的 {int(seconds)} 秒内按下并松开用户按键。"
    return "自动烧录、复位并采集串口日志。"


def _sync_workspace_report(cwd: Path, report_path: Path, report_name: str) -> None:
    workspace = _infer_workspace_from_cwd(cwd)
    if not workspace or not report_path.exists():
        return
    target = latest_report_path(workspace.output_dir, report_name)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(report_path, target)


def _sync_workspace_payload(cwd: Path, payload: dict, report_name: str) -> None:
    workspace = _infer_workspace_from_cwd(cwd)
    if not workspace:
        return
    target = latest_report_path(workspace.output_dir, report_name)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(dumps_pretty(payload), encoding="utf-8")


def _run_quality_gates(cwd: Path, timeout_seconds: int) -> dict:
    repo_root = Path(__file__).resolve().parent.parent
    reports_dir = cwd / ".embedded_agent_tools" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    gates = [
        ("source", "check_forbidden_patterns.py"),
        ("gpio_interaction", "check_gpio_interaction.py"),
        ("serial_protocol", "check_serial_protocol.py"),
        ("makefile", "check_makefile_sources.py"),
        ("resource", "check_resource_budget.py"),
        ("low_power", "check_low_power_rules.py"),
        ("rtos", "check_rtos_rules.py"),
    ]
    marker = _read_json(cwd / ".embedded_template.json")
    if marker.get("source") == "cubemx_project" or list(cwd.glob("*.ioc")):
        gates.insert(0, ("cubemx", "check_cubemx_project.py"))
    results = []
    for name, script_name in gates:
        out_path = reports_dir / f"{name}_gate_{stamp}.json"
        script_path = repo_root / "scripts" / script_name
        try:
            proc = subprocess.run(
                [sys.executable, str(script_path), str(cwd), "--out", str(out_path)],
                cwd=repo_root,
                text=True,
                capture_output=True,
                timeout=timeout_seconds,
                check=False,
            )
            report = _read_json(out_path)
            results.append(
                {
                    "name": name,
                    "script": script_name,
                    "status": "passed" if proc.returncode == 0 else "failed",
                    "exit_code": proc.returncode,
                    "report": str(out_path),
                    "summary": report,
                    "stderr": proc.stderr.strip()[:4000],
                }
            )
        except subprocess.TimeoutExpired as exc:
            results.append(
                {
                    "name": name,
                    "script": script_name,
                    "status": "failed",
                    "exit_code": None,
                    "report": str(out_path),
                    "summary": {"ok": False, "error": f"gate timeout after {timeout_seconds}s"},
                    "stderr": str(exc)[:4000],
                }
            )
    status = "passed" if all(item["status"] == "passed" for item in results) else "failed"
    return {
        "tool": "quality-gates",
        "status": status,
        "cwd": str(cwd),
        "reports_dir": str(reports_dir),
        "gates": results,
    }


def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"status": "failed", "error": str(exc), "path": str(path)}


def _infer_workspace_from_cwd(cwd: Path):
    current = cwd.resolve()
    for path in (current, *current.parents):
        if path.name == "output" and path.parent.name:
            user_file_root = path.parent.parent
            if user_file_root.name == "user_file":
                return workspace_for(user_file_root, path.parent.name)
        if (path / "project.json").exists() and (path / "output").exists():
            return workspace_for(path.parent, path.name)
    return None
