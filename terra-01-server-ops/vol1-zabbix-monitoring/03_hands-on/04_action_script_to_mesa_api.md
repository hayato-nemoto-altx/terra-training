# 第4コマ：アクションスクリプトを設定し Mesa 開発環境へアラート（zabbix_action）を自動送信（約40分）

いよいよ本巻のハイライトです！
Zabbix が障害（`PROBLEM`）や復旧（`RESOLVED`）を検知したとき、Zabbix Server から自動実行されて統合監視基盤 **`Mesa`（`msa`）** の取込APIへアラートJSON（`api_type: "zabbix_action"`）を送り込むカスタムアクションスクリプト **`send_to_mesa.sh`** を完成させます。

境界ゲートウェイ **`Canyon`（`cny`）** の検問仕様（許可 `User-Agent` プレフィックス ＆ `X-Terra-Signature` HMAC-SHA256 電子署名）を正確にクリアしましょう！

---

## Step 1. 作業ブランチを切り、壊れた初期アクションスクリプトをテストにかける

```bash
git checkout main
git pull origin main
git checkout -b feature/c1vol1-mesa-action-script

mkdir -p action_work
cp 05_playground/action_scripts/send_to_mesa.sh action_work/send_to_mesa.sh
chmod +x action_work/send_to_mesa.sh
```

まずはコピーした直後の初期スクリプトに対して、自動テストハーネス `test_action_to_mesa.py` を走らせて何が起きるか観察しましょう！

```bash
python3 05_playground/scripts/test_action_to_mesa.py   --script action_work/send_to_mesa.sh
```

見事に弾かれました！初期スクリプトには現場で本当によくある4つのバグが潜んでいます。
1. **`User-Agent` 未指定**：`curl` デフォルトの UA が `Canyon` 検問で **`403 REJECTED_USER_AGENT`** になっている。
2. **`X-Terra-Signature` 未付与**：共有シークレット `ZABBIX_WEBHOOK_SECRET` による HMAC-SHA256 署名がなく **`401 INVALID_SIGNATURE`** になっている。
3. **復旧イベント（`RESOLVED`）でも `"status": "trigger"` 固定**：障害が復旧した通知なのに新規発報として送ってしまっている。
4. **Bash 文字列展開での生JSON組み立て**：トリガー名にダブルクォート `"` が入ったテストケースで JSON が壊れて `400 INVALID_JSON` になっている。

---

## Step 2. 安全な JSON 生成・HMAC-SHA256 署名・ステータス変換を備えた `send_to_mesa.sh` を実装する

VS Code で `action_work/send_to_mesa.sh` を開き、以下の堅牢な実装に書き換えて保存してください。

**Zabbix から渡される7つの位置引数仕様**：
`$1`: `EVENT_ID` / `$2`: `EVENT_STATUS`（`PROBLEM` or `RESOLVED`） / `$3`: `TENANT` / `$4`: `SYSTEM` / `$5`: `SYS_CODE` / `$6`: `ENV_NAME` / `$7`: `HOST_NAME` / `$8`: `ZBX_SEVERITY` / `$9`: `TRIGGER_TITLE`

