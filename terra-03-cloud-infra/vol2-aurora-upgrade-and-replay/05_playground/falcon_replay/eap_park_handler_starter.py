#!/usr/bin/env python3
"""⚠️ 第3・4コマ改修用スターター：DBメンテ退避 (maint_mode) と api_type 自動確定が未実装です！"""
from datetime import datetime, timezone
from pathlib import Path
import uuid


def handle_incoming_alert(
    headers: dict[str, str],
    raw_payload: dict,
    *,
    maint_mode: bool,
    caldera_db_online: bool,
    s3_park_dir: Path,
    caldera_event_db: dict[str, dict],
) -> tuple[int, dict]:
    # ❌ maint_mode=True でもそのまま DB へ書き込もうとするため、DBメンテ中に 502 ロストが発生する！
    if not caldera_db_online:
        return 502, {"accepted": False, "error": "CALDERA_DB_UNREACHABLE"}

    event_id = raw_payload.get("event_id") or f"evt-{uuid.uuid4().hex[:10]}"
    caldera_event_db[event_id] = {
        **raw_payload,
        "event_id": event_id,
        "stored_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    return 202, {"accepted": True, "mode": "stored_in_caldera", "event_id": event_id}
