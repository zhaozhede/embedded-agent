from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GitEvent:
    action: str
    message: str
    returncode: int
    stdout: str
    stderr: str


def ensure_project_repo(project_dir: Path) -> GitEvent:
    project_dir.mkdir(parents=True, exist_ok=True)
    if not (project_dir / ".git").exists():
        event = _git(project_dir, "init")
        if event.returncode != 0:
            return event
    _git(project_dir, "config", "user.name", "embedded-agent")
    _git(project_dir, "config", "user.email", "embedded-agent@local")
    return GitEvent("init", "local git repository is ready", 0, "", "")


def checkout_project_branch(project_dir: Path, branch_name: str) -> GitEvent:
    ensure_project_repo(project_dir)
    branch = sanitize_branch_name(branch_name)
    return _git(project_dir, "checkout", "-B", branch)


def commit_project_milestone(project_dir: Path, message: str) -> GitEvent:
    ensure_project_repo(project_dir)
    _git(project_dir, "add", ".")
    staged = _git(project_dir, "diff", "--cached", "--quiet")
    if staged.returncode == 0:
        return GitEvent("commit", "no changes to commit", 0, "", "")
    return _git(project_dir, "commit", "-m", message)


def sanitize_branch_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._/-]+", "-", value.strip())
    cleaned = cleaned.strip("/.-")
    return cleaned or "work"


def _git(project_dir: Path, *args: str) -> GitEvent:
    completed = subprocess.run(
        ("git", *args),
        cwd=project_dir,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return GitEvent(
        action=args[0] if args else "git",
        message=" ".join(args),
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )
