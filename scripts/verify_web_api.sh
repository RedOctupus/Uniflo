#!/usr/bin/env bash
# 验证 uniflo API 与 Vite 代理（需已 source 密钥等 .env 后启动 serve）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
API="${1:-http://127.0.0.1:8900}"
echo "== GET $API/health =="
curl -sS -f "$API/health" | head -c 200 || { echo "fail"; exit 1; }
echo
echo "== GET $API/api/workspace/roots =="
curl -sS -f "$API/api/workspace/roots" | python3 -c "import sys,json; j=json.load(sys.stdin); print('roots:', len(j.get('roots',[])))"
