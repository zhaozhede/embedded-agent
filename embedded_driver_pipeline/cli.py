from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import ProjectConfig
from .pipeline import run_pipeline
from .sdk_indexer import index_sdk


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
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 1
