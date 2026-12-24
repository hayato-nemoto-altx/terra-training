# 第5コマ：【機能改修】Mesa 判定エンジンの機能改修（重要度エスカレーション突破）と自動回帰テスト実装（約40分）

いよいよ本巻の技術的クライマックスである **`Mesa` 判定エンジン（`judge_engine.py`）の本体機能改修と自動回帰テスト実装** です！

第1コマの動作確認で見つけた仕様上の欠陥を思い出してください。
> **【改修チケット：MESA-ENG-142】同一 `dedup_key` における `warning ➔ critical` 重要度エスカレーション突破対応**
> 現行の `judge_engine.py` は、同じ `dedup_key` のオープン中インシデントが `core_db.incidents` に存在すると無条件で重複抑止（`SUPPRESSED_DEDUP`）にしてしまいます。そのため、最初にディスク 80% の `warning`（チャット通知のみ・電話架電なし）でインシデントが作られた数分後、ディスク 98% の **`critical`（本来は夜間自動架電が必要！）** に悪化しても重複扱いされてしまい、**自動架電（`auto_call`）が一度も鳴らない見逃し事故** が発生しました。

座学③で学んだ **「4パターンの境界条件」** を守り、既存の重複抑止や環境ガードを一切壊さずに改修＋`unittest` 自動回帰テストを実装しましょう！

---

## Step 1. 作業ブランチを切り、現行エンジンコードと回帰テスト雛形をコピーする

```bash
git checkout main
git pull origin main
git checkout -b feature/c5vol1-mesa-engine-escalation

mkdir -p mesa_work
cp 05_playground/mesa_app/judge_engine.py mesa_work/judge_engine.py
cp 05_playground/mesa_app/test_judge_regression_starter.py mesa_work/test_judge_regression.py
```

まずは現行のままエンジン検証モードを走らせ、エスカレーションシナリオが失敗することを確認します。

```bash
python3 05_playground/scripts/test_mesa_pipeline.py   --mode engine   --engine-file mesa_work/judge_engine.py   --test-file mesa_work/test_judge_regression.py
```

---

## Step 2. `mesa_work/judge_engine.py` に重要度ランク比較（エスカレーション突破）を実装する

VS Code で `mesa_work/judge_engine.py` を開き、重複チェックを行っている箇所を確認します。
重要度ランク辞書 `SEVERITY_RANK = {"info": 1, "warning": 2, "critical": 3}` を使い、オープン中インシデント（`open_inc`）が見つかったときの分岐を以下の2通りに精緻化します！

1. **新着イベントの重要度ランクが既存より厳密に高い場合（例：`warning(2)` ➔ `critical(3)`）**：
   - `core_db.incidents` の `severity` を新しい重要度（`"critical"`）へ昇格更新し、`occurrence_count` を `+1`、`notify_state = 'PENDING'` に戻し、`auto_call`（`env == "prd"` かつ `new_sev == "critical"` なら `1`）を再評価して **`action = "ESCALATED_RETRIGGER"`** として `Raven` 再通知対象にする！
2. **新着イベントの重要度ランクが既存と同じ、または低い場合（`warning ➔ warning`, `critical ➔ critical`, `critical ➔ warning`）**：
   - 従来通り `severity` は変更せず（`critical` 対応中に `warning` が来ても絶対に格下げしない！）、`occurrence_count` だけ `+1` して **`action = "DEDUP_SUPPRESSED"`** にする。

`mesa_work/judge_engine.py` の該当ブロック（`if open_inc is not None:` 部分）を以下のように書き換えて保存しましょう（ファイル全体の完全コード例です）。

```python
#!/usr/bin/env python3
"""Mesa (msa) 判定エンジン: 2層DB (event_db -> core_db) 重要度エスカレーション突破対応版"""
from datetime import datetime, timezone
import json
import sqlite3

SEVERITY_RANK = {"info": 1, "warning": 2, "critical": 3}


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

        # オープン中インシデントを検索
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

        # 3. 既存オープン中インシデントがある場合の重複抑止 vs 重要度エスカレーション突破！
        if open_inc is not None:
            inc_id, prev_sev, occ_cnt, prev_call = open_inc
            new_cnt = int(occ_cnt) + 1

            if SEVERITY_RANK.get(sev, 0) > SEVERITY_RANK.get(prev_sev, 0):
                # ★機能改修: warning -> critical 等の重要度悪化時は抑止を突破して昇格＆再通知！
                auto_call = 1 if (env == "prd" and sev == "critical") else int(prev_call)
                cur.execute(
                    """
                    UPDATE incidents
                       SET severity = ?,
                           occurrence_count = ?,
                           notify_state = 'PENDING',
                           auto_call = ?,
                           updated_at = ?
                     WHERE incident_id = ?
                    """,
                    (sev, new_cnt, auto_call, ts, inc_id),
                )
                cur.execute("UPDATE raw_events SET ingest_state = 'PROCESSED' WHERE raw_id = ?", (raw_id,))
                decisions.append({
                    "raw_id": raw_id,
                    "action": "ESCALATED_RETRIGGER",
                    "incident_id": inc_id,
                    "severity": sev,
                    "auto_call": bool(auto_call),
                })
            else:
                # 同一または低い重要度の連発は従来通り重複抑止 (格下げもしない)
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

        # 4. 新規インシデント起票 (本番かつ critical のみ自動架電 ON)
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
```

