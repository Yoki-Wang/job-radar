#!/usr/bin/env bash
# job-radar 一键安装（macOS / Linux / Git Bash on Windows）
# 用法：bash install.sh [--platform workbuddy|qwen|doubao|all] [--dry-run]
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

PY=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1; then
    if "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
      PY="$cand"
      break
    fi
  fi
done

if [ -z "$PY" ]; then
  echo "需要 Python 3.9+，请先安装：https://www.python.org/downloads/" >&2
  exit 1
fi

exec "$PY" "$HERE/install.py" "$@"
