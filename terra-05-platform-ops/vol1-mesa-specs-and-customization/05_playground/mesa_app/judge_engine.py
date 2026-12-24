#!/usr/bin/env python3
"""Mesa (msa) 判定エンジン (現行バージョン：第1コマ動作確認 ＆ 第5コマ機能改修ベース)
⚠️ 現行の既知課題 (MESA-ENG-142):
  同一 dedup_key のオープン中インシデントが存在すると、たとえ warning -> critical へ重要度が悪化しても
  無条件に DEDUP_SUPPRESSED として握りつぶしてしまい、自動架電 (auto_call) が起動しません。
"""
from datetime import datetime, timezone
import json
import sqlite3


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_in_maintenance(event: dict, maint_windows: list[dict]) -> bool:
    ev_ts = event.get("occurred_at") or now_iso()
    for mw in maint_windows:
        if mw.get("tenant") and mw["tenant"] != event.get("tenant"):
            continue
        if mw.get("sys_code") and mw["sys_code"] != event.get("sys_code"):
            continue
        if mw.get("host") and mw["host"] != event.get("host"):
            continue
        if mw["start"] <= ev_ts <= mw["end"]:
            return True
    return False


def process_pending_raw_events(
    conn: sqlite3.Connection,
    maint_windows: list[dict] | None = None,
) -> list[dict]:
    maint_windows = maint_windows or []
    cur = conn.cursor()
    new_rows = cur.execute(
        "SELECT raw_id, payload_json FROM raw_events WHERE ingest_state = 'NEW' ORDER BY raw_id ASC"
    ).fetchall()

    decisions = []
    for raw_id, payload_str in new_rows:
        ev = json.loads(payload_str)
        ts = now_iso()
        tenant = ev["tenant"]
        sys_code = ev["sys_code"]
        env = ev.get("env", "prd")
        sev = str(ev.get("severity", "warning")).lower()
        status = str(ev.get("status", "trigger")).lower()
        dedup_key = ev.get("dedup_key") or f"{tenant}:{sys_code}:{ev.get('host', 'unk')}:{ev.get('title', '')[:32]}"

        # 1. 計画メンテナンス静観判定
        if is_in_maintenance(ev, maint_windows):
            cur.execute("UPDATE raw_events SET ingest_state = 'SUPPRESSED' WHERE raw_id = ?", (raw_id,))
            decisions.append({"raw_id": raw_id, "action": "MAINT_SUPPRESSED", "incident_id": None})
            continue

        open_inc = cur.execute(
            """
            SELECT incident_id, severity, occurrence_count, auto_call
              FROM incidents
             WHERE dedup_key = ? AND incident_status = 'OPEN'
            """,
            (dedup_key,),
        ).fetchone()

        # 2. 復旧イベント (resolve) による連動クローズ
        if status == "resolve":
            if open_inc:
                inc_id = open_inc[0]
                cur.execute(
                    "UPDATE incidents SET incident_status = 'RESOLVED', updated_at = ? WHERE incident_id = ?",
                    (ts, inc_id),
                )
                cur.execute("UPDATE raw_events SET ingest_state = 'PROCESSED' WHERE raw_id = ?", (raw_id,))
                decisions.append({"raw_id": raw_id, "action": "RESOLVED_INCIDENT", "incident_id": inc_id})
            else:
                cur.execute("UPDATE raw_events SET ingest_state = 'SUPPRESSED' WHERE raw_id = ?", (raw_id,))
                decisions.append({"raw_id": raw_id, "action": "ORPHAN_RESOLVE_IGNORED", "incident_id": None})
            continue

        # 3. 重複抑止 (TODO 第5コマ: warning -> critical 悪化時は ESCALATED_RETRIGGER として昇格・再通知させる！)
        if open_inc is not None:
            inc_id, prev_sev, occ_cnt, prev_call = open_inc
            new_cnt = int(occ_cnt) + 1
            cur.execute(
                "UPDATE incidents SET occurrence_count = ?, updated_at = ? WHERE incident_id = ?",
                (new_cnt, ts, inc_id),
            )
            cur.execute("UPDATE raw_events SET ingest_state = 'SUPPRESSED' WHERE raw_id = ?", (raw_id,))
            decisions.append({
                "raw_id": raw_id,
                "action": "DEDUP_SUPPRESSED",
                "incident_id": inc_id,
                "severity": prev_sev,
                "auto_call": bool(prev_call),
            })
            continue

        # 4. 新規インシデント起票
        inc_seq = cur.execute("SELECT COUNT(*) FROM incidents").fetchone()[0] + 1
        inc_id = f"INC-20261224-{inc_seq:04d}"
        auto_call = 1 if (env == "prd" and sev == "critical") else 0
        cur.execute(
            """
            INSERT INTO incidents
              (incident_id, source_raw_id, tenant, sys_code, env, host, api_type, severity,
               dedup_key, title, message, occurrence_count, incident_status, notify_state, auto_call, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'OPEN', 'PENDING', ?, ?, ?)
            """,
            (
                inc_id, raw_id, tenant, sys_code, env, ev.get("host", "unknown"), ev["api_type"],
                sev, dedup_key, ev.get("title", ""), ev.get("message", ""), auto_call, ts, ts,
            ),
        )
        cur.execute("UPDATE raw_events SET ingest_state = 'PROCESSED' WHERE raw_id = ?", (raw_id,))
        decisions.append({
            "raw_id": raw_id,
            "action": "CREATED_INCIDENT",
            "incident_id": inc_id,
            "severity": sev,
            "auto_call": bool(auto_call),
        })

    conn.commit()
    return decisions