---

## Step 3. 自動回帰テスト（`mesa_work/test_judge_regression.py`）にエスカレーション＆格下げ防止テストを追加して実行する！

VS Code で `mesa_work/test_judge_regression.py` を開き、`TODO` になっている `test_warning_to_critical_escalation_and_no_downgrade` メソッドを実装して、以下のコマンドで標準 `unittest` スイートとエンジン検証を一括実行しましょう！

```bash
cat << 'EOF' > mesa_work/test_judge_regression.py
#!/usr/bin/env python3
"""Mesa 判定エンジン 自動回帰テストスイート (Python 標準 unittest)"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "05_playground" / "mesa_app"))
from ingest_api import create_caldera_sqlite, ingest_raw_event

sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge_engine import process_pending_raw_events


class TestMesaJudgeEngineRegression(unittest.TestCase):
    def setUp(self):
        self.conn = create_caldera_sqlite()

    def tearDown(self):
        self.conn.close()

    def test_same_severity_deduplication_preserved(self):
        """既存仕様回帰: 同一重要度(critical -> critical)の連発は重複抑止されること"""
        ev = {
            "api_type": "datadog_webhook", "tenant": "terramart", "sys_code": "bsn",
            "env": "prd", "host": "bsn-prd-api01", "severity": "critical", "status": "trigger",
            "dedup_key": "tmr:bsn:timeout", "title": "PGW timeout",
        }
        ingest_raw_event(self.conn, ev)
        ingest_raw_event(self.conn, ev)
        res = process_pending_raw_events(self.conn)
        self.assertEqual(res[0]["action"], "CREATED_INCIDENT")
        self.assertEqual(res[1]["action"], "DEDUP_SUPPRESSED")

    def test_non_prod_never_triggers_auto_call(self):
        """既存仕様回帰: stg 環境の critical は auto_call=False に抑止されること"""
        ingest_raw_event(self.conn, {
            "api_type": "datadog_webhook", "tenant": "terramart", "sys_code": "cht",
            "env": "stg", "host": "cht-stg-api01", "severity": "critical", "status": "trigger",
            "dedup_key": "tmr:cht:stg_err", "title": "Stg test",
        })
        res = process_pending_raw_events(self.conn)
        self.assertFalse(res[0]["auto_call"])

    def test_warning_to_critical_escalation_and_no_downgrade(self):
        """新規改修検証: warning -> critical はエスカレーション突破し、その後の critical -> warning では格下げしないこと"""
        base = {
            "api_type": "zabbix_action", "tenant": "atlascargo", "sys_code": "flc",
            "env": "prd", "host": "flc-prd-wrk01", "status": "trigger",
            "dedup_key": "atc:flc:disk_usage", "title": "Disk usage high",
        }
        # 1. 初回 warning (auto_call=False)
        ingest_raw_event(self.conn, {**base, "severity": "warning"})
        r1 = process_pending_raw_events(self.conn)[0]
        self.assertEqual(r1["action"], "CREATED_INCIDENT")
        self.assertFalse(r1["auto_call"])

        # Simulate Raven having already sent the initial warning chat notice
        self.conn.execute("UPDATE incidents SET notify_state = 'SENT' WHERE incident_id = ?", (r1["incident_id"],))
        self.conn.commit()

        # 2. 悪化 critical 到着 -> ESCALATED_RETRIGGER & auto_call=True & notify_state='PENDING'
        ingest_raw_event(self.conn, {**base, "severity": "critical"})
        r2 = process_pending_raw_events(self.conn)[0]
        self.assertEqual(r2["action"], "ESCALATED_RETRIGGER")
        self.assertEqual(r2["severity"], "critical")
        self.assertTrue(r2["auto_call"])

        # 3. 後から遅れて warning が届いても critical から格下げせず DEDUP_SUPPRESSED になること
        ingest_raw_event(self.conn, {**base, "severity": "warning"})
        r3 = process_pending_raw_events(self.conn)[0]
        self.assertEqual(r3["action"], "DEDUP_SUPPRESSED")
        self.assertEqual(r3["severity"], "critical")


if __name__ == "__main__":
    unittest.main()
EOF

python3 -m unittest mesa_work/test_judge_regression.py -v
python3 05_playground/scripts/test_mesa_pipeline.py   --mode engine   --engine-file mesa_work/judge_engine.py   --test-file mesa_work/test_judge_regression.py
```

全テストケースが `ok` となり、`✅ PASS` が表示されました！

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add mesa_work/judge_engine.py mesa_work/test_judge_regression.py
git commit -m "Course 5 Vol.1 第5コマ：Mesa 判定エンジンの重要度エスカレーション突破改修と自動回帰テストを実装"
git push -u origin feature/c5vol1-mesa-engine-escalation
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
