from __future__ import annotations

import configparser
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence


RunCommand = Callable[[Sequence[str]], int]

ST_GITHUB_BASE = "https://github.com/STMicroelectronics"


@dataclass(frozen=True)
class RepoSpec:
    family: str
    name: str
    url: str


@dataclass(frozen=True)
class DownloadResult:
    name: str
    target: Path
    status: str
    message: str = ""


ST_SDK_REPOS: tuple[RepoSpec, ...] = (
    RepoSpec("F0", "STM32CubeF0", f"{ST_GITHUB_BASE}/STM32CubeF0.git"),
    RepoSpec("F1", "STM32CubeF1", f"{ST_GITHUB_BASE}/STM32CubeF1.git"),
    RepoSpec("F2", "STM32CubeF2", f"{ST_GITHUB_BASE}/STM32CubeF2.git"),
    RepoSpec("F3", "STM32CubeF3", f"{ST_GITHUB_BASE}/STM32CubeF3.git"),
    RepoSpec("F4", "STM32CubeF4", f"{ST_GITHUB_BASE}/STM32CubeF4.git"),
    RepoSpec("F7", "STM32CubeF7", f"{ST_GITHUB_BASE}/STM32CubeF7.git"),
    RepoSpec("G0", "STM32CubeG0", f"{ST_GITHUB_BASE}/STM32CubeG0.git"),
    RepoSpec("G4", "STM32CubeG4", f"{ST_GITHUB_BASE}/STM32CubeG4.git"),
    RepoSpec("H5", "STM32CubeH5", f"{ST_GITHUB_BASE}/STM32CubeH5.git"),
    RepoSpec("H7", "STM32CubeH7", f"{ST_GITHUB_BASE}/STM32CubeH7.git"),
    RepoSpec("L0", "STM32CubeL0", f"{ST_GITHUB_BASE}/STM32CubeL0.git"),
    RepoSpec("L1", "STM32CubeL1", f"{ST_GITHUB_BASE}/STM32CubeL1.git"),
    RepoSpec("L4", "STM32CubeL4", f"{ST_GITHUB_BASE}/STM32CubeL4.git"),
    RepoSpec("L4+", "STM32CubeL4Plus", f"{ST_GITHUB_BASE}/STM32CubeL4Plus.git"),
    RepoSpec("L5", "STM32CubeL5", f"{ST_GITHUB_BASE}/STM32CubeL5.git"),
    RepoSpec("U5", "STM32CubeU5", f"{ST_GITHUB_BASE}/STM32CubeU5.git"),
    RepoSpec("WB", "STM32CubeWB", f"{ST_GITHUB_BASE}/STM32CubeWB.git"),
    RepoSpec("WL", "STM32CubeWL", f"{ST_GITHUB_BASE}/STM32CubeWL.git"),
    RepoSpec("MP1", "STM32CubeMP1", f"{ST_GITHUB_BASE}/STM32CubeMP1.git"),
)

