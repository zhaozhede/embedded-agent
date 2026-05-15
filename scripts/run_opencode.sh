#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_DIR="${OPENCODE_SOURCE_DIR:-$ROOT_DIR/tools/opencode}"
LOCAL_OPENCODE="$ROOT_DIR/.tools/bin/opencode"
OFFICIAL_OPENCODE="$HOME/.opencode/bin/opencode"
SOURCE_BRIDGE="$ROOT_DIR/scripts/run_opencode_source_bridge.sh"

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
  if ! command -v bun >/dev/null 2>&1; then
    echo "未找到 opencode 命令，也未找到 bun，无法从源码运行 OpenCode。" >&2
    echo "推荐执行：scripts/install_opencode_local.sh，把 OpenCode 安装到项目本地 .tools/bin。" >&2
    echo "也可以安装 bun 后在 tools/opencode 中按 README 安装源码依赖。" >&2
    exit 1
  fi
  if [[ ! -d "$SOURCE_DIR/node_modules" ]]; then
    echo "OpenCode 源码已存在，但还没有安装依赖：$SOURCE_DIR" >&2
    echo "请先执行：cd $SOURCE_DIR && bun install" >&2
    exit 1
  fi
  cd "$SOURCE_DIR"
  exec bun dev "$@"
fi

echo "未找到 opencode 命令，也未找到源码目录：$SOURCE_DIR" >&2
echo "可执行 scripts/download_opencode.sh 下载源码，或安装 opencode CLI。" >&2
exit 1
