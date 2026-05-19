#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_DIR="${OPENCODE_SOURCE_DIR:-$ROOT_DIR/tools/opencode}"
BUN_INSTALL_DIR="${BUN_INSTALL:-$ROOT_DIR/.tools/bun}"
LOCAL_BUN="$BUN_INSTALL_DIR/bin/bun"
NODE_GYP_DIR="${NODE_GYP_DIR:-$ROOT_DIR/.tools/node-gyp}"
LOCAL_NODE_GYP_BIN="$NODE_GYP_DIR/node_modules/.bin"
TOOLS_BIN_DIR="$ROOT_DIR/.tools/bin"
INSTALL_SYSTEM_DEPS=0
ASSUME_YES=0

usage() {
  cat <<'EOF'
初始化 OpenCode 源码运行环境，尽量把依赖放在项目本地，避免污染系统环境。

用法：
  scripts/install_opencode_source_deps.sh
  scripts/install_opencode_source_deps.sh --with-system-deps
  scripts/install_opencode_source_deps.sh --with-system-deps --yes
  OPENCODE_SOURCE_DIR=/path/to/opencode scripts/install_opencode_source_deps.sh

默认位置：
  Bun:        .tools/bun
  node-gyp:   .tools/node-gyp
  OpenCode:  tools/opencode

说明：
  - 默认不使用 sudo，不安装到 /usr、/usr/local 等系统目录。
  - 如果加 --with-system-deps，会在缺少 curl/unzip/git/python3/make/g++/pkg-config 等系统工具时尝试用 apt 安装。
  - node-gyp 默认安装到项目本地，并创建 .tools/bin/node-gyp 包装器，不需要全局 npm 安装。
  - OpenCode 的 npm/bun 依赖安装在 tools/opencode/node_modules。
  - 只在当前脚本进程里临时调整 PATH，不修改 ~/.bashrc。
EOF
}

parse_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      -h|--help)
        usage
        exit 0
        ;;
      --with-system-deps)
        INSTALL_SYSTEM_DEPS=1
        shift
        ;;
      -y|--yes)
        ASSUME_YES=1
        shift
        ;;
      *)
        echo "未知参数：$1" >&2
        usage >&2
        exit 2
        ;;
    esac
  done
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

command_exists() {
  command -v "$1" >/dev/null 2>&1
}

missing_system_commands() {
  local missing=()
  for cmd in curl unzip git python3 make pkg-config; do
    if ! command_exists "$cmd"; then
      missing+=("$cmd")
    fi
  done
  if ! command_exists g++ && ! command_exists c++; then
    missing+=("g++")
  fi
  printf '%s\n' "${missing[@]}"
}

apt_packages_for_commands() {
  local packages=()
  local cmd
  for cmd in "$@"; do
    case "$cmd" in
      g++) packages+=("g++") ;;
      python3) packages+=("python3") ;;
      make) packages+=("make") ;;
      pkg-config) packages+=("pkg-config") ;;
      curl) packages+=("curl" "ca-certificates") ;;
      unzip) packages+=("unzip") ;;
      git) packages+=("git") ;;
    esac
  done
  printf '%s\n' "${packages[@]}" | awk 'NF && !seen[$0]++'
}

ensure_system_deps() {
  local missing packages
  mapfile -t missing < <(missing_system_commands)
  if [[ ${#missing[@]} -eq 0 ]]; then
    echo "[依赖初始化] 系统基础工具已满足：curl unzip git python3 make g++ pkg-config"
    return
  fi

  echo "[依赖初始化] 缺少系统基础工具：${missing[*]}"
  if [[ "$INSTALL_SYSTEM_DEPS" != "1" ]]; then
    cat >&2 <<EOF
请先安装这些系统工具，或重新执行：
  scripts/install_opencode_source_deps.sh --with-system-deps

说明：这些是编译 native 依赖需要的基础工具；脚本默认不主动 sudo 安装，避免无意修改系统环境。
EOF
    exit 1
  fi

  if ! command_exists apt-get; then
    echo "当前系统没有 apt-get，无法自动安装系统基础工具。请手动安装：${missing[*]}" >&2
    exit 1
  fi
  if ! command_exists sudo; then
    echo "当前系统没有 sudo，无法自动安装系统基础工具。请手动安装：${missing[*]}" >&2
    exit 1
  fi

  mapfile -t packages < <(apt_packages_for_commands "${missing[@]}")
  echo "[依赖初始化] 将通过 apt 安装：${packages[*]}"
  if [[ "$ASSUME_YES" != "1" ]]; then
    read -r -p "需要使用 sudo apt-get 安装这些系统依赖，继续请输入 yes: " answer
    if [[ "$answer" != "yes" ]]; then
      echo "已取消系统依赖安装。" >&2
      exit 1
    fi
  fi

  sudo apt-get update
  sudo apt-get install -y "${packages[@]}"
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

refresh_path() {
  local bun_bin_dir=""
  if [[ -n "${BUN_BIN:-}" ]]; then
    bun_bin_dir="$(dirname "$BUN_BIN")"
  fi
  export PATH="$TOOLS_BIN_DIR:$BUN_INSTALL_DIR/bin:$bun_bin_dir:$LOCAL_NODE_GYP_BIN:$PATH"
}

install_node_gyp_local() {
  echo "[依赖初始化] 未找到 node-gyp，安装到项目本地：$NODE_GYP_DIR"
  mkdir -p "$NODE_GYP_DIR" "$TOOLS_BIN_DIR"

  if command -v npm >/dev/null 2>&1; then
    npm install --prefix "$NODE_GYP_DIR" node-gyp
  else
    "$BUN_BIN" add --cwd "$NODE_GYP_DIR" node-gyp
  fi

  local real_bin="$LOCAL_NODE_GYP_BIN/node-gyp"
  if [[ ! -e "$real_bin" ]]; then
    echo "node-gyp 安装失败，未找到：$real_bin" >&2
    exit 1
  fi

  cat >"$TOOLS_BIN_DIR/node-gyp" <<EOF
#!/usr/bin/env sh
set -eu
if command -v node >/dev/null 2>&1; then
  exec node "$NODE_GYP_DIR/node_modules/node-gyp/bin/node-gyp.js" "\$@"
fi
exec "$BUN_BIN" "$NODE_GYP_DIR/node_modules/node-gyp/bin/node-gyp.js" "\$@"
EOF
  chmod 755 "$TOOLS_BIN_DIR/node-gyp"
}

ensure_node_gyp() {
  refresh_path
  if command -v node-gyp >/dev/null 2>&1; then
    return
  fi
  install_node_gyp_local
  refresh_path
  if ! command -v node-gyp >/dev/null 2>&1; then
    echo "node-gyp 安装后仍未找到：$TOOLS_BIN_DIR/node-gyp" >&2
    exit 1
  fi
}

parse_args "$@"
ensure_system_deps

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

BUN_BIN="$(cd "$(dirname "$BUN_BIN")" && pwd)/$(basename "$BUN_BIN")"
refresh_path
ensure_node_gyp

echo "[依赖初始化] 使用 bun：$BUN_BIN"
echo "[依赖初始化] 使用 node-gyp：$(command -v node-gyp)"
echo "[依赖初始化] 当前 PATH 已包含项目本地工具：$TOOLS_BIN_DIR"
echo "[依赖初始化] 安装 OpenCode 源码依赖：$SOURCE_DIR"
cd "$SOURCE_DIR"
"$BUN_BIN" install
echo "[依赖初始化] 完成"
echo "验证："
echo "  scripts/run_opencode_source_bridge.sh providers"