CHIP_DATA_REPOS: tuple[RepoSpec, ...] = (
    RepoSpec("F0", "cmsis-device-f0", f"{ST_GITHUB_BASE}/cmsis-device-f0.git"),
    RepoSpec("F1", "cmsis-device-f1", f"{ST_GITHUB_BASE}/cmsis-device-f1.git"),
    RepoSpec("F2", "cmsis-device-f2", f"{ST_GITHUB_BASE}/cmsis-device-f2.git"),
    RepoSpec("F3", "cmsis-device-f3", f"{ST_GITHUB_BASE}/cmsis-device-f3.git"),
    RepoSpec("F4", "cmsis-device-f4", f"{ST_GITHUB_BASE}/cmsis-device-f4.git"),
    RepoSpec("F7", "cmsis-device-f7", f"{ST_GITHUB_BASE}/cmsis-device-f7.git"),
    RepoSpec("G0", "cmsis-device-g0", f"{ST_GITHUB_BASE}/cmsis-device-g0.git"),
    RepoSpec("G4", "cmsis-device-g4", f"{ST_GITHUB_BASE}/cmsis-device-g4.git"),
    RepoSpec("H5", "cmsis-device-h5", f"{ST_GITHUB_BASE}/cmsis-device-h5.git"),
    RepoSpec("H7", "cmsis-device-h7", f"{ST_GITHUB_BASE}/cmsis-device-h7.git"),
    RepoSpec("L0", "cmsis-device-l0", f"{ST_GITHUB_BASE}/cmsis-device-l0.git"),
    RepoSpec("L1", "cmsis-device-l1", f"{ST_GITHUB_BASE}/cmsis-device-l1.git"),
    RepoSpec("L4", "cmsis-device-l4", f"{ST_GITHUB_BASE}/cmsis-device-l4.git"),
    RepoSpec("L5", "cmsis-device-l5", f"{ST_GITHUB_BASE}/cmsis-device-l5.git"),
    RepoSpec("U5", "cmsis-device-u5", f"{ST_GITHUB_BASE}/cmsis-device-u5.git"),
    RepoSpec("WB", "cmsis-device-wb", f"{ST_GITHUB_BASE}/cmsis-device-wb.git"),
    RepoSpec("WL", "cmsis-device-wl", f"{ST_GITHUB_BASE}/cmsis-device-wl.git"),
    RepoSpec("MP1", "cmsis-device-mp1", f"{ST_GITHUB_BASE}/cmsis-device-mp1.git"),
)

OPEN_PIN_DATA_REPO = RepoSpec(
    "ALL",
    "STM32_open_pin_data",
    f"{ST_GITHUB_BASE}/STM32_open_pin_data.git",
)
CMSIS_SVD_REPO = RepoSpec(
    "ALL",
    "cmsis-svd",
    "https://github.com/posborne/cmsis-svd.git",
)


def run_stm32_sdk_download(
    *,
    sdk_root: Path,
    chip_data_root: Path,
    families: str | Iterable[str] = "F1",
    include_chip_data: bool = True,
    include_cmsis_svd: bool = False,
    fix_submodules: bool = False,
    keep_git: bool = False,
    dry_run: bool = False,
    runner: RunCommand | None = None,
) -> list[DownloadResult]:
    selected_families = parse_families(families, _families_of(ST_SDK_REPOS))
    run = runner or _run_command
    results: list[DownloadResult] = []

    for repo in _select_repos(ST_SDK_REPOS, selected_families):
        results.append(
            clone_or_skip(
                repo.url,
                sdk_root / repo.name,
                repo.name,
                recurse_submodules=True,
                keep_git=keep_git,
                dry_run=dry_run,
                runner=run,
            )
        )

    if include_chip_data:
        chip_selector = ["L4" if family == "L4+" else family for family in selected_families]
        chip_families = parse_families(chip_selector, _families_of(CHIP_DATA_REPOS))
        results.append(
            clone_or_skip(
                OPEN_PIN_DATA_REPO.url,
                chip_data_root / OPEN_PIN_DATA_REPO.name,
                OPEN_PIN_DATA_REPO.name,
                keep_git=keep_git,
                dry_run=dry_run,
                runner=run,
            )
        )
        for repo in _select_repos(CHIP_DATA_REPOS, chip_families):
            results.append(
                clone_or_skip(
                    repo.url,
                    chip_data_root / repo.name,
                    repo.name,
                    keep_git=keep_git,
                    dry_run=dry_run,
                    runner=run,
                )
            )
        if include_cmsis_svd:
            results.append(
                clone_or_skip(
                    CMSIS_SVD_REPO.url,
                    chip_data_root / CMSIS_SVD_REPO.name,
                    CMSIS_SVD_REPO.name,
                    keep_git=keep_git,
                    dry_run=dry_run,
                    runner=run,
                )
            )
        write_chip_data_readme(chip_data_root, dry_run=dry_run)

    if fix_submodules:
        results.extend(
            fix_st_sdk_submodules(
                sdk_root,
                families=selected_families,
                keep_git=keep_git,
                dry_run=dry_run,
                runner=run,
            )
        )

    return results


