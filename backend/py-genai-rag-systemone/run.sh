#!/usr/bin/env bash
# 启动 SystemOne 判断模型服务（开发环境）
# 两套依赖可合并：PYTHON=laya-env/bin/python \
#   PYTHONPATH="bge-env/lib/python3.11/site-packages:<python3 site-packages>" bash run.sh
# 缺依赖时对应引擎自动降级，不影响另一引擎。
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/../py-genai-loadmodel:$PWD/../py-genai-apigateway-client-sdk:${PYTHONPATH:-}"
PYTHON="${PYTHON:-python3}"
PORT="${PORT:-38109}"
exec "$PYTHON" -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
