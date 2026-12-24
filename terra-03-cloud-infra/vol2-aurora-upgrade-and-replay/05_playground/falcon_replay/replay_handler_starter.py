#!/usr/bin/env python3
"""⚠️ 第5コマ改修用スターター：api_type 後方互換補完と Canyon HMAC-SHA256 署名ヘッダが未実装です！"""
import json
import os
import urllib.request


def lambda_handler(sqs_event: dict, context=None) -> dict:
    eap_url = os.environ["MESA_ASG_EAP_URL"]
    replayed = 0
    for rec in sqs_event.get("Records", []):
        envelope = json.loads(rec["body"])
        s3_obj = envelope["s3_object"]
        # ❌ api_type 補完なし、User-Agent / X-Terra-Signature 署名なしのため 403/401/400 で弾かれる！
        req = urllib.request.Request(
            eap_url,
            data=json.dumps(s3_obj).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 202:
                replayed += 1
    return {"replayed": replayed, "duplicates_skipped": 0}
