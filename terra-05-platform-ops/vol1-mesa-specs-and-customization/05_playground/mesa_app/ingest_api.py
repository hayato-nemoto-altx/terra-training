#!/usr/bin/env python3
"""Mesa (msa) 取込AP & Caldera (cld) 2層DB スキーマ初期化モジュール (Python 3 標準 sqlite3)"""
from datetime import datetime, timezone
import json
import sqlite3

VALID_API_TYPES = {"datadog_webhook", "zabbix_action", "cloud_public_api", "remote_mail"}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def create_caldera_sqlite() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.executescript("""
        CREATE TABLE raw_events (
            raw_id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL,
            api_type TEXT NOT NULL,
            tenant TEXT NOT NULL,
            sys_code TEXT NOT NULL,
            env TEXT NOT NULL,
            severity TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            ingest_state TEXT NOT NULL DEFAULT 'NEW',
            received_at TEXT NOT NULL
        );

        CREATE TABLE incidents (
            incident_id TEXT PRIMARY KEY,
            source_raw_id INTEGER NOT NULL,
            tenant TEXT NOT NULL,
            sys_code TEXT NOT NULL,
            env TEXT NOT NULL,
            host TEXT NOT NULL,
            api_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            dedup_key TEXT NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            occurrence_count INTEGER NOT NULL DEFAULT 1,
            incident_status TEXT NOT NULL DEFAULT 'OPEN',
            notify_state TEXT NOT NULL DEFAULT 'PENDING',
            auto_call INTEGER NOT NULL DEFAULT 0,
            ticket_ref TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
    """)
    conn.commit()
    return conn


def ingest_raw_event(conn: sqlite3.Connection, payload: dict) -> int:
    api_type = payload.get("api_type", "")
    if api_type not in VALID_API_TYPES:
        raise ValueError(f"Unsupported api_type: {api_type!r}")
    for req_k in ("tenant", "sys_code", "title"):
        if not payload.get(req_k):
            raise ValueError(f"Missing required field: {req_k}")

    ev = {
        "event_id": payload.get("event_id") or f"evt-{now_iso()}",
        "occurred_at": payload.get("occurred_at") or now_iso(),
        "api_type": api_type,
        "tenant": str(payload["tenant"]).lower(),
        "system": payload.get("system", payload["sys_code"]),
        "sys_code": str(payload["sys_code"]).lower(),
        "env": payload.get("env", "prd"),
        "host": payload.get("host", f"{payload['sys_code']}-prd-01"),
        "severity": str(payload.get("severity", "warning")).lower(),
        "status": str(payload.get("status", "trigger")).lower(),
        "dedup_key": payload.get("dedup_key") or f"{payload['tenant']}:{payload['sys_code']}:{payload.get('host', '01')}:{payload['title'][:32]}",
        "title": payload["title"],
        "message": payload.get("message", payload["title"]),
    }

    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO raw_events (event_id, api_type, tenant, sys_code, env, severity, payload_json, ingest_state, received_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'NEW', ?)
        """,
        (ev["event_id"], ev["api_type"], ev["tenant"], ev["sys_code"], ev["env"], ev["severity"], json.dumps(ev, ensure_ascii=False), now_iso()),
    )
    conn.commit()
    return int(cur.lastrowid)
