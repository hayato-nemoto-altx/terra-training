# 第4コマ：コンテンツ障害報メール受信から Zenith DB 登録・Slack 通知までの連携検証（約40分）

全体構成図のカラム④上部にある統合ダッシュボードポータル **`Zenith`（`znt`）** には、システムの自動メトリクスだけでなく、サービス運用担当者が発信した **「コンテンツ障害報メール（`[障害報]` ／ `[復旧報]`）」を自動受信（GAS ➔ API GW ➔ Cloud Functions）して `Zenith` の障害報 DB に登録・更新し、同時に運用 Slack へ周知するパイプライン** が備わっています。

第4コマでは、現在発生している「復旧報メールが届いたのにポータル上で障害中バナーが消えず、重複レコードが増えてしまうバグ」を改修し、発生〜続報〜復旧の一連のライフサイクル検証を通します！

---

## Step 1. 作業ブランチを切り、壊れた初期障害報インジェスタの挙動を確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c5vol1-zenith-incident-report

mkdir -p mesa_work
cp 05_playground/mesa_app/zenith_report_ingestor_starter.py mesa_work/zenith_report_ingestor.py
```

まずはスターターコードに対して、3通の連続メール（① `[障害報][REP-2026-041]` 決済遅延発生 ➔ ② `[続報][REP-2026-041]` 原因特定中 ➔ ③ `[復旧報][REP-2026-041]` 復旧完了）を流し込むテストを実行してみましょう！

```bash
python3 05_playground/scripts/test_mesa_pipeline.py   --mode zenith   --zenith-file mesa_work/zenith_report_ingestor.py
```

### 判明した3つのバグ
1. 件名から管理番号（`REP-2026-041`）を抽出して **`UPSERT`（既存レコードの更新）をしていない** ため、同じ障害の続報・復旧報が届くたびに別々の `OPEN` レコードが3行作られてしまっている！
2. `[復旧報]`（または `[RESOLVED]`）のときに DB ステータスが **`RESOLVED`** へ更新されていない。
3. DB 更新後に運用 Slack（`#service-status-notice`）への通知ペイロードが送出されていない。

---

## Step 2. `report_code` 冪等 Upsert・ステータス遷移・Slack 連携を備えたインジェスタを実装する

VS Code で `mesa_work/zenith_report_ingestor.py` を開き、以下の実装に書き換えて保存しましょう。

```python
#!/usr/bin/env python3
"""Zenith (znt) コンテンツ障害報メール自動取込パイプライン (Mail/GAS -> APIGW -> Functions -> Zenith DB & Slack)"""
from datetime import datetime, timezone
import email
import re
import sqlite3

SUBJECT_RE = re.compile(r"\[(障害報|続報|復旧報|INCIDENT|UPDATE|RESOLVED)\]\[([A-Z0-9_-]+)\]\[([A-Za-z0-9_-]+)\]\s*(.+)")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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
    """
    件名フォーマット: `[種別][管理番号][テナント名] タイトル`
    例: `[障害報][REP-2026-041][terramart] クレジットカード決済の一部遅延について`
    """
    init_zenith_report_db(conn)
    msg = email.message_from_string(raw_eml)
    subject = (msg.get("Subject") or "").strip()

    m = SUBJECT_RE.search(subject)
    if not m:
        raise ValueError(f"Unsupported incident report mail subject format: {subject!r}")

    kind, report_code, tenant_raw, clean_title = m.groups()
    tenant = tenant_raw.lower()
    body = str(msg.get_payload() or "").strip()
    ts = now_iso()

    if kind in ("復旧報", "RESOLVED"):
        new_status = "RESOLVED"
        emoji = "✅"
    elif kind in ("続報", "UPDATE"):
        new_status = "INVESTIGATING"
        emoji = "🔄"
    else:
        new_status = "OPEN"
        emoji = "🚨"

    cur = conn.cursor()
    existing = cur.execute(
        "SELECT update_count FROM zenith_incident_reports WHERE report_code = ?",
        (report_code,),
    ).fetchone()

    if existing is None:
        cur.execute(
            """
            INSERT INTO zenith_incident_reports
              (report_code, tenant, report_status, title, latest_body, update_count, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (report_code, tenant, new_status, clean_title, body, ts, ts),
        )
        upd_cnt = 1
    else:
        upd_cnt = int(existing[0]) + 1
        cur.execute(
            """
            UPDATE zenith_incident_reports
               SET report_status = ?,
                   title = ?,
                   latest_body = ?,
                   update_count = ?,
                   updated_at = ?
             WHERE report_code = ?
            """,
            (new_status, clean_title, body, upd_cnt, ts, report_code),
        )
    conn.commit()

    slack_msg = {
        "channel": "#service-status-notice",
        "username": "zenith-incident-portal",
        "text": f"{emoji} [{kind}][{report_code}] (tenant:{tenant} / status:{new_status}) {clean_title}
{body}",
    }
    slack_outbox.append(slack_msg)

    return {
        "report_code": report_code,
        "tenant": tenant,
        "report_status": new_status,
        "update_count": upd_cnt,
    }
```

---

## Step 3. 障害報 ➔ 続報 ➔ 復旧報のライフサイクル検証を通して PR マージ！

```bash
python3 05_playground/scripts/test_mesa_pipeline.py   --mode zenith   --zenith-file mesa_work/zenith_report_ingestor.py
```

* 3通受信後の `zenith_incident_reports` 行数：**重複なしの `1行`（`update_count = 3`）**
* 最終ステータス：**`OPEN` ➔ `INVESTIGATING` ➔ `RESOLVED` へ正常遷移！**
* Slack `#service-status-notice` 通知：**発生・続報・復旧の3通すべて正常配信！**

`✅ PASS` を確認したらコミット＆プッシュし、PR セルフマージを行います。

```bash
git status
git add mesa_work/zenith_report_ingestor.py
git commit -m "Course 5 Vol.1 第4コマ：Zenith コンテンツ障害報メールの冪等UpsertとSlack通知連携を実装"
git push -u origin feature/c5vol1-zenith-incident-report
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
