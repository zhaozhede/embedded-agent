#!/usr/bin/env bash
# 清理 user_file 示例中残留的本机绝对路径，保证仓库克隆后示例可移植。
# - .sh 脚本：改为运行时推导 EMBEDDED_AGENT_ROOT（脚本位于 user_file/<proj>/，上两级即仓库根）
# - .json/.md/.jsonl 等：替换为 <REPO_ROOT> 占位符，克隆后运行 scripts/restore_example_paths.sh 还原
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
USER_FILE_DIR="$ROOT_DIR/user_file"

if [[ ! -d "$USER_FILE_DIR" ]]; then
  echo "未找到 user_file 目录：$USER_FILE_DIR" >&2
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "需要 python3" >&2
  exit 1
fi

mapfile -t files < <(grep -rl "/home/" "$USER_FILE_DIR" --include='*.sh' --include='*.json' --include='*.md' --include='*.jsonl' 2>/dev/null || true)

if [[ "${#files[@]}" == "0" ]]; then
  echo "没有发现本机路径，无需清理。"
  exit 0
fi

for file in "${files[@]}"; do
  python3 - "$file" <<'PY'
import re
import sys

path = sys.argv[1]
text = open(path, encoding="utf-8").read()
original = text

root_pattern = re.compile(r"/home/[A-Za-z0-9_./-]*embedded-agent[A-Za-z0-9_.-]*")
roots = sorted(set(root_pattern.findall(text)), key=len, reverse=True)
if not roots:
    sys.exit(0)

if path.endswith(".sh"):
    for root in roots:
        text = re.sub(rf"^EMBEDDED_AGENT_ROOT={re.escape(root)}\s*$", "", text, flags=re.M)
        text = text.replace(root, '"$EMBEDDED_AGENT_ROOT"')
    if 'EMBEDDED_AGENT_ROOT="$(cd "$SCRIPT_DIR' not in text:
        header = (
            'SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}" )" && pwd)"\n'
            'EMBEDDED_AGENT_ROOT="$SCRIPT_DIR"\n'
            'while [[ ! -f "$EMBEDDED_AGENT_ROOT/Makefile" && "$EMBEDDED_AGENT_ROOT" != "/" ]]; do\n'
            '  EMBEDDED_AGENT_ROOT="$(dirname "$EMBEDDED_AGENT_ROOT")"\n'
            'done\n'
        )
        lines = text.split("\n", 1)
        text = lines[0] + "\n" + header + lines[1] if len(lines) > 1 else text
else:
    for root in roots:
        text = text.replace(root, "<REPO_ROOT>")

if text != original:
    open(path, "w", encoding="utf-8").write(text)
    print(f"sanitized: {path}")
PY
done

leftover="$(grep -rl "/home/" "$USER_FILE_DIR" --include='*.sh' --include='*.json' --include='*.md' --include='*.jsonl' 2>/dev/null || true)"
if [[ -n "$leftover" ]]; then
  echo "警告：以下文件仍有本机路径，请手动检查：" >&2
  echo "$leftover" >&2
  exit 1
fi

echo "完成：已清理 ${#files[@]} 个文件中的本机路径。"
echo "非 .sh 文件已替换为 <REPO_ROOT> 占位符，克隆后执行 scripts/restore_example_paths.sh 还原。"