#!/bin/bash
# Chạy tool kèm caffeinate -i để MacBook không tự sleep trong khi chờ 30 phút
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

if [ -d ".venv" ]; then
  source ".venv/bin/activate"
fi

echo "Đang chạy tool với caffeinate (MacBook sẽ không tự sleep). Nhấn Ctrl+C để dừng bất cứ lúc nào."
caffeinate -i python3 bot.py "$@"
