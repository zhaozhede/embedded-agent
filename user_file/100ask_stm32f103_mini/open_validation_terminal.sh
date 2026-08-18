#!/usr/bin/env bash
set -uo pipefail
PROJECT_DIR=/home/zhao/ai_code/embedded-agent-codex_2026.5.6/user_file/100ask_stm32f103_mini/output/stm32_project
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
