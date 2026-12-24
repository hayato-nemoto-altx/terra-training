# 第5コマ：メンテ明け再連携パイプライン（S3 ➔ SQS ➔ Falcon Lambda ➔ Mesa asg-eap）実装と検証（約40分）

`Caldera` DB の Aurora MySQL 8.0 アップグレードが完了し、`Mesa` 取込AP Auto Scaling Group（**`msa-prd-asg-eap`**）が通常モード（`DB_MAINT_MODE=false`）に復帰しました！
ここで、メンテナンス中に `Gale` S3 バケットへ退避していたアラート群を **`S3 ➔ 再連携専用 SQS ➔ Falcon Replay Lambda ➔ Mesa asg-eap (/ingest)`** のルートで一括再連携（Replay）するハンドラを完成させます。

---

## Step 1. 作業ブランチを切り、未完成の再連携スターターを確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol2-maint-replay-lambda

cp 05_playground/falcon_replay/replay_handler_starter.py falcon_work/replay_handler.py
```

まずはスターターのまま E2E 再連携テストを実行して、何が足りないか確認しましょう！

```bash
python3 05_playground/scripts/test_maint_replay_flow.py   --phase full-replay   --eap-handler mesa_park_work/eap_park_handler.py   --normalizer falcon_work/s3_alert_normalizer.py   --replay-handler falcon_work/replay_handler.py
```
スターターは第4コマの `ensure_s3_alert_api_type()` を呼んでおらず、また `Canyon` / `Mesa` 検問に必要な `X-Terra-Signature`（HMAC-SHA256 署名）も付けていないため再連携に失敗します。

---

## Step 2. `Falcon` メンテ明け再連携ハンドラ（`falcon_work/replay_handler.py`）を実装する

VS Code で `falcon_work/replay_handler.py` を開き、以下の4ステップを実行する本番仕様コードに書き換えて保存しましょう。

1. SQS メッセージから退避 S3 キーと JSON 本文を取り出す。
2. 第4コマで作成した **`ensure_s3_alert_api_type()`** を通して、新形式・旧形式問わず確実に `api_type` を揃える（元の **`event_id` は絶対に書き換えず維持** する！）。
3. `User-Agent: Terra-Falcon-Relay/1.0`、`X-Terra-Replay: true`、および最終 JSON バイト列に対する **`X-Terra-Signature`（HMAC-SHA256）** を計算して `MESA_ASG_EAP_URL` へ POST する。
4. `202`（新規格納）または `200`（`duplicate_ignored`：SQS 重複配信時の冪等スキップ成功）なら成功とし、それ以外（`5xx` 等）は例外を送出して SQS リトライ／DLQ 保護に委ねる。

```python
#!/usr/bin/env python3
"""Falcon (flc) DBメンテ明け一括再連携 Lambda ハンドラ (S3 -> SQS -> Falcon -> Mesa asg-eap)"""
import hashlib
import hmac
import json
import os
from pathlib import Path
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
from s3_alert_normalizer import ensure_s3_alert_api_type


def post_replay_to_mesa_eap(eap_url: str, secret: str, payload: dict) -> tuple[int, dict]:
    body_bytes = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    sig_hex = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()

    req = urllib.request.Request(
        eap_url,
        data=body_bytes,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Terra-Falcon-Relay/1.0",
            "X-Terra-Signature": sig_hex,
            "X-Terra-Replay": "true",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def lambda_handler(sqs_event: dict, context=None) -> dict:
    eap_url = os.environ["MESA_ASG_EAP_URL"]
    secret = os.environ["FALCON_HMAC_SECRET"]

    replayed = 0
    duplicates_skipped = 0

    for rec in sqs_event.get("Records", []):
        envelope = json.loads(rec["body"])
        s3_key = envelope["s3_key"]
        s3_obj = envelope["s3_object"]

        # 1. api_type 検証および旧形式の後方互換補完（元の event_id はそのまま保持）
        normalized = ensure_s3_alert_api_type(s3_obj, s3_key=s3_key)

        # 2. Mesa asg-eap へ署名付き再連携
        code, res_body = post_replay_to_mesa_eap(eap_url, secret, normalized)
        if code == 202:
            replayed += 1
        elif code == 200 and res_body.get("mode") == "duplicate_ignored":
            duplicates_skipped += 1
        else:
            raise RuntimeError(f"Replay to Mesa asg-eap failed (HTTP {code}): {res_body}")

    return {"replayed": replayed, "duplicates_skipped": duplicates_skipped}
```

---

## Step 3. メンテ突入 ➔ S3 退避 ➔ DB 復帰 ➔ SQS 重複込み一括再連携の通し検証を実行する！

```bash
python3 05_playground/scripts/test_maint_replay_flow.py   --phase full-replay   --eap-handler mesa_park_work/eap_park_handler.py   --normalizer falcon_work/s3_alert_normalizer.py   --replay-handler falcon_work/replay_handler.py
```

* メンテ中に届いた 4種 `api_type` のアラート ＋ 旧形式（`api_type` 欠落）S3 アラートの **全5件が1件の欠損もなく `Caldera` 8.0 DB に復元** された！
* わざと SQS から同じメッセージを2回配信したテストでも、**`duplicate_ignored` が働いて二重登録 `0件`（厳密に5件のみ格納）** が証明された！

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add falcon_work/replay_handler.py
git commit -m "Course 3 Vol.2 第5コマ：S3->SQS->Falcon->Mesa asg-eap の冪等メンテ再連携ハンドラを実装"
git push -u origin feature/c3vol2-maint-replay-lambda
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
