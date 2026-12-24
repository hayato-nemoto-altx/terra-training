#!/usr/bin/env bash
set -euo pipefail

DD_EVENTS_URL="${DD_EVENTS_URL:-http://localhost:18083/api/v1/events}"
SLACK_WEBHOOK_URL="${SLACK_WEBHOOK_URL:-http://localhost:18083/slack/monitoring-alert}"
LOCK_FILE="${ROBIN_LOCK_FILE:-/tmp/robin_sync.lock}"

exec 9> "${LOCK_FILE}"
if ! flock -n 9; then
  echo "[WARN][robin] Previous sync process is still running; skipping."
  exit 0
fi

if ! curl -sS --fail --max-time 5 -X POST "${DD_EVENTS_URL}" \
  -H "Content-Type: application/json" \
  -d '{"title":"[Robin] status sync","tags":["system:robin","sys_code:rbn"]}' > /dev/null; then
  curl -sS --fail --max-time 5 -X POST "${SLACK_WEBHOOK_URL}" \
    -H "Content-Type: application/json" \
    -d '{"channel":"#monitoring-alert","text":"CRITICAL: Robin (rbn) Datadog sync failed"}' > /dev/null
  exit 1
fi
