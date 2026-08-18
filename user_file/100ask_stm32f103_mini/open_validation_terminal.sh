#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}" )" && pwd)"
EMBEDDED_AGENT_ROOT="$SCRIPT_DIR"
while [[ ! -f "$EMBEDDED_AGENT_ROOT/Makefile" && "$EMBEDDED_AGENT_ROOT" != "/" ]]; do
  EMBEDDED_AGENT_ROOT="$(dirname "$EMBEDDED_AGENT_ROOT")"
done
set -uo pipefail
PROJECT_DIR="$EMBEDDED_AGENT_ROOT"/user_file/100ask_stm32f103_mini/output/stm32_project
cd "$PROJECT_DIR"
echo "[embedded-agent] STM32 工程目录：$PROJECT_DIR"
echo "[embedded-agent] 先执行 make help，查看当前工程支持的验证命令。"
echo ""
if command -v make >/dev/null 2>&1; then
  make help
  status=$?
else
  echo "[embedded-agent] 未找到 make 命令，请先安装构建工具。"
  status=127
fi
echo ""
echo "[embedded-agent] make help 退出码：$status"
echo "[embedded-agent] 常用下一步：make all、make flash、make monitor。"
exec "${SHELL:-/bin/bash}"
