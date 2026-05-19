#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT_DIR/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
  PYTHON="python3"
fi

echo "[最小验证] embedded-agent 仓库：$ROOT_DIR"
echo "[最小验证] Python：$PYTHON"

required_files=(
  ".opencode/opencode.jsonc"
  ".opencode/plugin/embedded-agent.ts"
  ".opencode/skills/embedded-c/SKILL.md"
  ".opencode/skills/arm-cortex-m-cmsis/SKILL.md"
  ".opencode/skills/stm32-hal-ll-cube/SKILL.md"
  ".opencode/command/embedded-stm32-generate.md"
  ".opencode/command/embedded-stm32-validate.md"
)

for rel in "${required_files[@]}"; do
  if [[ ! -f "$ROOT_DIR/$rel" ]]; then
    echo "[最小验证] 缺少文件：$rel" >&2
    exit 1
  fi
  echo "[最小验证] 已找到：$rel"
done

tmpdir="$(mktemp -d)"
cleanup() {
  rm -rf "$tmpdir"
}
trap cleanup EXIT

cat > "$tmpdir/Makefile" <<'MAKEFILE'
build:
	@echo embedded-opencode-build-ok
MAKEFILE

echo "[最小验证] 测试 OpenCode 工具后端：embedded_build_project"
"$PYTHON" -m embedded_driver_pipeline opencode-tool build \
  --cwd "$tmpdir" \
  --command "make build" \
  --timeout 20

echo "[最小验证] 测试 OpenCode 工具后端：embedded_manual_search"
"$PYTHON" -m embedded_driver_pipeline opencode-tool manual-search \
  --cwd "$ROOT_DIR" \
  --manual-root "$ROOT_DIR/manual_library" \
  --query "AT+CIPSERVER" \
  --limit 2 \
  --max-chars 2000

echo "[最小验证] 通过：OpenCode 插件文件存在，Python 工具后端可执行。"
echo "[最小验证] 下一步：在代码智能体中打开任意 STM32 工程，运行 /embedded-stm32-generate 或 /embedded-stm32-validate。"
