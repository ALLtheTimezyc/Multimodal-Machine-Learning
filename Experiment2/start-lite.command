#!/bin/bash
set -eu
cd "$(dirname "$0")"
if curl -fsS --max-time 3 http://127.0.0.1:8765/api/state >/dev/null 2>&1; then
  open http://127.0.0.1:8765
  exit
fi
if [ ! -x .venv/bin/python ]; then
  echo "请先按 README 创建 .venv 并安装 requirements-lite.txt"
  exit 1
fi
export LUMEN_DEVICE="${LUMEN_DEVICE:-cpu}"
( for i in {1..60}; do
    if curl -fsS --max-time 3 http://127.0.0.1:8765/api/state >/dev/null 2>&1; then open http://127.0.0.1:8765; break; fi
    sleep 1
  done ) &
exec .venv/bin/python main.py serve --profile lite --port 8765
