#!/usr/bin/env python3
"""内蔵SQLite上で Caldera 2層DB (event_db / core_db) を構築し、SQLを実行・表形式出力するシミュレータ"""
import argparse
from pathlib import Path
import sqlite3

INIT_SQL = Path(__file__).resolve().parent.parent / "sql" / "init_caldera_mock.sql"


def create_caldera_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("ATTACH DATABASE ':memory:' AS event_db")
    conn.execute("ATTACH DATABASE ':memory:' AS core_db")
    conn.executescript(INIT_SQL.read_text(encoding="utf-8"))
    conn.commit()
    return conn


def format_table(headers: list[str], rows: list[tuple]) -> str:
    s_rows = [[("NULL" if v is None else str(v)) for v in r] for r in rows]
    widths = [len(h) for h in headers]
    for sr in s_rows:
        for i, cell in enumerate(sr):
            widths[i] = max(widths[i], len(cell))
    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    hdr = "|" + "|".join(f" {h.ljust(widths[i])} " for i, h in enumerate(headers)) + "|"
    out = [sep, hdr, sep]
    for sr in s_rows:
        out.append("|" + "|".join(f" {c.ljust(widths[i])} " for i, c in enumerate(sr)) + "|")
    out.append(sep)
    out.append(f"({len(s_rows)} rows)")
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description="Caldera 2層DB (event_db / core_db) SQLシミュレータ")
    parser.add_argument("-q", "--query", help="実行するSQL文")
    parser.add_argument("-f", "--file", help="実行する .sql ファイルパス")
    args = parser.parse_args()

    if not args.query and not args.file:
        raise SystemExit("❌ `-q \"SELECT ...\"` または `-f ファイル.sql` を指定してください。")

    sql_text = args.query if args.query else Path(args.file).read_text(encoding="utf-8")
    conn = create_caldera_connection()
    try:
        cur = conn.execute(sql_text)
        headers = [d[0] for d in (cur.description or [])]
        rows = cur.fetchall()
    except Exception as exc:
        raise SystemExit(f"❌ SQLエラー: {exc}\n--- 実行SQL ---\n{sql_text}")
    finally:
        conn.close()

    print("* Caldera 2-Tier DB Simulator (schemas: event_db, core_db)")
    if headers:
        print(format_table(headers, rows))
    else:
        print("Query executed successfully.")


if __name__ == "__main__":
    main()
