#!/usr/bin/env bash
# 本地快速验证：首字节时间与前几帧 SSE 是否含 progress/content/thinking。
# 用法：
#   ./scripts/verify_streaming_sse.sh                    # 默认 http://127.0.0.1:8900
#   ./scripts/verify_streaming_sse.sh http://127.0.0.1:8001  # 经 accel-proxy
#
set -euo pipefail
BASE="${1:-http://127.0.0.1:8900}"
URL="${BASE%/}/v1/chat/completions"
BODY='{"model":"uniflo","stream":true,"messages":[{"role":"user","content":"说一个词：好"}]}'

echo "POST $URL"
echo "--- curl 计时（到首字节 / 总耗时）---"
curl -sS -N -o /tmp/uniflo_sse_sample.txt -w "time_namelookup:%{time_namelookup}\ntime_connect:%{time_connect}\ntime_starttransfer:%{time_starttransfer}\ntime_total:%{time_total}\n" \
  -H "Content-Type: application/json" \
  -d "$BODY" \
  "$URL" || true

echo "--- 前几行 SSE body（/tmp/uniflo_sse_sample.txt）---"
head -n 40 /tmp/uniflo_sse_sample.txt || true
