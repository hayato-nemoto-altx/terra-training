#!/usr/bin/env bash
set -euo pipefail

LAB_DIR="tmp_out/triage_lab"
LOG_DIR="${LAB_DIR}/logs"
CONF_FILE="triage_work/worker.conf"
MAX_LOG_KB=10240  # 10MB quota

if [ ! -d "${LOG_DIR}" ] || [ ! -f "${CONF_FILE}" ]; then
  echo "[FATAL] 障害ラボが未初期化です。先に 'python3 05_playground/triage_lab/setup_linux_trouble.py --init' を実行してください。" >&2
  exit 1
fi

# 1. Check log directory disk quota
CURRENT_KB=$(du -sk "${LOG_DIR}" | awk '{print $1}')
if [ "${CURRENT_KB}" -gt "${MAX_LOG_KB}" ]; then
  echo "[FATAL][DISK_QUOTA_EXCEEDED] ${LOG_DIR} の使用量 (${CURRENT_KB} KB) が上限 (${MAX_LOG_KB} KB) を超過しています！肥大化ログを特定・切り詰め(truncate)してください。" >&2
  exit 1
fi

# Load worker.conf
# shellcheck disable=SC1090
source "${CONF_FILE}"

# 2. Check port availability
if ! python3 -c "import socket, sys; s=socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('127.0.0.1', int('${LISTEN_PORT}'))); s.close()" 2>/dev/null; then
  echo "[FATAL][PORT_IN_USE] Port ${LISTEN_PORT} is already in use! 孤児プロセスを特定して停止(kill)してください。" >&2
  exit 1
fi

# 3. Validate configuration parameters
if [ "${APP_ENV:-}" != "stg" ] && [ "${APP_ENV:-}" != "prd" ]; then
  echo "[FATAL][INVALID_CONF] APP_ENV=${APP_ENV:-} is invalid (expected 'stg' or 'prd' in ${CONF_FILE})." >&2
  exit 1
fi

if [ "${CALDERA_DB_PORT:-}" != "3306" ]; then
  echo "[FATAL][DB_CONN_REFUSED] Invalid CALDERA_DB_PORT=${CALDERA_DB_PORT:-} (expected 3306 in ${CONF_FILE})." >&2
  exit 1
fi

if [ "${LOG_ROTATE_ENABLED:-}" != "true" ]; then
  echo "[FATAL][POLICY_VIOLATION] 再発防止のため ${CONF_FILE} の LOG_ROTATE_ENABLED=true を設定してください。" >&2
  exit 1
fi

echo "[INFO][msa-${APP_ENV}-wrk01] Mesa Worker preflight passed! (port=${LISTEN_PORT}, db=${CALDERA_DB_HOST}:${CALDERA_DB_PORT}, rotate=${LOG_ROTATE_ENABLED})"
