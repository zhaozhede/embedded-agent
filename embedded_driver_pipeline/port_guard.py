from __future__ import annotations

import os
import re
import signal
import socket
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PortOwner:
    pid: int
    command: str
    cwd: str


def release_owned_web_port(host: str, port: int, project_root: Path, *, timeout_seconds: float = 2.5) -> list[PortOwner]:
    """Release this project's previous web server on host:port.

    The guard is intentionally conservative: it only terminates listeners whose
    command line looks like this package's web server and whose cwd is the
    current project root. Other listeners are reported and left untouched.
    """
    if _can_bind(host, port):
        return []

    owners = _listeners_on_port(port)
    owned = [owner for owner in owners if _is_owned_web_process(owner, project_root)]
    foreign = [owner for owner in owners if owner not in owned]
    if not owned:
        detail = _owners_detail(foreign or owners)
        raise RuntimeError(
            f"端口 {host}:{port} 已被占用，且不是当前项目启动的 Web 服务，已停止自动解除。\n{detail}\n"
            f"请手动关闭该进程，或使用 WEB_PORT=其它端口 make web。"
        )

    for owner in owned:
        print(f"[web-guard] 发现旧 Web 服务占用 {host}:{port}: pid={owner.pid}", flush=True)
        _terminate(owner.pid, signal.SIGTERM)

    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        if _can_bind(host, port):
            print(f"[web-guard] 已释放 {host}:{port}", flush=True)
            return owned
        time.sleep(0.1)

    for owner in owned:
        if _pid_exists(owner.pid):
            print(f"[web-guard] 旧 Web 服务未及时退出，强制结束: pid={owner.pid}", flush=True)
            _terminate(owner.pid, signal.SIGKILL)

    deadline = time.time() + 1.0
    while time.time() < deadline:
        if _can_bind(host, port):
            print(f"[web-guard] 已释放 {host}:{port}", flush=True)
            return owned
        time.sleep(0.1)

    detail = _owners_detail(_listeners_on_port(port))
    raise RuntimeError(f"端口 {host}:{port} 仍被占用，无法安全释放。\n{detail}")


def _can_bind(host: str, port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((host, port))
    except OSError:
        return False
    return True


def _listeners_on_port(port: int) -> list[PortOwner]:
    owners = _listeners_from_ss(port)
    return owners or _listeners_from_lsof(port)


def _listeners_from_ss(port: int) -> list[PortOwner]:
    try:
        completed = subprocess.run(
            ["ss", "-ltnp"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    owners: list[PortOwner] = []
    for line in completed.stdout.splitlines():
        if f":{port} " not in line and not line.rstrip().endswith(f":{port}"):
            continue
        for pid_text in re.findall(r"pid=(\d+)", line):
            owner = _owner_for_pid(int(pid_text))
            if owner and owner not in owners:
                owners.append(owner)
    return owners


def _listeners_from_lsof(port: int) -> list[PortOwner]:
    try:
        completed = subprocess.run(
            ["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    owners: list[PortOwner] = []
    for line in completed.stdout.splitlines():
        if not line.strip().isdigit():
            continue
        owner = _owner_for_pid(int(line.strip()))
        if owner and owner not in owners:
            owners.append(owner)
    return owners


def _owner_for_pid(pid: int) -> PortOwner | None:
    if pid == os.getpid():
        return None
    proc = Path("/proc") / str(pid)
    cmdline_path = proc / "cmdline"
    try:
        raw = cmdline_path.read_bytes()
    except OSError:
        return None
    command = " ".join(part for part in raw.decode("utf-8", errors="replace").split("\0") if part)
    cwd = ""
    try:
        cwd = str((proc / "cwd").resolve())
    except OSError:
        pass
    return PortOwner(pid=pid, command=command, cwd=cwd)


def _is_owned_web_process(owner: PortOwner, project_root: Path) -> bool:
    command = owner.command
    if "embedded_driver_pipeline" not in command or " web" not in f" {command} ":
        return False
    try:
        return Path(owner.cwd).resolve() == project_root.resolve()
    except OSError:
        return False


def _terminate(pid: int, sig: signal.Signals) -> None:
    try:
        os.kill(pid, sig)
    except ProcessLookupError:
        return
    except PermissionError as exc:
        raise RuntimeError(f"没有权限结束占用端口的进程 pid={pid}") from exc


def _pid_exists(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _owners_detail(owners: list[PortOwner]) -> str:
    if not owners:
        return "未能识别占用进程。"
    lines = ["占用进程："]
    for owner in owners:
        lines.append(f"- pid={owner.pid}, cwd={owner.cwd or '-'}, cmd={owner.command or '-'}")
    return "\n".join(lines)
