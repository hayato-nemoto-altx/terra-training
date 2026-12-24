#!/usr/bin/env bash
# ⚠️ 第4コマ改修用スターター：実務で連携失敗を起こす4つの欠陥があります！
#   1. Canyon 許可 User-Agent (Terra-Zabbix-Sender/1.0) が付与されておらず 403 遮断される
#   2. X-Terra-Signature (HMAC-SHA256) 電子署名ヘッダが付与されておらず 401 拒否される
#   3. EVENT_STATUS ($2) が RESOLVED（復旧）でも status が "trigger" 固定になっている
#   4. 生の文字列展開で JSON を組み立てているため、TRIGGER_TITLE ($9) に " が入ると JSON が破損する

EVENT_ID="$1"
EVENT_STATUS="$2"
TENANT="$3"
SYSTEM="$4"
SYS_CODE="$5"
ENV_NAME="$6"
HOST_NAME="$7"
ZBX_SEVERITY="$8"
TRIGGER_TITLE="$9"

MESA_INGEST_URL="${MESA_INGEST_URL:-http://localhost:18081/ingest}"

RAW_JSON="{\"event_id\":\"zbx-${EVENT_ID}\",\"api_type\":\"zabbix_action\",\"tenant\":\"${TENANT}\",\"system\":\"${SYSTEM}\",\"sys_code\":\"${SYS_CODE}\",\"env\":\"${ENV_NAME}\",\"host\":\"${HOST_NAME}\",\"severity\":\"critical\",\"status\":\"trigger\",\"title\":\"${TRIGGER_TITLE}\"}"

curl -s -X POST "${MESA_INGEST_URL}" \
  -H "Content-Type: application/json" \
  -d "${RAW_JSON}"
