#!/usr/bin/env sh
set -eu

port="${1:-/dev/ttyUSB0}"
baud="${2:-115200}"

if [ ! -e "$port" ]; then
    echo "调试串口不存在: $port" >&2
    exit 2
fi

if ! stty -F "$port" "$baud" cs8 -cstopb -parenb -ixon -ixoff -echo; then
    echo "调试串口无法打开或配置失败: $port" >&2
    exit 3
fi

echo "调试串口可打开: $port @ $baud"
