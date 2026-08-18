#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}" )" && pwd)"
EMBEDDED_AGENT_ROOT="$SCRIPT_DIR"
while [[ ! -f "$EMBEDDED_AGENT_ROOT/Makefile" && "$EMBEDDED_AGENT_ROOT" != "/" ]]; do
  EMBEDDED_AGENT_ROOT="$(dirname "$EMBEDDED_AGENT_ROOT")"
done
set -euo pipefail
PROJECT_DIR="$EMBEDDED_AGENT_ROOT"/user_file/stm32f103c8t6_mini/output/stm32_project

SESSION_STATE_FILE="$EMBEDDED_AGENT_ROOT"/user_file/stm32f103c8t6_mini/.embedded_agent/code_agent_session.json
cd "$PROJECT_DIR"
export EMBEDDED_AGENT_ROOT
echo "[embedded-agent] STM32 工程目录：$PROJECT_DIR"
echo "[embedded-agent] 上下文入口：.embedded_agent_codegen/context/manifest.json"
echo "[embedded-agent] 需求入口：.embedded_agent_codegen/context/requirements.md"
PYTHON="$EMBEDDED_AGENT_ROOT/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then PYTHON="$(command -v python3 || true)"; fi
RUNNER="$EMBEDDED_AGENT_ROOT/scripts/run_opencode.sh"

session_list_json() {
  "$RUNNER" session list --format json --max-count 200 2>/dev/null || true
}

code_agent_pick_session() {
  [[ -n "$PYTHON" ]] || return 0
  local tmp; tmp="$(mktemp)"
  session_list_json > "$tmp"
  "$PYTHON" - "$PROJECT_DIR" "$SESSION_STATE_FILE" "$tmp" <<'PY'
import json, os, sys
project_dir = os.path.realpath(sys.argv[1])
state_file = sys.argv[2]
list_file = sys.argv[3]
try:
    sessions = json.loads(open(list_file, encoding='utf-8').read() or '[]')
except Exception:
    sessions = []
valid = [s for s in sessions if os.path.realpath(str(s.get('directory') or '')) == project_dir and s.get('id')]
state_exists = os.path.exists(state_file)
state = {}
if state_exists:
    try:
        state = json.loads(open(state_file, encoding='utf-8').read() or '{}')
    except Exception:
        state = {}
    if state.get('cleared') is True and not state.get('session_id'):
        print('')
        raise SystemExit(0)
    session_id = str(state.get('session_id') or '')
    if session_id and any(str(s.get('id')) == session_id for s in valid):
        print(session_id)
        raise SystemExit(0)
    if session_id:
        print('')
        raise SystemExit(0)
valid.sort(key=lambda s: int(s.get('updated') or s.get('created') or 0), reverse=True)
print(str(valid[0].get('id')) if valid else '')
PY
  rm -f "$tmp"
}

code_agent_record_session() {
  [[ -n "$PYTHON" ]] || return 0
  local previous_id="${1:-}"
  local launch_ms="${2:-0}"
  local tmp; tmp="$(mktemp)"
  session_list_json > "$tmp"
  "$PYTHON" - "$PROJECT_DIR" "$SESSION_STATE_FILE" "$tmp" "$previous_id" "$launch_ms" <<'PY'
import json, os, sys, time
project_dir = os.path.realpath(sys.argv[1])
state_file = sys.argv[2]
list_file = sys.argv[3]
previous_id = sys.argv[4]
try:
    launch_ms = int(sys.argv[5])
except Exception:
    launch_ms = 0
state_cleared = False
try:
    state = json.loads(open(state_file, encoding='utf-8').read() or '{}') if os.path.exists(state_file) else {}
    state_cleared = state.get('cleared') is True and not state.get('session_id')
except Exception:
    state_cleared = False
try:
    sessions = json.loads(open(list_file, encoding='utf-8').read() or '[]')
except Exception:
    sessions = []
valid = [s for s in sessions if os.path.realpath(str(s.get('directory') or '')) == project_dir and s.get('id')]
valid.sort(key=lambda s: int(s.get('updated') or s.get('created') or 0), reverse=True)
recent = [s for s in valid if int(s.get('updated') or s.get('created') or 0) >= max(0, launch_ms - 1000)]
chosen = recent[0] if recent else None
if chosen is None and previous_id:
    chosen = next((s for s in valid if str(s.get('id')) == previous_id), None)
if chosen is None and not previous_id and valid and not state_cleared:
    chosen = valid[0]
os.makedirs(os.path.dirname(state_file), exist_ok=True)
if chosen:
    payload = {
        'session_id': str(chosen.get('id')),
        'directory': project_dir,
        'title': chosen.get('title') or '',
        'updated': chosen.get('updated'),
        'recorded_at': int(time.time() * 1000),
    }
else:
    payload = {
        'session_id': '',
        'cleared': True,
        'directory': project_dir,
        'reason': 'no_project_session_after_tui_exit',
        'recorded_at': int(time.time() * 1000),
    }
with open(state_file, 'w', encoding='utf-8') as f:
    json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=True)
    f.write('\n')
PY
  rm -f "$tmp"
}

if [[ -n "$PYTHON" ]]; then
  LAUNCH_STARTED_MS="$("$PYTHON" - <<'PY'
import time
print(int(time.time() * 1000))
PY
)"
else
  LAUNCH_STARTED_MS="0"
fi
AGENT_ARGS=("$@")
RESTORED_SESSION=""
if [[ "$#" -eq 0 ]]; then
  RESTORED_SESSION="$(code_agent_pick_session || true)"
  if [[ -n "$RESTORED_SESSION" ]]; then
    AGENT_ARGS=(--session "$RESTORED_SESSION")
    echo "[embedded-agent] 已恢复本工程上次代码智能体会话：$RESTORED_SESSION"
  else
    echo "[embedded-agent] 未找到可恢复会话，将打开新的工程会话。"
  fi
fi

echo "[embedded-agent] 工程目录：$PROJECT_DIR"
echo "[embedded-agent] 工具根目录：$EMBEDDED_AGENT_ROOT"
echo "[embedded-agent] 会话状态：$SESSION_STATE_FILE"
echo "[embedded-agent] 启动代码智能体，退出后将保留当前终端。"
set +e
"$RUNNER" "${AGENT_ARGS[@]}"
status=$?
set -e
code_agent_record_session "$RESTORED_SESSION" "$LAUNCH_STARTED_MS" || true
echo ""
echo "[embedded-agent] 代码智能体已退出，状态码：$status"
echo "[embedded-agent] 可在此终端继续查看输出，或再次执行项目启动脚本。"
exec "${SHELL:-/bin/bash}"
