#!/usr/bin/env python3
"""⚠️ 第2コマ改修用スターター：IP CIDR制限・User-Agent検問・Twilio HMAC-SHA1 Base64署名検証が未実装です！"""
import hashlib
import hmac


def compute_terra_hmac_sha256(secret: str, raw_body: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


def compute_twilio_signature(auth_token: str, full_callback_url: str, form_params: dict[str, str]) -> str:
    # TODO(第2コマ): URL + キー昇順 key+value の HMAC-SHA1 Base64 を実装してください
    return ""


def verify_canyon_ingest_request(
    client_ip: str,
    headers: dict[str, str],
    raw_body: bytes,
    shared_secret: str,
) -> tuple[bool, int, str]:
    # ❌ IP制限も User-Agent 検問も署名チェックもせず 200 OK を返してしまっている！
    return True, 200, "OK"


def verify_raven_twilio_callback(
    client_ip: str,
    headers: dict[str, str],
    full_callback_url: str,
    form_params: dict[str, str],
    twilio_auth_token: str,
) -> tuple[bool, int, str]:
    # ❌ X-Twilio-Signature 検証が未実装のため、第三者が偽の架電完了コールバックを送れてしまう！
    return True, 200, "OK"
