#!/usr/bin/env bash
# 启动 重排序服务（开发环境）
cd "$(dirname "$0")"
PYTHONPATH="$PWD/../py-genai-loadmodel:$PWD/../py-genai-apigateway-client-sdk:$PYTHONPATH" /Users/wanzenggui/.local/bin/python3.12 -m uvicorn app.main:app --host 0.0.0.0 --reload --port 38104
