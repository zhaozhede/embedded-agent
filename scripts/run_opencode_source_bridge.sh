#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_DIR="${OPENCODE_SOURCE_DIR:-$ROOT_DIR/tools/opencode}"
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

usage() {
  cat <<'EOF'
从 OpenCode 源码运行 headless server，并通过 SDK 事件流执行生成任务。

用法：
  scripts/run_opencode_source_bridge.sh run --format json --dir <工程目录> [--model provider/model] [--agent name]
  scripts/run_opencode_source_bridge.sh providers

环境变量：
  OPENCODE_SOURCE_DIR   OpenCode 源码目录，默认 tools/opencode
  OPENCODE_SOURCE_SDK_BRIDGE=1  使用本项目的 SDK bridge；默认直接运行 OpenCode 源码 CLI

要求：
  - 已执行 scripts/install_opencode_source_deps.sh
  - bun 推荐放在项目本地 .tools/bun/bin/bun
  - OpenCode 源码依赖安装在 tools/opencode/node_modules
EOF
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
  echo "未找到 bun，无法从 OpenCode 源码运行。" >&2
  echo "建议使用项目本地安装，避免污染系统环境：scripts/install_opencode_source_deps.sh" >&2
  exit 1
fi

if [[ ! -d "$SOURCE_DIR/node_modules" ]]; then
  echo "OpenCode 源码依赖尚未安装：$SOURCE_DIR/node_modules" >&2
  echo "请先执行：scripts/install_opencode_source_deps.sh" >&2
  echo "或手动执行：cd $SOURCE_DIR && $BUN_BIN install" >&2
  exit 1
fi

if [[ "${1:-}" == "run" && "${OPENCODE_SOURCE_SDK_BRIDGE:-0}" == "1" ]]; then
  exec "$BUN_BIN" "$ROOT_DIR/scripts/opencode_source_bridge.ts" "$@"
fi

ARGS=("$@")
for ((i = 0; i < ${#ARGS[@]}; i++)); do
  case "${ARGS[$i]}" in
    --dir)
      if [[ $((i + 1)) -lt ${#ARGS[@]} && "${ARGS[$((i + 1))]}" != /* ]]; then
        ARGS[$((i + 1))]="$ROOT_DIR/${ARGS[$((i + 1))]}"
      fi
      ;;
    --dir=*)
      value="${ARGS[$i]#--dir=}"
      if [[ "$value" != /* ]]; then
        ARGS[$i]="--dir=$ROOT_DIR/$value"
      fi
      ;;
  esac
done

cd "$SOURCE_DIR"
exec "$BUN_BIN" run --conditions=browser packages/opencode/src/index.ts "${ARGS[@]}"
