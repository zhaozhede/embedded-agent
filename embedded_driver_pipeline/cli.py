from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import ProjectConfig
from .pipeline import run_pipeline
from .port_guard import release_owned_web_port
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
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 1
