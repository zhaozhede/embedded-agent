#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OPENCODE_REPO="${OPENCODE_REPO:-https://github.com/anomalyco/opencode.git}"
OPENCODE_DIR="${OPENCODE_DIR:-$ROOT_DIR/tools/opencode}"
OPENCODE_REF="${OPENCODE_REF:-}"

usage() {
  cat <<'EOF'
下载或更新 OpenCode 源码，用于本地审计、固定版本或后续自行构建。

用法：
  scripts/download_opencode.sh
  OPENCODE_REF=v1.14.50 scripts/download_opencode.sh
  OPENCODE_DIR=/path/to/opencode scripts/download_opencode.sh

环境变量：
  OPENCODE_REPO  Git 仓库地址。默认：https://github.com/anomalyco/opencode.git
  OPENCODE_DIR   下载目录。默认：tools/opencode
  OPENCODE_REF   可选的分支、标签或 commit。

说明：
  - 只是运行 OpenCode 时，不一定需要下载源码；使用官方安装脚本或 npm 包即可。
  - 下载源码适合用来审计开源智能体、固定版本，或以后自己构建二进制。
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if ! command -v git >/dev/null 2>&1; then
  echo "下载 OpenCode 源码需要先安装 git。" >&2
  exit 1
fi

mkdir -p "$(dirname "$OPENCODE_DIR")"

if [[ -d "$OPENCODE_DIR/.git" ]]; then
  echo "[opencode] 更新已有源码目录：$OPENCODE_DIR"
  git -C "$OPENCODE_DIR" fetch --tags --prune origin
else
  if [[ -e "$OPENCODE_DIR" ]]; then
    echo "目标路径已存在，但不是 git 源码目录：$OPENCODE_DIR" >&2
    exit 1
  fi
  echo "[opencode] 克隆源码：$OPENCODE_REPO -> $OPENCODE_DIR"
  git clone "$OPENCODE_REPO" "$OPENCODE_DIR"
fi

if [[ -n "$OPENCODE_REF" ]]; then
  echo "[opencode] 切换到指定版本：$OPENCODE_REF"
  git -C "$OPENCODE_DIR" checkout "$OPENCODE_REF"
else
  echo "[opencode] 未指定 OPENCODE_REF，保留当前/默认分支"
fi

COMMIT="$(git -C "$OPENCODE_DIR" rev-parse HEAD)"
BRANCH="$(git -C "$OPENCODE_DIR" rev-parse --abbrev-ref HEAD)"
TAG="$(git -C "$OPENCODE_DIR" describe --tags --exact-match 2>/dev/null || true)"

cat > "$OPENCODE_DIR/.embedded-agent-source.json" <<EOF
{
  "repo": "$OPENCODE_REPO",
  "ref": "$OPENCODE_REF",
  "branch": "$BRANCH",
  "tag": "$TAG",
  "commit": "$COMMIT"
}
EOF

echo "[opencode] 源码已准备好"
echo "  目录：   $OPENCODE_DIR"
echo "  分支：   $BRANCH"
echo "  标签：   ${TAG:-<无>}"
echo "  commit： $COMMIT"
echo ""
echo "如果只是安装可执行命令，OpenCode 官方文档也提供这些方式："
echo "  curl -fsSL https://opencode.ai/install | bash"
echo "  npm install -g opencode-ai"