```bash
#!/usr/bin/env bash
set -euo pipefail

# Zabbix メディアタイプ(Script)から渡されるマクロ引数
EVENT_ID="${1:?missing EVENT_ID}"
EVENT_STATUS="${2:?missing EVENT_STATUS}"   # PROBLEM or RESOLVED
TENANT="${3:?missing TENANT}"
SYSTEM="${4:?missing SYSTEM}"
SYS_CODE="${5:?missing SYS_CODE}"
ENV_NAME="${6:?missing ENV_NAME}"
HOST_NAME="${7:?missing HOST_NAME}"
ZBX_SEVERITY="${8:?missing ZBX_SEVERITY}"   # Disaster / High / Average / Warning / Information
TRIGGER_TITLE="${9:?missing TRIGGER_TITLE}"

MESA_INGEST_URL="${MESA_INGEST_URL:-http://localhost:18081/ingest}"
WEBHOOK_SECRET="${ZABBIX_WEBHOOK_SECRET:?ZABBIX_WEBHOOK_SECRET must be set via environment/.env}"

# Python 標準ライブラリ(json, hmac, hashlib)で
# 1) status / severity の正規化、2) 特殊文字に強い JSON シリアライズ、3) HMAC-SHA256 署名算出 を一括実行
read_payload_and_sig=$(python3 - "$EVENT_ID" "$EVENT_STATUS" "$TENANT" "$SYSTEM" "$SYS_CODE" "$ENV_NAME" "$HOST_NAME" "$ZBX_SEVERITY" "$TRIGGER_TITLE" << 'PYEOF'
import datetime, hashlib, hmac, json, os, sys

ev_id, ev_st, tenant, system, sys_code, env_n, host_n, zbx_sev, title = sys.argv[1:10]
secret = os.environ["ZABBIX_WEBHOOK_SECRET"].encode("utf-8")

status = "resolve" if ev_st.upper() in ("RESOLVED", "OK") else "trigger"
sev_map = {
    "disaster": "critical",
    "high": "critical",
    "average": "warning",
    "warning": "warning",
}
severity = sev_map.get(zbx_sev.lower(), "info")

payload_obj = {
    "event_id": f"zbx-{ev_id}",
    "occurred_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "api_type": "zabbix_action",
    "tenant": tenant,
    "system": system,
    "sys_code": sys_code,
    "env": env_n,
    "host": host_n,
    "severity": severity,
    "status": status,
    "dedup_key": f"{tenant}:{sys_code}:{host_n}:{title[:40]}",
    "title": f"[{severity.upper()}][{env_n}] {title}",
    "message": f"Zabbix ({ev_st}) on {host_n} (zabbix_severity={zbx_sev}, event_id={ev_id})",
}

body_str = json.dumps(payload_obj, ensure_ascii=False, separators=(",", ":"))
sig_hex = hmac.new(secret, body_str.encode("utf-8"), hashlib.sha256).hexdigest()
print(sig_hex)
print(body_str)
PYEOF
)

SIGNATURE=$(printf '%s
' "${read_payload_and_sig}" | sed -n '1p')
PAYLOAD=$(printf '%s
' "${read_payload_and_sig}" | sed -n '2p')

# Canyon 境界検問を通過する正規 User-Agent と X-Terra-Signature を付与して Mesa 取込APIへ送信
curl -sS --fail --max-time 5   -X POST "${MESA_INGEST_URL}"   -H "Content-Type: application/json"   -H "User-Agent: Terra-Zabbix-Sender/1.0"   -H "X-Terra-Signature: ${SIGNATURE}"   -d "${PAYLOAD}" > /dev/null

echo "[INFO][zabbix_action] Sent event_id=zbx-${EVENT_ID} status=${EVENT_STATUS} host=${HOST_NAME} to Mesa"
```

---

## Step 3. 自動テストハーネスと稼働中の `Mesa` 受口への実送信で検証する！

まずは Bash 構文検査と、全4シナリオ（発報・復旧・特殊文字エスケープ・不正シークレット拒否）の自動テストハーネスを実行します！

```bash
bash -n action_work/send_to_mesa.sh
python3 05_playground/scripts/test_action_to_mesa.py   --script action_work/send_to_mesa.sh
```
**`🎉 全4シナリオ合格！`** が表示されました！

さらに、第1コマで起動した `Mesa` 受口（`localhost:18081`）が動いている場合は、実際に手動で1発アラートを撃ち込んで、`Caldera` 模擬ストアに格納される様子も見てみましょう（停止していた場合は `set -a && source .env && set +a && python3 05_playground/scripts/mock_mesa_receiver.py --with-mock-zabbix-api --daemon` で即起動できます）。

```bash
set -a && source .env && set +a
bash action_work/send_to_mesa.sh   "9001" "PROBLEM" "platform" "mesa" "msa" "dev" "msa-dev-eng01" "High" "Mesa Engine process down"

curl -s http://localhost:18081/events/summary | python3 -m json.tool
```
`api_type: "zabbix_action"`, `severity: "critical"`, `status: "trigger"` として `Mesa` に受理されていることが確認できます！

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add action_work/send_to_mesa.sh
git commit -m "Course 1 Vol.1 第4コマ：Canyon署名対応の Zabbix ➔ Mesa アクション連携スクリプトを実装"
git push -u origin feature/c1vol1-mesa-action-script
```
GitHub 上で `.env` のシークレットがコード内に直書きされていないことを `Files changed` で確認し、セルフマージ（その後 `git checkout main && git pull origin main`）します。
