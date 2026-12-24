#!/usr/bin/env python3
"""第1コマ用：Aurora MySQL 5.7 -> 8.0 パラメータグループ非互換・新予約語衝突・廃止SQL構文・実クエリ検証ツール"""
import argparse
import json
from pathlib import Path
import re
import sqlite3

REMOVED_PARAMS_80 = {
    "query_cache_type": "MySQL 8.0 でクエリキャッシュは完全削除されました（キーごと削除してください）。",
    "query_cache_size": "MySQL 8.0 でクエリキャッシュは完全削除されました（キーごと削除してください）。",
    "query_cache_limit": "MySQL 8.0 でクエリキャッシュは完全削除されました。",
    "tx_isolation": "`tx_isolation` は廃止されました。`transaction_isolation` に名称変更してください。",
    "innodb_file_format": "`innodb_file_format` は MySQL 8.0 で廃止されました。",
}

# Representative MySQL 8.0 newly added reserved words that frequently break 5.7 unquoted queries
NEW_RESERVED_WORDS_80 = ("system", "rank", "groups", "dense_rank", "row_number", "cume_dist", "lead", "lag")


def check_params(params_path: Path) -> list[str]:
    if not params_path.exists():
        return [f"パラメータファイルが見つかりません: {params_path}"]
    data = json.loads(params_path.read_text(encoding="utf-8"))
    issues = []

    if data.get("family") != "aurora-mysql8.0":
        issues.append(f"[{params_path}] `family` が `{data.get('family')}` になっています。`\"aurora-mysql8.0\"` に更新してください。")

    params = data.get("parameters", {})
    for bad_k, msg in REMOVED_PARAMS_80.items():
        if bad_k in params:
            issues.append(f"[{params_path}] 廃止パラメータ `{bad_k}`: {msg}")

    if params.get("character_set_server") != "utf8mb4":
        issues.append(f"[{params_path}] `character_set_server` は3バイト `utf8` ではなく `\"utf8mb4\"` を指定してください。")
    if not str(params.get("collation_server", "")).startswith("utf8mb4_"):
        issues.append(f"[{params_path}] `collation_server` に `utf8mb4_bin` または `utf8mb4_0900_ai_ci` を指定してください。")
    if "transaction_isolation" not in params:
        issues.append(f"[{params_path}] `transaction_isolation` パラメータを設定してください。")
    return issues


def strip_sql_comments_and_backticks(sql_text: str) -> str:
    no_comments = "\n".join(l for l in sql_text.splitlines() if not l.strip().startswith("--"))
    # Remove backtick-quoted identifiers `...` and single-quoted string literals '...'
    no_bt = re.sub(r"`[^`]+`", " QUOTED_IDENT ", no_comments)
    no_str = re.sub(r"'[^']*'", " 'STR' ", no_bt)
    return no_str


def check_sql(sql_path: Path) -> list[str]:
    if not sql_path.exists():
        return [f"SQLファイルが見つかりません: {sql_path}"]
    raw_sql = sql_path.read_text(encoding="utf-8")
    cleaned = strip_sql_comments_and_backticks(raw_sql)
    issues = []

    # 1. Check unquoted MySQL 8.0 reserved words
    for rw in NEW_RESERVED_WORDS_80:
        if re.search(rf"(?<![a-zA-Z0-9_])\b{rw}\b(?![a-zA-Z0-9_])", cleaned, flags=re.IGNORECASE):
            issues.append(
                f"[{sql_path}] MySQL 8.0 の新予約語 `{rw}` がバッククォートなしでそのまま使われています（リネームするか `` `{rw}` `` で囲んでください）。"
            )

    # 2. Check removed GROUP BY ... ASC / DESC syntax
    for m in re.finditer(r"\bGROUP\s+BY\b(.*?)(?:\bORDER\s+BY\b|\bLIMIT\b|;|$)", cleaned, flags=re.IGNORECASE | re.DOTALL):
        gb_clause = m.group(1)
        if re.search(r"\b(ASC|DESC)\b", gb_clause, flags=re.IGNORECASE):
            issues.append(f"[{sql_path}] MySQL 8.0 で廃止された `GROUP BY ... ASC/DESC` が含まれています。ソート順は `ORDER BY` 句に分離してください。")

    # 3. Check deprecated CHARSET=utf8 (not utf8mb4) and INT(11) display width
    if re.search(r"CHARSET\s*=\s*utf8(?!mb4)\b", raw_sql, flags=re.IGNORECASE):
        issues.append(f"[{sql_path}] 非推奨の `CHARSET=utf8` (utf8mb3) が指定されています。`CHARSET=utf8mb4` に変更してください。")
    if re.search(r"\bINT\s*\(\s*\d+\s*\)", raw_sql, flags=re.IGNORECASE):
        issues.append(f"[{sql_path}] MySQL 8.0.17+ で非推奨となった整数表示幅 `INT(N)` が残っています。単なる `INT` に変更してください。")

    if issues:
        return issues

    # 4. Execute modernized DDL + SELECT against in-memory SQLite to verify real query syntax & join logic!
    sqlite_sql = re.sub(r"\)\s*ENGINE\s*=\s*InnoDB[^;]*;", ");", raw_sql, flags=re.IGNORECASE)
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE TABLE core_db_incidents (incident_id TEXT PRIMARY KEY, tenant TEXT, sys_code TEXT, notify_state TEXT);")
        conn.execute("INSERT INTO core_db_incidents VALUES ('INC-1', 'terramart', 'bsn', 'PENDING'), ('INC-2', 'terramart', 'bsn', 'SENT');")
        conn.executescript(sqlite_sql)
    except Exception as exc:
        return [f"[{sql_path}] SQL構文・実行検証エラー: {exc}"]
    finally:
        conn.close()

    return []


def main():
    parser = argparse.ArgumentParser(description="Caldera Aurora MySQL 8.0 Upgrade Compatibility Checker")
    parser.add_argument("--params", required=True, help="db_work/caldera_aurora80_params.json")
    parser.add_argument("--sql", required=True, help="db_work/caldera_v80_queries.sql")
    args = parser.parse_args()

    issues = check_params(Path(args.params)) + check_sql(Path(args.sql))
    print("=== Caldera (Aurora MySQL 5.7 ➔ 8.0) 事前互換性チェック ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の非互換項目が検出されました:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ DBパラメータグループ (aurora-mysql8.0 / 廃止項目除去 / utf8mb4 / transaction_isolation) OK")
    print("  ✅ SQL & DDL 互換性 (8.0新予約語回避 / GROUP BY暗黙ソート排除 / INT表示幅整理 / 実クエリ実行) OK")
    print("\n✅ PASS: Aurora MySQL 8.0 パラメータグループおよび全SQL/DDLの互換性検証に合格しました！")


if __name__ == "__main__":
    main()
