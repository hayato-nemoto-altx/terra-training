#!/usr/bin/env python3
"""商用障害スナップショット (caldera_snapshot.sql) を内蔵 SQLite 2層DB (event_db / core_db) としてロードし SQL 調査するツール"""
import argparse
from pathlib import Path
import sqlite3

SNAPSHOT_SQL = Path(__file__).resolve().parent.parent / "prod_incident_dump" / "caldera_snapshot.sql"


def open_prod_dump_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("ATTACH DATABASE ':memory:' AS event_db")
    conn.execute("ATTACH DATABASE ':memory:' AS core_db")
    conn.executescript(SNAPSHOT_SQL.read_text(encoding="utf-8"))
    conn.commit()
    return conn


def format_table(headers: list[str], rows: list[tuple]) -> str:
    s_rows = [[("NULL" if v is None else str(v)) for v in r] for r in rows]
    widths = [len(h) for h in headers]
    for sr in s_rows:
        for i, c in enumerate(sr):
            widths[i] = max(widths[i], len(c))
    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    hdr = "|" + "|".join(f" {h.ljust(widths[i])} " for i, h in enumerate(headers)) + "|"
    lines = [sep, hdr, sep]
    for sr in s_rows:
        lines.append("|" + "|".join(f" {c.ljust(widths[i])} " for i, c in enumerate(sr)) + "|")
    lines.append(sep)
    lines.append(f"({len(s_rows)} rows)")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Query Production Caldera 2-Tier Snapshot (event_db / core_db)")
    parser.add_argument("-q", "--query", help="実行する SQL 文")
    parser.add_argument("-f", "--file", help="実行する .sql ファイルパス")
    parser.add_argument("--self-test", action="store_true", help="スナップショットDBのロード確認")
    args = parser.parse_args()

    conn = open_prod_dump_conn()
    try:
        if args.self_test:
            c_raw = conn.execute("SELECT COUNT(*) FROM event_db.raw_events").fetchone()[0]
            c_inc = conn.execute("SELECT COUNT(*) FROM core_db.incidents").fetchone()[0]
            assert c_raw == 10 and c_inc == 9
            print("✅ Production Incident Dump 2-Tier DB (event_db / core_db) Ready!")
            return

        if not args.query and not args.file:
            raise SystemExit("❌ `-q \"SELECT ...\"` または `-f <file.sql>` を指定してください。")

        sql_txt = args.query if args.query else Path(args.file).read_text(encoding="utf-8")
        cur = conn.execute(sql_txt)
        headers = [d[0] for d in (cur.description or [])]
        rows = cur.fetchall()
    except Exception as exc:
        raise SystemExit(f"❌ SQL実行エラー: {exc}")
    finally:
        conn.close()

    print("* Caldera Production Dump Inspector (schemas: event_db, core_db)")
    print(format_table(headers, rows))


if __name__ == "__main__":
    main()
