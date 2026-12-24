#!/usr/bin/env python3
"""Falcon (flc) 高速取込リレー AWS Lambda ハンドラ (Python 3 標準ライブラリ完結)
Gale (S3 + SQS) 経由で届いた遠隔監視アラートメール (.eml) およびセンサー JSON を共通スキーマへ正規化し、
Canyon 境界検問ヘッダ (User-Agent: Terra-Falcon-Relay/1.0, X-Terra-Signature) を付与して Mesa 取込APへ転送します。
"""
from datetime import datetime, timezone
import email
import hashlib
import hmac
import json
import os
import re
import urllib.request

TENANT_BY_CODE = {
    "vrt": "veritasmedia",
    "atc": "atlascargo",
    "mrd": "meridiantravel",
    "tmr": "terramart",
    "tpy": "terrapay",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_eml_alert(raw_eml: str, object_key: str) -> dict:
    msg = email.message_from_string(raw_eml)
    subject = (msg.get("Subject") or "").strip()
    sender = (msg.get("From") or "").strip()
    tenant_hdr = (msg.get("X-Terra-Tenant-Code") or "").strip().lower()

    if not subject or "[ALERT" not in subject.upper():
        raise ValueError(f"Invalid or corrupted remote alert mail (missing [ALERT] subject) in key={object_key}")

    # Infer tenant code from header or S3 prefix incoming/<code_or_tenant>/
    parts = object_key.split("/")
    prefix_code = parts[1].lower() if len(parts) >= 3 and parts[0] == "incoming" else ""
    t_code = tenant_hdr or prefix_code or "vrt"
    tenant = TENANT_BY_CODE.get(t_code, t_code)

    body = msg.get_payload()
    if isinstance(body, list):
        body = "\n".join(str(p) for p in body)
    body_str = str(body).strip()

    host_m = re.search(r"Host:\s*([a-zA-Z0-9._-]+)", body_str)
    sev_m = re.search(r"Severity:\s*(CRITICAL|WARNING|INFO)", body_str, flags=re.IGNORECASE)
    host = host_m.group(1) if host_m else f"{t_code}-prd-remote01"
    severity = sev_m.group(1).lower() if sev_m else ("critical" if "CRITICAL" in subject.upper() else "warning")

    return {
        "event_id": f"flc-mail-{hashlib.sha1((object_key + subject).encode('utf-8')).hexdigest()[:10]}",
        "occurred_at": now_iso(),
        "api_type": os.environ.get("DEFAULT_API_TYPE", "remote_mail"),
        "tenant": tenant,
        "system": "falcon",
        "sys_code": "flc",
        "env": "prd",
        "host": host,
        "severity": severity,
        "status": "resolve" if "RESOLVED" in subject.upper() else "trigger",
        "dedup_key": f"{tenant}:remote_mail:{host}:{subject[:36]}",
        "title": subject,
        "message": f"Remote mail from {sender} (s3_key={object_key}): {body_str[:240]}",
    }


def parse_json_alert(raw_json: str, object_key: str) -> dict:
    data = json.loads(raw_json)
    if not data.get("title") or not (data.get("tenant") or data.get("tenant_code")):
        raise ValueError(f"Missing mandatory fields (tenant/title) in S3 JSON alert key={object_key}")

    t_code = str(data.get("tenant_code", "")).lower()
    tenant = data.get("tenant") or TENANT_BY_CODE.get(t_code, "unknown")
    sys_code = data.get("sys_code", "flc")
    host = data.get("host", f"{t_code or sys_code}-prd-sensor01")
    api_type = data.get("api_type") or os.environ.get("DEFAULT_API_TYPE", "remote_mail")

    return {
        "event_id": data.get("event_id") or f"flc-json-{hashlib.sha1(object_key.encode('utf-8')).hexdigest()[:10]}",
        "occurred_at": data.get("occurred_at") or now_iso(),
        "api_type": api_type,
        "tenant": tenant,
        "system": data.get("system", "falcon"),
        "sys_code": sys_code,
        "env": data.get("env", "prd"),
        "host": host,
        "severity": str(data.get("severity", "critical")).lower(),
        "status": str(data.get("status", "trigger")).lower(),
        "dedup_key": data.get("dedup_key") or f"{tenant}:{sys_code}:{host}:{data['title'][:36]}",
        "title": data["title"],
        "message": data.get("message", f"Remote JSON event ingested from {object_key}"),
    }


def forward_to_mesa(normalized_payload: dict) -> int:
    mesa_url = os.environ["MESA_INGEST_URL"]
    secret = os.environ["FALCON_HMAC_SECRET"].encode("utf-8")
    body_bytes = json.dumps(normalized_payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    sig = hmac.new(secret, body_bytes, hashlib.sha256).hexdigest()

    req = urllib.request.Request(
        mesa_url,
        data=body_bytes,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Terra-Falcon-Relay/1.0",
            "X-Terra-Signature": sig,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        return resp.status


def lambda_handler(event: dict, context=None) -> dict:
    """SQS イベントレコードを受け取り、内包された S3 オブジェクト本文を正規化して Mesa へ転送する
    ※ パース失敗時は例外を送出し、SQS の redrive_policy (maxReceiveCount=3) により DLQ へ退避させる
    """
    processed = 0
    for sqs_rec in event.get("Records", []):
        s3_event = json.loads(sqs_rec["body"])
        object_key = s3_event["object_key"]
        raw_content = s3_event["raw_content"]

        if object_key.endswith(".eml"):
            normalized = parse_eml_alert(raw_content, object_key)
        else:
            normalized = parse_json_alert(raw_content, object_key)

        status_code = forward_to_mesa(normalized)
        if status_code not in (200, 201, 202):
            raise RuntimeError(f"Mesa ingest returned unexpected HTTP {status_code}")
        processed += 1

    return {"processed": processed}
