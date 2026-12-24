#!/usr/bin/env python3
"""SnowSQL CLI 互換インターフェース (-f ファイル実行 / -q クエリ実行 / -D key=val 変数置換) で擬似 Snowflake を操作するツール"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _mock_snowflake_db import execute_snowsql_statements


def format_ascii_table(headers: list[str], rows: list[tuple]) -> str:
    s_rows = [[("NULL" if v is None else str(v)) for v in r] for r in rows]
    widths = [len(h) for h in headers]
    for sr in s_rows:
        for i, cell in enumerate(sr):
            widths[i] = max(widths[i], len(cell))
    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    hdr = "|" + "|".join(f" {h.ljust(widths[i])} " for i, h in enumerate(headers)) + "|"
    lines = [sep, hdr, sep]
    for sr in s_rows:
        lines.append("|" + "|".join(f" {c.ljust(widths[i])} " for i, c in enumerate(sr)) + "|")
    lines.append(sep)
    lines.append(f"{len(s_rows)} Row(s) produced.")
    return "\n".join(lines)


def parse_defines(raw_defs: list[str]) -> dict[str, str]:
    out = {}
    for item in (raw_defs or []):
        if "=" not in item:
            raise SystemExit(f"❌ `-D` は `変数名=値` の形式で指定してください: {item}")
        k, v = item.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def main():
    parser = argparse.ArgumentParser(description="Local SnowSQL CLI Simulator (supports -f, -q, -D var=val)")
    parser.add_argument("-f", "--filename", help="実行する .sql ファイルパス")
    parser.add_argument("-q", "--query", help="直接実行する SQL クエリ文字列")
    parser.add_argument("-D", "--variable", action="append", default=[], help="SnowSQL 変数置換 (例: -D env_db=ORC_PRD_DWH)")
    parser.add_argument("--self-test", action="store_true", help="オフライン模擬DWHエンジンの初期動作確認")
    args = parser.parse_args()

    if args.self_test:
        res = execute_snowsql_statements("SELECT COUNT(*) AS cnt FROM &db.MARTS.FACT_PAYMENTS;", {"db": "ORC_PRD_DWH"})
        assert res[0][1][0][0] == 6
        print("✅ Offline Snowflake & SnowSQL Simulator Ready! (ORC_PRD_DWH loaded)")
        return

    if not args.filename and not args.query:
        raise SystemExit("❌ `-f <file.sql>` または `-q \"SELECT ...\"` を指定してください。")

    defines = parse_defines(args.variable)
    sql_text = Path(args.filename).read_text(encoding="utf-8") if args.filename else args.query

    print("* SnowSQL Offline Simulator (Warehouse: ORC_PRD_MON_WH [XSMALL], Role: ORCA_DATADOG_MON_ROLE)")
    try:
        result_sets = execute_snowsql_statements(sql_text, defines)
    except Exception as exc:
        raise SystemExit(f"❌ SnowSQL 実行エラー: {exc}")

    for idx, (headers, rows) in enumerate(result_sets, 1):
        if len(result_sets) > 1:
            print(f"\n--- [Result Set {idx}] ---")
        print(format_ascii_table(headers, rows))


if __name__ == "__main__":
    main()
