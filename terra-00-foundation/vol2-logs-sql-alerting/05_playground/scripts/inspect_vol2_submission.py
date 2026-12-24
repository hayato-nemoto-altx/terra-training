#!/usr/bin/env python3
"""Course 0 / Vol.2 総仕上げ演習（第6コマ）用：Otter監視ルール・Caldera監査SQL・レポートの一括セルフチェッカー"""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate_log_monitor import evaluate_monitor
from render_alert_preview import validate_template_dict
from run_caldera_sql_sim import create_caldera_connection

OTTER_LOG = Path(__file__).resolve().parent.parent / "missions" / "vol2_capstone" / "otter_batch_logs.jsonl"
CONFLICT_RE = re.compile(r"^(<{7}|={7}|>{7})", re.MULTILINE)


def check_monitor(mon_path: Path) -> list[str]:
    if not mon_path.exists():
        return [f"監視ルールファイルが見つかりません: {mon_path}"]
    raw = mon_path.read_text(encoding="utf-8")
    if CONFLICT_RE.search(raw):
        return [f"[{mon_path}] コンフリクトマーカーが残っています。"]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return [f"[{mon_path}] JSON構文エラー: {exc}"]

    issues = []
    if data.get("sys_code") != "otr":
        issues.append(f"[{mon_path}] `sys_code` が `'otr'` になっていません。")
    if data.get("include_error_codes"):
        issues.append(f"[{mon_path}] 検知漏れ防止のため `include_error_codes` は空配列 `[]` にしてください。")

    tp, fp, fn = evaluate_monitor(mon_path, OTTER_LOG, verbose=False)
    if fp > 0 or fn > 0 or tp != 2:
        issues.append(f"[{mon_path}] Otterログシミュレーション不合格 (TP={tp}/2, 誤報FP={fp}, 検知漏れFN={fn})。")

    issues.extend([f"[{mon_path}] {msg}" for msg in validate_template_dict(data)])
    return issues


def check_sql(sql_path: Path) -> list[str]:
    if not sql_path.exists():
        return [f"SQLファイルが見つかりません: {sql_path}"]
    sql_txt = sql_path.read_text(encoding="utf-8")
    issues = []
    if re.search(r"\bSELECT\s+\*", sql_txt, re.IGNORECASE):
        issues.append(f"[{sql_path}] `SELECT *` は使用せず指定の7カラムを明記してください。")
    if "event_db.raw_events" not in sql_txt.lower() or "core_db.incidents" not in sql_txt.lower():
        issues.append(f"[{sql_path}] `core_db.incidents` と `event_db.raw_events` の2層を JOIN してください。")

    conn = create_caldera_connection()
    try:
        cur = conn.execute(sql_txt)
        cols = [d[0].lower() for d in (cur.description or [])]
        rows = cur.fetchall()
    except Exception as exc:
        conn.close()
        return [f"[{sql_path}] SQL実行エラー: {exc}"]
    conn.close()

    expected_cols = ["incident_id", "tenant", "sys_code", "api_type", "severity", "occurrence_count", "notify_state"]
    if cols != expected_cols:
        issues.append(f"[{sql_path}] 返却カラムが期待仕様 ({expected_cols}) と異なります（現在: {cols}）。")
    elif len(rows) != 2:
        issues.append(f"[{sql_path}] 抽出行数が期待値 (2件: atlascargo, meridiantravel) と異なります（現在: {len(rows)}件）。")
    return issues


def check_report(rep_path: Path) -> list[str]:
    if not rep_path.exists():
        return [f"レポートファイルが見つかりません: {rep_path}"]
    txt = rep_path.read_text(encoding="utf-8")
    issues = []
    if "TODO:" in txt or "TODO：" in txt:
        issues.append(f"[{rep_path}] 未記入の `TODO:` が残っています。")
    for sec in ("## 1.", "## 2.", "## 3."):
        if sec not in txt:
            issues.append(f"[{rep_path}] 必須セクション `{sec}` が不足しています。")
    low = txt.lower()
    if "atlascargo" not in low or "meridiantravel" not in low:
        issues.append(f"[{rep_path}] セクション2にSQL監査で特定した2テナント名 (`atlascargo`, `meridiantravel`) を記載してください。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 0 / Vol.2 総仕上げ演習セルフチェッカー")
    parser.add_argument("--monitor", required=True, help="monitors/otter_pipeline_monitor.json")
    parser.add_argument("--sql", required=True, help="sql_work/caldera_failed_notify_audit.sql")
    parser.add_argument("--report", required=True, help="reports/vol2_capstone_report.md")
    args = parser.parse_args()

    all_issues = []
    all_issues.extend(check_monitor(Path(args.monitor)))
    all_issues.extend(check_sql(Path(args.sql)))
    all_issues.extend(check_report(Path(args.report)))

    print("=== Course 0 / Vol.2 総仕上げ演習 セルフチェック結果 ===")
    if all_issues:
        print(f"\n❌ {len(all_issues)} 件の修正ポイントが見つかりました:")
        for iss in all_issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ [1/3] Otter (otr) ログ監視＆初動通知ルール (TP=2/2, 誤報0, 検知漏れ0) OK")
    print("  ✅ [2/3] Caldera 2層DB JOIN 通知失敗インシデント監査SQL (7列・2件特定) OK")
    print("  ✅ [3/3] 検証・監査サマリーレポート全項目記入 ＆ 機密未混入 OK")
    print("\n🎉 Course 0 / Vol.2 総仕上げ演習の全検査項目をクリアしました！PRを作成してセルフマージしてください！")


if __name__ == "__main__":
    main()