def fix_st_sdk_submodules(
    sdk_root: Path,
    *,
    families: str | Iterable[str] = "all",
    keep_git: bool = False,
    dry_run: bool = False,
    runner: RunCommand | None = None,
    temp_root: Path | None = None,
) -> list[DownloadResult]:
    run = runner or _run_command
    sdk_root = sdk_root.resolve()
    selected_families = set(parse_families(families, _families_of(ST_SDK_REPOS)))
    results: list[DownloadResult] = []

    if not sdk_root.exists():
        return [DownloadResult("STM32Cube submodules", sdk_root, "skipped", "SDK 目录不存在")]

    with _temporary_directory(temp_root) as tmp_dir:
        for sdk_dir in sorted(sdk_root.glob("STM32Cube*")):
            if not sdk_dir.is_dir():
                continue
            sdk_family = _sdk_family_from_dir(sdk_dir)
            if sdk_family not in selected_families:
                continue
            gitmodules = sdk_dir / ".gitmodules"
            if not gitmodules.exists():
                results.append(DownloadResult(sdk_dir.name, sdk_dir, "skipped", "没有 .gitmodules"))
                continue
            for submodule in _read_gitmodules(gitmodules):
                sub_path = submodule["path"]
                sub_url = _normalise_submodule_url(submodule["url"])
                target = sdk_dir / sub_path
                if _has_content(target):
                    results.append(DownloadResult(f"{sdk_dir.name}:{sub_path}", target, "skipped", "子模块已存在"))
                    continue
                tmp_target = tmp_dir / _safe_name(f"{sdk_dir.name}_{sub_path}")
                if tmp_target.exists():
                    shutil.rmtree(tmp_target)
                result = clone_or_skip(
                    sub_url,
                    tmp_target,
                    f"{sdk_dir.name}:{sub_path}",
                    keep_git=keep_git,
                    dry_run=dry_run,
                    runner=run,
                )
                if result.status == "ok":
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if target.exists():
                        shutil.rmtree(target)
                    shutil.move(str(tmp_target), str(target))
                    results.append(DownloadResult(result.name, target, "ok", "子模块已修复"))
                elif result.status == "planned":
                    results.append(DownloadResult(result.name, target, "planned", f"将克隆 {sub_url}"))
                else:
                    results.append(DownloadResult(result.name, target, result.status, result.message))
    return results


def parse_families(families: str | Iterable[str], available: Iterable[str]) -> list[str]:
    ordered_available = list(dict.fromkeys(_normalise_family(item) for item in available))
    if isinstance(families, str):
        raw_items = [item for item in re.split(r"[,\s]+", families.strip()) if item]
    else:
        raw_items = [str(item) for item in families if str(item).strip()]
    if not raw_items:
        raise ValueError("至少要指定一个 STM32 系列，例如 F1 或 all")
    if any(item.strip().lower() in {"all", "*"} for item in raw_items):
        return ordered_available

    selected: list[str] = []
    invalid: list[str] = []
    for raw in raw_items:
        family = _normalise_family(raw)
        if family not in ordered_available:
            invalid.append(raw)
            continue
        if family not in selected:
            selected.append(family)
    if invalid:
        valid = ", ".join(ordered_available)
        raise ValueError(f"未知 STM32 系列: {', '.join(invalid)}；可选: {valid}")
    return selected


def clone_or_skip(
    url: str,
    target: Path,
    name: str,
    *,
    recurse_submodules: bool = False,
    keep_git: bool = False,
    dry_run: bool = False,
    runner: RunCommand | None = None,
) -> DownloadResult:
    target = target.resolve()
    if _has_content(target):
        return DownloadResult(name, target, "skipped", "已存在")

    command = ["git", "clone", "--depth", "1"]
    if recurse_submodules:
        command.append("--recurse-submodules")
    command.extend([url, str(target)])

    if dry_run:
        return DownloadResult(name, target, "planned", " ".join(command))

    target.parent.mkdir(parents=True, exist_ok=True)
    run = runner or _run_command
    return_code = run(command)
    if return_code != 0:
        return DownloadResult(name, target, "failed", f"git clone 返回 {return_code}")

    if not keep_git:
        _remove_git_metadata(target)
    return DownloadResult(name, target, "ok", "下载完成")


