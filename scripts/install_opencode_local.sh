#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALL_DIR="${OPENCODE_INSTALL_DIR:-$ROOT_DIR/.tools/bin}"
INSTALLER_URL="${OPENCODE_INSTALLER_URL:-https://opencode.ai/install}"
OFFICIAL_INSTALL_DIR="$HOME/.opencode/bin"

usage() {
  cat <<'EOF'
把 OpenCode CLI 安装到当前项目本地目录，避免污染系统环境。

用法：
  scripts/install_opencode_local.sh
  OPENCODE_INSTALL_DIR=/custom/bin scripts/install_opencode_local.sh

默认安装目录：
  .tools/bin

说明：
  - 不使用 sudo。
  - 不安装到系统目录。
  - 不修改 ~/.bashrc、~/.zshrc 等 shell 配置。
  - scripts/run_opencode.sh 会优先使用 .tools/bin/opencode。
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if ! command -v curl >/dev/null 2>&1; then
  echo "需要 curl 下载 OpenCode 官方安装脚本。请先安装 curl，或手动下载 $INSTALLER_URL。" >&2
  exit 1
fi

mkdir -p "$INSTALL_DIR"

tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT

echo "[opencode] 下载安装脚本：$INSTALLER_URL"
curl -fsSL "$INSTALLER_URL" -o "$tmp"

echo "[opencode] 安装到项目本地目录：$INSTALL_DIR"
OPENCODE_INSTALL_DIR="$INSTALL_DIR" bash "$tmp" --no-modify-path

if [[ ! -x "$INSTALL_DIR/opencode" && -x "$OFFICIAL_INSTALL_DIR/opencode" ]]; then
  echo "[opencode] 官方安装脚本写入了默认目录，复制到项目本地：$OFFICIAL_INSTALL_DIR/opencode -> $INSTALL_DIR/opencode"
  cp "$OFFICIAL_INSTALL_DIR/opencode" "$INSTALL_DIR/opencode"
  chmod 755 "$INSTALL_DIR/opencode"
fi

if [[ ! -x "$INSTALL_DIR/opencode" ]]; then
  echo "安装完成后没有找到可执行文件：$INSTALL_DIR/opencode" >&2
  echo "也没有在官方默认目录找到：$OFFICIAL_INSTALL_DIR/opencode" >&2
  exit 1
fi

echo "[opencode] 安装完成"
"$INSTALL_DIR/opencode" --version || true
echo ""
echo "验证："
echo "  scripts/run_opencode.sh providers"
