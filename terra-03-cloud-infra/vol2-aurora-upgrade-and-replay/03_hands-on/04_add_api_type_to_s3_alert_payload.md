# 第4コマ：【機能改修】S3保存アラート情報に欠落していた api_type フィールドの追加と正規化実装（約40分）

第3コマで S3 退避ができるようになりましたが、ここで座学③で解説した **本番の重大課題（機能改修チケット）** に取り組みます！

まずは `05_playground/sample_s3_alerts/legacy_s3_event_no_apitype.json` を開いて中身を見てください。
Datadog Webhook や Zabbix、Cloud Monitoring から届いた生ペイロードを S3 にそのまま保存しただけでは、JSON 内に **`"api_type"` フィールドが存在しない** ため、メンテ明けに `Caldera` DB へ戻そうとしたときに **`400 MISSING_API_TYPE`（または `event_db` での `ERROR` 滞留）** になってしまいます！

第4コマでは、① **S3 保存時点での `User-Agent` からの `api_type` 自動確定・付与** と、② **すでに `api_type` なしで保存されてしまった旧形式 S3 オブジェクトも漏れなく救済する後方互換ノーマライザ** の両方を実装します！

---

## Step 1. 作業ブランチを切り、旧形式 S3 イベントを観察する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol2-add-s3-api-type

cat 05_playground/sample_s3_alerts/legacy_s3_event_no_apitype.json
```

---

## Step 2. ① 保存側（`mesa_park_work/eap_park_handler.py`）に `api_type` 確定付与を追加する

受信時の HTTP `User-Agent` ヘッダ（または既存フィールド）から4種の正規 `api_type`（`datadog_webhook` / `zabbix_action` / `remote_mail` / `cloud_public_api`）を確定させて S3 保存 JSON に書き込むヘルパー関数 `resolve_api_type_from_request()` を `mesa_park_work/eap_park_handler.py` に追加します。

VS Code で `mesa_park_work/eap_park_handler.py` を開き、以下のコードにアップデートして保存しましょう！

```python
#!/usr/bin/env python3
"""Mesa 取込AP (msa-prd-asg-eap): api_type 自動付与対応の Gale S3 退避および DB書込ハンドラ"""
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid

VALID_API_TYPES = {"datadog_webhook", "zabbix_action", "remote_mail", "cloud_public_api"}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def resolve_api_type_from_request(headers: dict[str, str], payload: dict) -> str:
    """1) ペイロード内の有効な api_type、または 2) 受信 HTTP User-Agent ヘッダから api_type を確定する"""
    existing = str(payload.get("api_type") or "").strip()
    if existing in VALID_API_TYPES:
        return existing

    ua = ""
    for k, v in headers.items():
        if k.lower() == "user-agent":
            ua = str(v)
            break

    if ua.startswith("Datadog/"):
        return "datadog_webhook"
    if ua.startswith("Terra-Zabbix-Sender/"):
        return "zabbix_action"
    if ua.startswith("Terra-Falcon-Relay/"):
        return "remote_mail"
    if any(tok in ua for tok in ("Google-Alerts", "AmazonSNS", "CloudWatch", "Terra-PublicAPI")):
        return "cloud_public_api"

    return ""


def handle_incoming_alert(
    headers: dict[str, str],
    raw_payload: dict,
    *,
    maint_mode: bool,
    caldera_db_online: bool,
    s3_park_dir: Path,
    caldera_event_db: dict[str, dict],
) -> tuple[int, dict]:
    event_id = raw_payload.get("event_id") or f"evt-{uuid.uuid4().hex[:10]}"
    env = raw_payload.get("env", "prd")
    resolved_api_type = resolve_api_type_from_request(headers, raw_payload)

    if maint_mode:
        if not resolved_api_type:
            return 400, {"accepted": False, "error": "UNRECOGNIZED_SOURCE_API_TYPE"}
        s3_key = f"parked/{env}/{event_id}.json"
        dest = s3_park_dir / s3_key
        dest.parent.mkdir(parents=True, exist_ok=True)
        record = {
            **raw_payload,
            "event_id": event_id,
            "env": env,
            "api_type": resolved_api_type,
            "schema_version": "2.0",
            "parked_at": now_iso(),
        }
        dest.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "
", encoding="utf-8")
        return 202, {
            "accepted": True,
            "mode": "parked_to_s3",
            "event_id": event_id,
            "api_type": resolved_api_type,
            "s3_key": s3_key,
        }

    if not caldera_db_online:
        return 502, {"accepted": False, "error": "CALDERA_DB_UNREACHABLE"}

    if resolved_api_type not in VALID_API_TYPES:
        return 400, {"accepted": False, "error": "MISSING_API_TYPE"}

    if event_id in caldera_event_db:
        return 200, {"accepted": True, "mode": "duplicate_ignored", "event_id": event_id}

    caldera_event_db[event_id] = {
        **raw_payload,
        "event_id": event_id,
        "api_type": resolved_api_type,
        "stored_at": now_iso(),
    }
    return 202, {"accepted": True, "mode": "stored_in_caldera", "event_id": event_id}
```

---

## Step 3. ② 読み出し側（`falcon_work/s3_alert_normalizer.py`）に後方互換補完ロジックを実装する

次に、改修前に保存された旧形式オブジェクト（`api_type` 未付与）を再連携する際も安全に `api_type` を推論補完する `falcon_work/s3_alert_normalizer.py` を作成します！

```bash
mkdir -p falcon_work
cat << 'EOF' > falcon_work/s3_alert_normalizer.py
#!/usr/bin/env python3
"""S3 退避アラート JSON の api_type 検証および旧フォーマット後方互換補完モジュール"""

VALID_API_TYPES = {"datadog_webhook", "zabbix_action", "remote_mail", "cloud_public_api"}


def ensure_s3_alert_api_type(record: dict, s3_key: str = "") -> dict:
    """
    - v2 形式 (有効な api_type あり): そのまま維持して必須フィールドを整える
    - v1 旧形式 (api_type 欠落または空文字): ペイロードの特徴キーから4種の api_type を後方互換推論して補完する
    """
    normalized = dict(record)
    cur_type = str(normalized.get("api_type") or "").strip()

    if cur_type not in VALID_API_TYPES:
        ev_id = str(normalized.get("event_id") or "")
        if "dd_tags" in normalized or "monitor_id" in normalized or ev_id.startswith("dd-"):
            inferred = "datadog_webhook"
        elif "zabbix_severity" in normalized or ev_id.startswith("zbx-"):
            inferred = "zabbix_action"
        elif "mail_from" in normalized or s3_key.endswith(".eml") or ev_id.startswith("flc-mail-"):
            inferred = "remote_mail"
        elif "cloud_provider" in normalized or "incident_policy_name" in normalized:
            inferred = "cloud_public_api"
        else:
            raise ValueError(f"Cannot infer api_type for legacy S3 alert (key={s3_key}, event_id={ev_id})")
        normalized["api_type"] = inferred

    normalized.setdefault("env", "prd")
    normalized.setdefault("severity", "critical")
    normalized.setdefault("status", "trigger")
    return normalized
EOF
```

---

## Step 4. 新規退避の `api_type` 記録と旧形式4パターン後方互換テストを実行する！

```bash
python3 05_playground/scripts/test_maint_replay_flow.py   --phase api-type-check   --eap-handler mesa_park_work/eap_park_handler.py   --normalizer falcon_work/s3_alert_normalizer.py
```

* 新規退避時：4種類すべての `User-Agent` から正しい `api_type` が S3 JSON に記録された！
* 旧形式救済：`legacy_s3_event_no_apitype.json` を含む旧スキーマイベントが後方互換ロジックで100%正規化された！

確認できたらコミット＆プッシュして PR セルフマージを行います。

```bash
git status
git add mesa_park_work/eap_park_handler.py falcon_work/s3_alert_normalizer.py
git commit -m "Course 3 Vol.2 第4コマ：S3保存アラートへの api_type 自動付与と旧形式の後方互換補完を実装"
git push -u origin feature/c3vol2-add-s3-api-type
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