def write_chip_data_readme(chip_data_root: Path, *, dry_run: bool = False) -> None:
    if dry_run:
        return
    chip_data_root.mkdir(parents=True, exist_ok=True)
    (chip_data_root / "README.md").write_text(
        """# STM32 Chip Hardware Data

该目录由主项目的 `download-st-sdk` 命令维护，保存芯片目录构建需要的本地数据。

## 数据来源

- `STM32_open_pin_data`: ST 官方引脚、封装和复用功能数据。
- `cmsis-device-*`: ST 官方 CMSIS 设备头文件、SVD 和启动代码。
- `cmsis-svd`: 可选第三方 SVD 集合，仅在传入 `--include-cmsis-svd` 时下载。

## 常用命令

```bash
make download-st-sdk ST_SDK_FAMILIES=F1
make st-catalog
```
""",
        encoding="utf-8",
    )


def summarize_results(results: Iterable[DownloadResult]) -> str:
    counts: dict[str, int] = {}
    for result in results:
        counts[result.status] = counts.get(result.status, 0) + 1
    if not counts:
        return "无下载任务"
    order = ["ok", "skipped", "planned", "failed"]
    parts = [f"{status}={counts[status]}" for status in order if status in counts]
    return ", ".join(parts)


def has_failures(results: Iterable[DownloadResult]) -> bool:
    return any(result.status == "failed" for result in results)


def _run_command(command: Sequence[str]) -> int:
    print(f"[sdk] {' '.join(command)}", flush=True)
    return subprocess.run(list(command), check=False).returncode


def _select_repos(repos: Iterable[RepoSpec], families: Iterable[str]) -> list[RepoSpec]:
    selected = set(families)
    return [repo for repo in repos if repo.family in selected]


def _families_of(repos: Iterable[RepoSpec]) -> list[str]:
    return [repo.family for repo in repos]


def _sdk_family_from_dir(sdk_dir: Path) -> str | None:
    for repo in ST_SDK_REPOS:
        if sdk_dir.name == repo.name:
            return repo.family
    return None


def _normalise_family(value: str) -> str:
    item = value.strip().upper()
    item = item.removeprefix("STM32")
    item = item.replace("PLUS", "+")
    item = item.replace("_", "")
    if item == "L4+":
        return item
    return item


def _has_content(path: Path) -> bool:
    return path.exists() and any(path.iterdir()) if path.is_dir() else path.exists()


def _remove_git_metadata(target: Path) -> None:
    if not target.exists():
        return
    for git_path in sorted(target.rglob(".git"), reverse=True):
        if git_path.is_dir():
            shutil.rmtree(git_path)
        elif git_path.exists():
            git_path.unlink()


def _read_gitmodules(path: Path) -> list[dict[str, str]]:
    parser = configparser.ConfigParser()
    parser.read(path, encoding="utf-8")
    submodules: list[dict[str, str]] = []
    for section in parser.sections():
        sub_path = parser.get(section, "path", fallback="").strip()
        sub_url = parser.get(section, "url", fallback="").strip()
        if sub_path and sub_url:
            submodules.append({"path": sub_path, "url": sub_url})
    return submodules


def _normalise_submodule_url(url: str) -> str:
    stripped = url.strip()
    if stripped.startswith("../"):
        return f"{ST_GITHUB_BASE}/{stripped[3:]}"
    if stripped.startswith("./"):
        return f"{ST_GITHUB_BASE}/{stripped[2:]}"
    return stripped


def _safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value)


class _temporary_directory:
    def __init__(self, root: Path | None = None):
        self.root = root
        self.path: Path | None = None
        self._temp: tempfile.TemporaryDirectory[str] | None = None

    def __enter__(self) -> Path:
        if self.root is not None:
            self.path = self.root
            self.path.mkdir(parents=True, exist_ok=True)
            return self.path
        self._temp = tempfile.TemporaryDirectory(prefix="stm32_sdk_submodules_")
        self.path = Path(self._temp.name)
        return self.path

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._temp is not None:
            self._temp.cleanup()
