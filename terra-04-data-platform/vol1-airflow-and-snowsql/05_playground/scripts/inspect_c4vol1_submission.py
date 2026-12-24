#!/usr/bin/env python3
"""Course 4 / Vol.1 個別コマ＆総仕上げ統合セルフチェッカー"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _mock_snowflake_db import execute_snowsql_statements


def strip_sql_comments(txt: str) -> str:
    return "\n".join(l for l in txt.splitlines() if not l.strip().startswith("--"))


def check_role_ddl(sql_path: Path) -> list[str]:
    if not sql_path.exists():
        return [f"SQLファイルが見つかりません: {sql_path}"]
    cleaned = strip_sql_comments(sql_path.read_text(encoding="utf-8"))
    upper = cleaned.upper()
    issues = []

    if "CREATE RESOURCE MONITOR" not in upper or "CREDIT_QUOTA" not in upper:
        issues.append(f"[{sql_path}] クレジット暴走防止用の `CREATE RESOURCE MONITOR` (`CREDIT_QUOTA`) が定義されていません。")
    if not re.search(r"WAREHOUSE_SIZE\s*=\s*'XSMALL'", upper):
        issues.append(f"[{sql_path}] 監視ウェアハウスは最小の `WAREHOUSE_SIZE = 'XSMALL'` に設定してください。")
    m_sus = re.search(r"AUTO_SUSPEND\s*=\s*(\d+)", upper)
    if not m_sus or int(m_sus.group(1)) > 60:
        issues.append(f"[{sql_path}] `AUTO_SUSPEND` は `60` 秒以下に設定してアイドル課金を防止してください。")
    if "GRANT ALL" in upper:
        issues.append(f"[{sql_path}] 過剰権限 `GRANT ALL` が残っています。対象テーブルへの `GRANT SELECT` のみに絞ってください。")
    if re.search(r"DEFAULT_ROLE\s*=\s*'?ACCOUNTADMIN'?", upper):
        issues.append(f"[{sql_path}] 監視ユーザーの `DEFAULT_ROLE` に `ACCOUNTADMIN` を割り当てないでください（`ORCA_DATADOG_MON_ROLE` を指定）。")
    if re.search(r"\bPASSWORD\s*=\s*'[^']+'" , upper):
        issues.append(f"[{sql_path}] パスワード認証 (`PASSWORD = '...'`) が残っています！削除して `RSA_PUBLIC_KEY` のみにしてください。")
    if "RSA_PUBLIC_KEY" not in upper or "&RSA_PUBLIC_KEY_BODY" not in upper:
        issues.append(f"[{sql_path}] `RSA_PUBLIC_KEY = '&rsa_public_key_body'` による SnowSQL 変数注入を設定してください（生の鍵文字列も直書き禁止）。")
    if "BEGIN RSA PRIVATE KEY" in upper or "BEGIN PRIVATE KEY" in upper:
        issues.append(f"[{sql_path}] 秘密鍵 (PRIVATE KEY) が SQL ファイルに混入しています！絶対に削除してください。")
    return issues


def check_load_history(sql_path: Path, finding_path: Path) -> list[str]:
    if not sql_path.exists():
        return [f"SQLファイルが見つかりません: {sql_path}"]
    cleaned = strip_sql_comments(sql_path.read_text(encoding="utf-8"))
    upper = cleaned.upper()
    issues = []

    if "ACCOUNT_USAGE" in upper:
        issues.append(f"[{sql_path}] 遅延のある `ACCOUNT_USAGE` が使われています。リアルタイムの `&env_db.INFORMATION_SCHEMA.COPY_HISTORY(...)` を使用してください。")
    if "&ENV_DB" not in upper or "&LOOKBACK_HOURS" not in upper:
        issues.append(f"[{sql_path}] SnowSQL 置換変数 `&env_db` と `&lookback_hours` の両方を使用してください。")

    try:
        res = execute_snowsql_statements(cleaned, {"env_db": "ORC_PRD_DWH", "lookback_hours": "24"})
        if not res or len(res[0][1]) < 2:
            issues.append(f"[{sql_path}] ロード失敗・部分失敗レコード（計2件）が抽出できていません。")
    except Exception as exc:
        issues.append(f"[{sql_path}] クエリ実行エラー: {exc}")

    if not finding_path.exists():
        issues.append(f"調査結果ファイルが見つかりません: {finding_path}")
    else:
        fdata = json.loads(finding_path.read_text(encoding="utf-8"))
        if fdata.get("primary_corrupt_file") != "s3://tmr-prd-otter-clean/orders/2026-12-24/part_03_corrupt.parquet":
            issues.append(f"[{finding_path}] `primary_corrupt_file` の特定ファイルパスが一致しません。")
        if fdata.get("failed_error_count") != 142:
            issues.append(f"[{finding_path}] `failed_error_count` (142) を正確に記録してください。")
    return issues


def check_metrics_sql(sql_path: Path) -> list[str]:
    if not sql_path.exists():
        return [f"SQLファイルが見つかりません: {sql_path}"]
    cleaned = strip_sql_comments(sql_path.read_text(encoding="utf-8"))
    upper = cleaned.upper()
    issues = []

    if re.search(r"SELECT\s+\*", upper):
        issues.append(f"[{sql_path}] `SELECT *` は禁止です。低カーディナリティタグ列と数値メトリクス列のみを明記してください。")
    if "ORDER_ID" in upper or "QUEUE_ID" in upper:
        issues.append(f"[{sql_path}] 高カーディナリティ列 (`order_id` / `queue_id`) が SELECT に含まれています（Datadog タグ爆発防止のため除外してください）。")
    if "&ENV_DB" not in upper:
        issues.append(f"[{sql_path}] 環境切り替え用の SnowSQL 変数 `&env_db` を使用してください。")
    if "COALESCE" not in upper:
        issues.append(f"[{sql_path}] 0件時の NULL 返却を防ぐ `COALESCE(...)` ガードを実装してください。")

    try:
        res = execute_snowsql_statements(cleaned, {"env_db": "ORC_PRD_DWH"})
    except Exception as exc:
        return issues + [f"[{sql_path}] SQL実行エラー: {exc}"]

    if len(res) < 2:
        return issues + [f"[{sql_path}] [Query 1: データ鮮度] と [Query 2: ステージング滞留] の2つの SELECT 文を記述してください。"]

    h1, r1 = res[0]
    if "FRESHNESS_DELAY_MINUTES" not in h1 or len(r1) != 3:
        issues.append(f"[{sql_path}] Query 1 は3マートテーブル分の `freshness_delay_minutes` (3行) を返す必要があります。")
    else:
        idx_tbl = h1.index("MART_TABLE") if "MART_TABLE" in h1 else 0
        idx_delay = h1.index("FRESHNESS_DELAY_MINUTES")
        delay_map = {row[idx_tbl]: row[idx_delay] for row in r1}
        if delay_map.get("FACT_ORDERS") != 195:
            issues.append(f"[{sql_path}] `FACT_ORDERS` の `freshness_delay_minutes` 算出値が期待値(195分)と異なります: {delay_map}")

    h2, r2 = res[1]
    if "PENDING_STAGE_ROWS" not in h2 or "OLDEST_PENDING_MINUTES" not in h2 or len(r2) < 2:
        issues.append(f"[{sql_path}] Query 2 は `source_sys_code` 別の `pending_stage_rows` と `oldest_pending_minutes` を返す必要があります。")
    return issues


def check_report(rep_path: Path) -> list[str]:
    if not rep_path.exists():
        return [f"レポートが見つかりません: {rep_path}"]
    txt = rep_path.read_text(encoding="utf-8")
    issues = []
    if "TODO:" in txt or "TODO：" in txt:
        issues.append(f"[{rep_path}] 未記入の `TODO:` が残っています。")
    for sec in ("## 1.", "## 2.", "## 3."):
        if sec not in txt:
            issues.append(f"[{rep_path}] 必須セクション `{sec}` が不足しています。")
    if "part_03_corrupt.parquet" not in txt or "FACT_ORDERS" not in txt:
        issues.append(f"[{rep_path}] 調査で特定した破損ファイル (`part_03_corrupt.parquet`) と鮮度遅延テーブル (`FACT_ORDERS`) を明記してください。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 4 / Vol.1 Submission Self-Checker")
    parser.add_argument("--mode", choices=["role-ddl", "load-history", "all"], required=True)
    parser.add_argument("--airflow-rule", help="configs/orca_airflow_alert_rule.json")
    parser.add_argument("--role-sql", help="sql_work/01_setup_monitoring_role.sql")
    parser.add_argument("--load-sql", help="sql_work/02_check_load_errors.sql")
    parser.add_argument("--finding", help="configs/load_error_finding.json")
    parser.add_argument("--metrics-sql", help="sql_work/03_freshness_and_queue_metrics.sql")
    parser.add_argument("--report", help="reports/vol1_investigation_report.md")
    args = parser.parse_args()

    issues = []
    if args.mode == "role-ddl":
        issues.extend(check_role_ddl(Path(args.role_sql)))
    elif args.mode == "load-history":
        issues.extend(check_load_history(Path(args.load_sql), Path(args.finding)))
    else:
        afw_script = Path(__file__).resolve().parent / "run_airflow_sim.py"
        dag_file = Path(__file__).resolve().parent.parent / "airflow" / "dags" / "orca_daily_mart_etl.py"
        r_afw = subprocess.run([sys.executable, str(afw_script), "--dag", str(dag_file), "--rule", args.airflow_rule], capture_output=True, text=True)
        if r_afw.returncode != 0:
            issues.append(f"[Airflow監視ルール] 不合格:\n{r_afw.stdout}")
        issues.extend(check_role_ddl(Path(args.role_sql)))
        issues.extend(check_load_history(Path(args.load_sql), Path(args.finding)))
        issues.extend(check_metrics_sql(Path(args.metrics_sql)))
        issues.extend(check_report(Path(args.report)))

    print(f"=== Course 4 / Vol.1 セルフチェック結果 (mode={args.mode}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の修正ポイントがあります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    if args.mode == "all":
        print("  ✅ [1/4] Orca Airflow バッチ確定失敗 (failed限定) ＆ Scheduler死活/SLA監視ルール OK")
        print("  ✅ [2/4] Snowflake XSMALL(60s停止)・Resource Monitor・最小権限ロール・RSA公開鍵変数DDL OK")
        print("  ✅ [3/4] SnowSQL 変数置換 ＆ INFORMATION_SCHEMA.COPY_HISTORY 破損ファイル特定 OK")
        print("  ✅ [4/4] データ鮮度遅延(195分検知) ＆ ステージング滞留監視SQL・調査レポート OK")
        print("\n🎉 Course 4 / Vol.1 全4コマの検査項目をすべてクリアしました！PRを作成してセルフマージしてください！")
    else:
        print("✅ PASS!")


if __name__ == "__main__":
    main()
