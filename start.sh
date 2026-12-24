#!/usr/bin/env bash
# 一键启动数据分析可视化平台
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT/backend"

if [ ! -x ".venv/bin/uvicorn" ]; then
  echo "[1/2] 创建独立虚拟环境并安装依赖..."
  python3 -m venv .venv
  ./.venv/bin/pip install -r requirements.txt
fi

echo "[2/2] 启动服务：http://127.0.0.1:8000"
./.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
