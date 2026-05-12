from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ManualParseResult:
    output_dir: Path
    chunks: tuple[dict[str, Any], ...]
    summary: dict[str, Any]


def parse_manual_pdf_to_dir(
    pdf_path: Path,
    output_dir: Path,
    data_dir: Path,
    *,
    force: bool = False,
    use_vision: bool = True,
    timeout_seconds: int = 1800,
) -> ManualParseResult:
    parser_root = local_parser_root()
    if not parser_root.exists():
        raise FileNotFoundError(f"local manual parser not found: {parser_root}")

    python = parser_root / ".venv" / "bin" / "python"
    if not python.exists():
        python = Path(sys.executable)

    env = os.environ.copy()
    env.setdefault("OPEN_BROWSER", "false")
    env["DATA_DIR"] = str(data_dir.resolve())
    if not env.get("KIMI_API_KEY") and env.get("MOONSHOT_API_KEY"):
        env["KIMI_API_KEY"] = env["MOONSHOT_API_KEY"]

    output_dir.mkdir(parents=True, exist_ok=True)
    command = [
        str(python),
        "-m",
        "app.cli",
        "parse",
        "--input",
        str(pdf_path.resolve()),
        "--out-dir",
        str(output_dir.resolve()),
    ]
    if force:
        command.append("--force")
    if not use_vision:
        command.append("--no-vision")

    completed = subprocess.run(
        command,
        cwd=parser_root,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout_seconds,
    )
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip()
        raise RuntimeError(f"manual parser failed for {pdf_path.name}: {detail}")
    return read_manual_outputs(output_dir)


def read_manual_outputs(output_dir: Path) -> ManualParseResult:
    chunks: list[dict[str, Any]] = []
    chunks_path = output_dir / "chunks.jsonl"
    if chunks_path.exists():
        for index, line in enumerate(chunks_path.read_text(encoding="utf-8", errors="ignore").splitlines()):
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = str(raw.get("text", "")).strip()
            if not text:
                continue
            chunks.append(
                {
                    "id": raw.get("chunk_id") or f"manual:chunk:{index}",
                    "page": raw.get("page_start"),
                    "title": raw.get("section_title") or _title_from_text(text),
                    "text": text,
                    "chunk_type": raw.get("chunk_type", "text"),
                    "metadata": raw.get("metadata", {}),
                }
            )

    summary_path = output_dir / "manual_parse_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
    return ManualParseResult(output_dir=output_dir, chunks=tuple(chunks), summary=summary)


def local_parser_root() -> Path:
    return Path(__file__).resolve().parents[1] / "local-ai-pdf-parser"


def _title_from_text(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line:
            return line[:120]
    return ""
