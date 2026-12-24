#!/usr/bin/env python3
"""⚠️ 第4コマ改修用スターター：report_code での Upsert と RESOLVED 遷移、および Slack 通知連携が欠落しています！"""
from datetime import datetime, timezone
import email
import sqlite3
import uuid


def init_zenith_report_db(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS zenith_incident_reports (
            report_code TEXT PRIMARY KEY,
            tenant TEXT NOT NULL,
            report_status TEXT NOT NULL,
            title TEXT NOT NULL,
            latest_body TEXT NOT NULL,
            update_count INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.commit()


def ingest_incident_report_mail(
    raw_eml: str,
    conn: sqlite3.Connection,
    slack_outbox: list[dict],
) -> dict:
    init_zenith_report_db(conn)
    msg = email.message_from_string(raw_eml)
    subject = (msg.get("Subject") or "").strip()
    body = str(msg.get_payload() or "").strip()
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # ❌ 毎回ランダムなIDで OPEN として INSERT するため、復旧報が届いても既存障害がクローズされず重複し、Slack 通知も飛ばない！
    fake_code = f"DUP-{uuid.uuid4().hex[:6]}"
    conn.execute(
        "INSERT INTO zenith_incident_reports VALUES (?, 'unknown', 'OPEN', ?, ?, 1, ?, ?)",
        (fake_code, subject, body, ts, ts),
    )
    conn.commit()
    return {"report_code": fake_code, "tenant": "unknown", "report_status": "OPEN", "update_count": 1}
