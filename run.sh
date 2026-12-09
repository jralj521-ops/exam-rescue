#!/usr/bin/env bash
# 期末急救站 —— 一键启动
# 用法：./run.sh        默认 8000 端口
#      PORT=9000 ./run.sh

set -e
cd "$(dirname "$0")"

PORT="${PORT:-8000}"

if ! command -v python3 >/dev/null 2>&1; then
  echo "需要 Python 3.8 以上，当前没找到 python3"
  exit 1
fi

echo "启动中… 打开 http://localhost:${PORT}"
PORT="$PORT" exec python3 server.py