#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_DIR="${OPENCODE_SOURCE_DIR:-$ROOT_DIR/tools/opencode}"
LOCAL_OPENCODE="$ROOT_DIR/.tools/bin/opencode"
OFFICIAL_OPENCODE="$HOME/.opencode/bin/opencode"
SOURCE_BRIDGE="$ROOT_DIR/scripts/run_opencode_source_bridge.sh"
LOCAL_BUN="$ROOT_DIR/.tools/bun/bin/bun"

find_bun() {
  if [[ -x "$LOCAL_BUN" ]]; then
    printf '%s\n' "$LOCAL_BUN"
    return 0
  fi
  if command -v bun >/dev/null 2>&1; then
    command -v bun
    return 0
  fi
  return 1
}

source_bridge_requested() {
  [[ "${OPENCODE_SOURCE_BRIDGE:-1}" != "0" && "${1:-}" == "run" && -d "$SOURCE_DIR" && -x "$SOURCE_BRIDGE" ]]
}

if source_bridge_requested "${1:-}"; then
  exec "$SOURCE_BRIDGE" "$@"
fi

if [[ -x "$LOCAL_OPENCODE" ]]; then
  exec "$LOCAL_OPENCODE" "$@"
fi

if command -v opencode >/dev/null 2>&1; then
  exec opencode "$@"
fi

if [[ -x "$OFFICIAL_OPENCODE" ]]; then
  exec "$OFFICIAL_OPENCODE" "$@"
fi

if [[ -d "$SOURCE_DIR" ]]; then
  BUN_BIN="$(find_bun || true)"
  if [[ -z "$BUN_BIN" ]]; then
    echo "未找到代码智能体命令，也未找到 bun，无法从源码运行代码智能体。" >&2
    echo "推荐执行：scripts/install_opencode_source_deps.sh，安装源码运行依赖。" >&2
    echo "如果只想使用发布版，也可以执行：scripts/install_opencode_local.sh" >&2
    exit 1
  fi
  if [[ ! -d "$SOURCE_DIR/node_modules" ]]; then
    echo "代码智能体源码已存在，但还没有安装依赖：$SOURCE_DIR" >&2
    echo "请先执行：scripts/install_opencode_source_deps.sh" >&2
    exit 1
  fi
  cd "$SOURCE_DIR"
  exec "$BUN_BIN" dev "$@"
fi

echo "未找到代码智能体命令，也未找到源码目录：$SOURCE_DIR" >&2
echo "可执行 scripts/download_opencode.sh 下载源码，或安装代码智能体 CLI。" >&2
exit 1
