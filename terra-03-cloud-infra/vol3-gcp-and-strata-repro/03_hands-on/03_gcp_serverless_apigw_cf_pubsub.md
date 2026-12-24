# 第3コマ：GCP サーバーレス構築（API Gateway ➔ Cloud Functions ➔ Pub/Sub のローカル実動とHCL実装）（約40分）

第3コマでは、外部クラウド監視イベント（`api_type: "cloud_public_api"`）を受け止めるサーバーレス受付パイプライン **`API Gateway ➔ Cloud Functions (Gen2) ➔ Cloud Pub/Sub (+ Dead Letter Topic)`** のアプリケーションロジックを実装し、同梱のローカルサーバーレスエミュレータで **署名検証・不正リクエスト遮断・Pub/Sub 非同期エンキュー** の実動テストを通します！（次の第4コマでこのインフラ一式を汎用 Terraform モジュールに仕上げます。）

---

## Step 1. 作業ブランチを切り、未完成の Cloud Functions レシーバコードをテストにかける

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol3-gcp-serverless

mkdir -p functions_work
cp 05_playground/functions_src/public_api_receiver.py functions_work/public_api_receiver.py
```

まずはコピーした初期状態の `functions_work/public_api_receiver.py` に対して、ローカルの **`API Gateway ➔ Cloud Functions ➔ Pub/Sub` 実動エミュレータ** を走らせてみましょう！

```bash
python3 05_playground/scripts/simulate_gcp_public_api.py   --function-file functions_work/public_api_receiver.py   --target-env dev
```

エラーが検出されました！スターターの関数は以下の3点が未実装になっています。
1. **`X-Terra-Signature`（HMAC-SHA256 署名）と許可 `User-Agent` の検証がない** ため、外部からの偽造リクエストまで `202` で通してしまっている。
2. 受信イベントを正規化する際に **`"api_type": "cloud_public_api"`** が付与されていない。
3. Pub/Sub メッセージ属性（`attributes`）にルーティング用の `tenant` / `sys_code` / `env` / `api_type` がセットされていない。

---

## Step 2. 署名検証・共通スキーマ正規化・Pub/Sub 属性付与を備えた Cloud Functions ハンドラを実装する

VS Code で `functions_work/public_api_receiver.py` を開き、以下の実装に書き換えて保存しましょう。

```python
#!/usr/bin/env python3
"""Google Cloud Functions (Gen2) Public API Receiver (Falcon リレー: api_type=cloud_public_api)
API Gateway 背後で起動し、署名・UA検証後に正規化イベントを Gale Pub/Sub トピックへ Publish します。
"""
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import uuid

ALLOWED_PUBLIC_API_UA = (
    "Google-Alerts/",
    "AmazonSNS/",
    "CloudWatch/",
    "Terra-PublicAPI-Client/",
    "Datadog/",
)


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def handle_public_api_request(
    method: str,
    path: str,
    headers: dict[str, str],
    raw_body: bytes,
    pubsub_publisher,
) -> tuple[int, dict]:
    """
    API Gateway -> Cloud Functions Gen2 HTTP エントリポイント互換ハンドラ
    pubsub_publisher.publish(topic_name, data_bytes, **attributes) を呼び出して非同期中継する
    """
    if method.upper() != "POST" or not path.rstrip("/").endswith("/v1/alerts"):
        return 404, {"accepted": False, "error": "NOT_FOUND"}

    # 大文字・小文字を吸収してヘッダ取得
    hdr_low = {k.lower(): str(v) for k, v in headers.items()}
    ua = hdr_low.get("user-agent", "")
    if not any(ua.startswith(pref) for pref in ALLOWED_PUBLIC_API_UA):
        return 403, {"accepted": False, "error": "REJECTED_USER_AGENT"}

    secret = os.environ.get("PUBLIC_API_HMAC_SECRET", "")
    provided_sig = hdr_low.get("x-terra-signature", "").strip().lower()
    expected_sig = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest().lower()
    if not secret or not provided_sig or not hmac.compare_digest(provided_sig, expected_sig):
        return 401, {"accepted": False, "error": "INVALID_SIGNATURE"}

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except json.JSONDecodeError:
        return 400, {"accepted": False, "error": "INVALID_JSON"}

    tenant = str(payload.get("tenant") or "").strip()
    sys_code = str(payload.get("sys_code") or "").strip()
    title = str(payload.get("title") or "").strip()
    if not tenant or not sys_code or not title:
        return 400, {"accepted": False, "error": "MISSING_MANDATORY_FIELDS"}

    target_env = os.environ.get("STRATA_ENV", payload.get("env", "dev"))
    topic_name = os.environ["PUBSUB_TOPIC_NAME"]
    event_id = payload.get("event_id") or f"pubapi-{uuid.uuid4().hex[:10]}"

    normalized = {
        "event_id": event_id,
        "occurred_at": payload.get("occurred_at") or now_iso(),
        "api_type": "cloud_public_api",
        "tenant": tenant,
        "system": payload.get("system", "strata"),
        "sys_code": sys_code,
        "env": payload.get("env", target_env),
        "host": payload.get("host", f"{sys_code}-{target_env}-cloud01"),
        "severity": str(payload.get("severity", "critical")).lower(),
        "status": str(payload.get("status", "trigger")).lower(),
        "dedup_key": payload.get("dedup_key") or f"{tenant}:{sys_code}:public_api:{title[:36]}",
        "title": title,
        "message": payload.get("message", "Ingested via GCP Public API Gateway -> Functions -> Pub/Sub"),
    }

    msg_bytes = json.dumps(normalized, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    msg_id = pubsub_publisher.publish(
        topic_name,
        msg_bytes,
        api_type="cloud_public_api",
        tenant=tenant,
        sys_code=sys_code,
        env=normalized["env"],
    )

    return 202, {
        "accepted": True,
        "event_id": event_id,
        "api_type": "cloud_public_api",
        "pubsub_topic": topic_name,
        "message_id": msg_id,
    }
```

---

## Step 3. ローカルサーバーレスエミュレータで4シナリオ実動テストを実行する！

```bash
python3 05_playground/scripts/simulate_gcp_public_api.py   --function-file functions_work/public_api_receiver.py   --target-env dev
```

* シナリオ1（正規 Cloud Monitoring イベント）：`202 Accepted` ➔ Pub/Sub トピック `gal-dev-pubsub-publicapi` に属性付きで格納 PASS！
* シナリオ2（不正 `User-Agent` アクセス）：`403 REJECTED_USER_AGENT` で遮断 PASS！
* シナリオ3（改ざん署名リクエスト）：`401 INVALID_SIGNATURE` で遮断 PASS！
* シナリオ4（下流ワーカー異常メッセージの最大試行超過）：Dead Letter Topic `gal-dev-pubsub-dlq` へ自動隔離 PASS！

すべてクリアしたらコミット＆プッシュして PR セルフマージを行います。

```bash
git status
git add functions_work/public_api_receiver.py
git commit -m "Course 3 Vol.3 第3コマ：GCP Public API Cloud Functions 署名検証と Pub/Sub 中継処理を実装"
git push -u origin feature/c3vol3-gcp-serverless
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
