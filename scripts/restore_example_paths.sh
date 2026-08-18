#!/usr/bin/env bash
# 克隆仓库后，把 user_file 示例中的 <REPO_ROOT> 占位符还原为当前仓库根。
# 与 scripts/sanitize_examples.sh 配对使用。
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
USER_FILE_DIR="$ROOT_DIR/user_file"

if [[ ! -d "$USER_FILE_DIR" ]]; then
  echo "未找到 user_file 目录：$USER_FILE_DIR" >&2
  exit 1
fi

mapfile -t files < <(grep -rl "<REPO_ROOT>" "$USER_FILE_DIR" 2>/dev/null || true)

if [[ "${#files[@]}" == "0" ]]; then
  echo "没有发现 <REPO_ROOT> 占位符，无需还原。"
  exit 0
fi

for file in "${files[@]}"; do
  sed -i "s|<REPO_ROOT>|$ROOT_DIR|g" "$file"
  echo "restored: $file"
done

echo "完成：已将 ${#files[@]} 个文件中的 <REPO_ROOT> 还原为 $ROOT_DIR"
echo "说明：这些是示例项目的历史路径记录；重新从 Web 工作台生成项目时会自动使用当前仓库根。"