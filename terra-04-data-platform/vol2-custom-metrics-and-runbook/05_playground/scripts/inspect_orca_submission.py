#!/usr/bin/env python3
"""Course 4 / Vol.2 総合演習（第4コマ）用：欠品SQL・custom_queries・Terraform・本番Runbook 一括セルフチェッカー"""
import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _yaml_and_dwh_sim import run_dwh_query
from inspect_orca_terraform import inspect_orca_tf


def check_stockout_sql(sql_path: Path) -> list[str]:
    if not sql_path.exists():
        return [f"SQLファイルが見つかりません: {sql_path}"]
    raw = sql_path.read_text(encoding="utf-8")
    cleaned = "\n".join(l for l in raw.splitlines() if not l.strip().startswith("--"))
    upper = cleaned.upper()
    issues = []

    if "SKU_ID" in upper:
        issues.append(f"[{sql_path}] 高カーディナリティ列 `sku_id` がクエリに含まれています！倉庫×カテゴリで集約してください。")
    if "GROUP BY" not in upper:
        issues.append(f"[{sql_path}] `GROUP BY warehouse_code, category` で集約してください。")

    try:
        headers, rows = run_dwh_query(cleaned)
    except Exception as exc:
        return issues + [f"[{sql_path}] SQL実行エラー: {exc}"]

    if headers != ["warehouse_code", "category", "stockout_sku_count"]:
        issues.append(f"[{sql_path}] 返却カラム名と順序は `['warehouse_code', 'category', 'stockout_sku_count']` にしてください（現在: {headers}）。")
    else:
        res_map = {(r[0], r[1]): r[2] for r in rows}
        if res_map.get(("TYO-WH01", "beverages")) != 6 or res_map.get(("OSA-WH01", "snacks")) != 3:
            issues.append(f"[{sql_path}] 欠品SKU集計値が期待値 (TYO-WH01/beverages=6, OSA-WH01/snacks=3) と異なります: {res_map}")
    return issues


def check_runbook(rb_path: Path) -> list[str]:
    if not rb_path.exists():
        return [f"Runbook が見つかりません: {rb_path}"]
    txt = rb_path.read_text(encoding="utf-8")
    issues = []
    if "TODO:" in txt or "TODO：" in txt:
        issues.append(f"[{rb_path}] 未記入の `TODO:` が残っています。")
    for sec in ("## 1.", "## 2.", "## 3.", "## 4.", "## 5."):
        if sec not in txt:
            issues.append(f"[{rb_path}] 本番 Runbook の必須5セクション `{sec}` が不足しています。")
    low = txt.lower()
    if "revert" not in low:
        issues.append(f"[{rb_path}] セクション5の切り戻し手順に `git revert` を用いた安全なロールバック手順を明記してください。")
    if "orc_prd_mon_wh" not in low:
        issues.append(f"[{rb_path}] 監視専用ウェアハウス `ORC_PRD_MON_WH` の確認項目を記載してください。")
    # Require quantitative numbers in Section 5 Rollback Plan
    sec5 = txt.split("## 5.", 1)[-1] if "## 5." in txt else ""
    if not re.search(r"\d+\s*(秒|分|件|%|credits|クレジット)", sec5):
        issues.append(f"[{rb_path}] セクション5の切り戻し判断基準に具体的な定量数値（例: `15秒以上` / `2件以上の誤報` 等）を明記してください。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 4 Final Capstone Self-Checker")
    parser.add_argument("--sql", required=True, help="sql_work/stockout_by_warehouse.sql")
    parser.add_argument("--conf", required=True, help="datadog_work/snowflake_conf.yaml")
    parser.add_argument("--tf-dir", required=True, help="tf_work ディレクトリ")
    parser.add_argument("--runbook", required=True, help="reports/orca_stockout_release_runbook.md")
    args = parser.parse_args()

    all_issues = []
    all_issues.extend(check_stockout_sql(Path(args.sql)))
    all_issues.extend(inspect_orca_tf(Path(args.tf_dir), Path(args.conf), require_stockout=True))
    all_issues.extend(check_runbook(Path(args.runbook)))

    print("=== Course 4 / Vol.2 総合演習 セルフチェック結果 ===")
    if all_issues:
        print(f"\n❌ {len(all_issues)} 件の修正ポイントが見つかりました:")
        for iss in all_issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ [1/4] 倉庫×カテゴリ別 欠品SKU集計SQL (低カーディナリティ集約・実クエリ検証 TYO=6/OSA=3/FUK=0) OK")
    print("  ✅ [2/4] Datadog custom_queries 3クエリ定義 (SNOWFLAKE_JWT / 900s間隔 / 位置マッピング変換) OK")
    print("  ✅ [3/4] Terraform Multi Alert 3モニター (last_30m >= 2x収集間隔 / Canyon Webhook連携 / 5共通タグ) OK")
    print("  ✅ [4/4] 本番変更リリース手順書 Runbook (全5章・定量的切り戻し基準・git revert 手順完備) OK")
    print("\n🎉 Course 4 / Vol.2 総合演習（および Course 4 全8コマ）の全検査項目をクリアしました！")


if __name__ == "__main__":
    main()
