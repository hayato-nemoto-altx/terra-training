#!/usr/bin/env python3
"""Course 2 / Vol.1 総仕上げ演習（第8コマ）用：匿名化 Multi Alert Monitor・Zenith Dashboard・レポートの一括セルフチェッカー"""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_zenith_dashboard import validate_dashboard_dict
from sanitize_and_validate_monitor import validate_monitor_dict

HEX32_RE = re.compile(r"\b[0-9a-fA-F]{32}\b")


def check_cheetah_monitor(mon_path: Path) -> list[str]:
    if not mon_path.exists():
        return [f"Monitor ファイルが見つかりません: {mon_path}"]
    raw = mon_path.read_text(encoding="utf-8")
    if HEX32_RE.search(raw):
        return [f"[{mon_path}] 32文字の API キーと思しき文字列が含まれています！"]
    data = json.loads(raw)
    issues = [f"[{mon_path}] {m}" for m in validate_monitor_dict(data)]

    q = str(data.get("query", ""))
    if "sys_code:cht" not in q:
        issues.append(f"[{mon_path}] Cheetah 注文API用の `sys_code:cht` がクエリに含まれていません。")
    if "VALIDATION_400" not in q:
        issues.append(f"[{mon_path}] 正常系業務エラー `VALIDATION_400` の除外指定をクエリに含めてください。")
    tags = set(data.get("tags", []))
    for req_t in ("tenant:terramart", "system:cheetah", "sys_code:cht", "env:prd"):
        if req_t not in tags:
            issues.append(f"[{mon_path}] `tags` に `{req_t}` が含まれていません。")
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
    if HEX32_RE.search(txt):
        issues.append(f"[{rep_path}] 32文字の API キーと思しき文字列が含まれています！")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 2 / Vol.1 Capstone Submission Self-Checker")
    parser.add_argument("--monitor", required=True, help="monitors/cheetah_order_capstone_monitor.json")
    parser.add_argument("--dashboard", required=True, help="dashboards/zenith_terramart_status.json")
    parser.add_argument("--report", required=True, help="reports/vol1_capstone_report.md")
    args = parser.parse_args()

    all_issues = []
    all_issues.extend(check_cheetah_monitor(Path(args.monitor)))

    dash_p = Path(args.dashboard)
    if not dash_p.exists():
        all_issues.append(f"Dashboard ファイルが見つかりません: {dash_p}")
    else:
        all_issues.extend([f"[{dash_p}] {m}" for m in validate_dashboard_dict(json.loads(dash_p.read_text(encoding="utf-8")))])

    all_issues.extend(check_report(Path(args.report)))

    print("=== Course 2 / Vol.1 総仕上げ演習 セルフチェック結果 ===")
    if all_issues:
        print(f"\n❌ {len(all_issues)} 件の修正ポイントが見つかりました:")
        for iss in all_issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ [1/3] Cheetah (cht) Multi Alert Monitor 匿名化・条件分岐・Reference Table 変数・必須5タグ OK")
    print("  ✅ [2/3] Zenith (znt) 埋め込み用統合 Dashboard ($tenant/$env 変数・Robin イベント連携) OK")
    print("  ✅ [3/3] 検証サマリーレポート全セクション記入 ＆ APIキー未混入 OK")
    print("\n🎉 Course 2 / Vol.1 総仕上げ演習の全検査項目をクリアしました！PRを作成してセルフマージしてください！")


if __name__ == "__main__":
    main()
