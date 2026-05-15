#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_DIR="${OPENCODE_SOURCE_DIR:-$ROOT_DIR/tools/opencode}"
BUN_INSTALL_DIR="${BUN_INSTALL:-$ROOT_DIR/.tools/bun}"
LOCAL_BUN="$BUN_INSTALL_DIR/bin/bun"

usage() {
  cat <<'EOF'
初始化 OpenCode 源码运行环境，尽量把依赖放在项目本地，避免污染系统环境。

用法：
  scripts/install_opencode_source_deps.sh
  OPENCODE_SOURCE_DIR=/path/to/opencode scripts/install_opencode_source_deps.sh

默认位置：
  Bun:        .tools/bun
  OpenCode:  tools/opencode

说明：
  - 不使用 sudo。
  - 不安装到 /usr、/usr/local 等系统目录。
  - OpenCode 的 npm/bun 依赖安装在 tools/opencode/node_modules。
EOF
}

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

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if [[ ! -d "$SOURCE_DIR" ]]; then
  echo "未找到 OpenCode 源码目录：$SOURCE_DIR" >&2
  echo "请先执行：scripts/download_opencode.sh" >&2
  exit 1
fi

BUN_BIN="$(find_bun || true)"
if [[ -z "$BUN_BIN" ]]; then
  if ! command -v curl >/dev/null 2>&1; then
    echo "需要 curl 下载 Bun 安装脚本。请先安装 curl，或手动安装 Bun 到：$BUN_INSTALL_DIR" >&2
    exit 1
  fi
  echo "[依赖初始化] 未找到 bun，安装到项目本地：$BUN_INSTALL_DIR"
  mkdir -p "$BUN_INSTALL_DIR"
  tmp="$(mktemp)"
  trap 'rm -f "$tmp"' EXIT
  curl -fsSL https://bun.sh/install -o "$tmp"
  BUN_INSTALL="$BUN_INSTALL_DIR" bash "$tmp"
  BUN_BIN="$LOCAL_BUN"
fi

if [[ ! -x "$BUN_BIN" ]]; then
  echo "bun 安装后仍未找到可执行文件：$BUN_BIN" >&2
  exit 1
fi

echo "[依赖初始化] 使用 bun：$BUN_BIN"
echo "[依赖初始化] 安装 OpenCode 源码依赖：$SOURCE_DIR"
cd "$SOURCE_DIR"
"$BUN_BIN" install
echo "[依赖初始化] 完成"
echo "验证："
echo "  scripts/run_opencode_source_bridge.sh providers"
