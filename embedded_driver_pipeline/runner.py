from __future__ import annotations

import json
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from .config import CommandConfig
from .json_tools import dumps_pretty


WARNING_RE = re.compile(r"(^|[\s:/\\])warning[:\s]", re.IGNORECASE)
ERROR_RE = re.compile(r"(^|[\s:/\\])error[:\s]", re.IGNORECASE)


@dataclass(frozen=True)
class CommandReport:
    path: Path
    status: str
    returncode: int
    warnings: int
    errors: int


def run_make_target(name: str, command: CommandConfig, cwd: Path, report_path: Path) -> CommandReport:
    started = time.time()
    try:
        completed = subprocess.run(
            command.command,
            cwd=cwd,
            shell=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=command.timeout_seconds,
        )
        stdout = completed.stdout
        stderr = completed.stderr
        returncode = completed.returncode
    except subprocess.TimeoutExpired as exc:
        stdout = _as_text(exc.stdout)
        stderr = _as_text(exc.stderr) + f"\ncommand timed out after {command.timeout_seconds}s"
        returncode = 124
    elapsed = time.time() - started
    combined = f"{stdout}\n{stderr}"
    warnings = len(WARNING_RE.findall(combined))
    errors = len(ERROR_RE.findall(combined))
    status = "passed" if returncode == 0 and warnings == 0 and errors == 0 else "failed"
    report = {
        "target": name,
        "command": command.command,
        "cwd": str(cwd),
        "status": status,
        "returncode": returncode,
        "warnings": warnings,
        "errors": errors,
        "elapsed_seconds": round(elapsed, 3),
        "stdout": stdout,
        "stderr": stderr,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(dumps_pretty(report), encoding="utf-8")
    return CommandReport(
        path=report_path,
        status=status,
        returncode=returncode,
        warnings=warnings,
        errors=errors,
    )


def make_repair_context(project_dir: Path, reports: list[Path], output_path: Path) -> Path:
    payload = {
        "project_dir": str(project_dir),
        "reports": [json.loads(path.read_text(encoding="utf-8")) for path in reports if path.exists()],
        "instruction": (
            "Edit the existing local STM32 project incrementally. Return only complete files that must change "
            "in fenced file blocks. Keep already working files unless the report proves they are involved."
        ),
    }
    output_path.write_text(dumps_pretty(payload), encoding="utf-8")
    return output_path


def _as_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value
