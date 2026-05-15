#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_DIR="${OPENCODE_SOURCE_DIR:-$ROOT_DIR/tools/opencode}"
BUN_INSTALL_DIR="${BUN_INSTALL:-$ROOT_DIR/.tools/bun}"
LOCAL_BUN="$BUN_INSTALL_DIR/bin/bun"
NODE_GYP_DIR="${NODE_GYP_DIR:-$ROOT_DIR/.tools/node-gyp}"
LOCAL_NODE_GYP_BIN="$NODE_GYP_DIR/node_modules/.bin"

usage() {
  cat <<'EOF'
初始化 OpenCode 源码运行环境，尽量把依赖放在项目本地，避免污染系统环境。

用法：
  scripts/install_opencode_source_deps.sh
  OPENCODE_SOURCE_DIR=/path/to/opencode scripts/install_opencode_source_deps.sh

默认位置：
  Bun:        .tools/bun
  node-gyp:   .tools/node-gyp
  OpenCode:  tools/opencode

说明：
  - 不使用 sudo。
  - 不安装到 /usr、/usr/local 等系统目录。
  - OpenCode 的 npm/bun 依赖安装在 tools/opencode/node_modules。
  - 只在当前脚本进程里临时调整 PATH，不修改 ~/.bashrc。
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

install_bun_local() {
  if ! command -v curl >/dev/null 2>&1; then
    echo "需要 curl 下载 Bun。请先安装 curl，或手动安装 Bun 到：$BUN_INSTALL_DIR" >&2
    exit 1
  fi
  if ! command -v unzip >/dev/null 2>&1; then
    echo "需要 unzip 解压 Bun。请先安装 unzip，或手动安装 Bun 到：$BUN_INSTALL_DIR" >&2
    exit 1
  fi

  local os arch target url tmp zip
  os="$(uname -s)"
  arch="$(uname -m)"
  case "$os:$arch" in
    Linux:x86_64) target="bun-linux-x64" ;;
    Linux:aarch64|Linux:arm64) target="bun-linux-aarch64" ;;
    Darwin:x86_64) target="bun-darwin-x64" ;;
    Darwin:arm64) target="bun-darwin-aarch64" ;;
    *)
      echo "暂不支持自动安装 Bun 的平台：$os $arch" >&2
      echo "请手动安装 Bun 到：$BUN_INSTALL_DIR" >&2
      exit 1
      ;;
  esac

  url="https://github.com/oven-sh/bun/releases/latest/download/${target}.zip"
  tmp="$(mktemp -d)"
  zip="$tmp/bun.zip"
  trap 'rm -rf "$tmp"' EXIT

  echo "[依赖初始化] 未找到 bun，下载 Bun 二进制到项目本地：$BUN_INSTALL_DIR"
  curl -fL "$url" -o "$zip"
  unzip -q "$zip" -d "$tmp"
  mkdir -p "$BUN_INSTALL_DIR/bin"
  cp "$tmp/$target/bun" "$LOCAL_BUN"
  chmod 755 "$LOCAL_BUN"
}

ensure_node_gyp() {
  export PATH="$BUN_INSTALL_DIR/bin:$LOCAL_NODE_GYP_BIN:$PATH"
  if command -v node-gyp >/dev/null 2>&1; then
    return
  fi
  if ! command -v npm >/dev/null 2>&1; then
    echo "OpenCode 源码依赖需要 node-gyp，但当前没有 node-gyp，也没有 npm 可用于项目本地安装。" >&2
    echo "请安装 Node.js/npm，或手动把 node-gyp 放到 PATH。" >&2
    exit 1
  fi
  echo "[依赖初始化] 未找到 node-gyp，安装到项目本地：$NODE_GYP_DIR"
  mkdir -p "$NODE_GYP_DIR"
  npm install --prefix "$NODE_GYP_DIR" node-gyp
  export PATH="$BUN_INSTALL_DIR/bin:$LOCAL_NODE_GYP_BIN:$PATH"
  if ! command -v node-gyp >/dev/null 2>&1; then
    echo "node-gyp 安装后仍未找到：$LOCAL_NODE_GYP_BIN/node-gyp" >&2
    exit 1
  fi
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
  install_bun_local
  BUN_BIN="$LOCAL_BUN"
fi

if [[ ! -x "$BUN_BIN" ]]; then
  echo "bun 安装后仍未找到可执行文件：$BUN_BIN" >&2
  exit 1
fi

export PATH="$BUN_INSTALL_DIR/bin:$LOCAL_NODE_GYP_BIN:$PATH"
ensure_node_gyp

echo "[依赖初始化] 使用 bun：$BUN_BIN"
echo "[依赖初始化] 使用 node-gyp：$(command -v node-gyp)"
echo "[依赖初始化] 安装 OpenCode 源码依赖：$SOURCE_DIR"
cd "$SOURCE_DIR"
"$BUN_BIN" install
echo "[依赖初始化] 完成"
echo "验证："
echo "  scripts/run_opencode_source_bridge.sh providers"
