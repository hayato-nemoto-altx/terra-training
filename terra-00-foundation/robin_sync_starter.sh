#!/usr/bin/env bash
# ⚠️ 第5コマ改修用スターター：実務で事故が起きる3つの欠陥があります！
#   1. set -euo pipefail がない
#   2. flock による多重起動防止がないため、処理遅延時にプロセスが重複実行される
#   3. Datadog API がエラー(503等)を返した際、Slack (#monitoring-alert) へのフォールバック通知がない

DD_EVENTS_URL="${DD_EVENTS_URL:-http://localhost:18083/api/v1/events}"
SIMULATE_HOLD_SEC="${SIMULATE_HOLD_SEC:-0}"

if [ "${SIMULATE_HOLD_SEC}" -gt 0 ]; then
  sleep "${SIMULATE_HOLD_SEC}"
fi

curl -s -X POST "${DD_EVENTS_URL}" \
  -H "Content-Type: application/json" \
  -d '{"title":"[Robin] sync","text":"ok"}' > /dev/null

echo "done"
