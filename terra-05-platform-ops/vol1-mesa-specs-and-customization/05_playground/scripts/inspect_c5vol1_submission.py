#!/usr/bin/env python3
"""Course 5 / Vol.1 総仕上げ演習（第6コマ）用：フルパイプライン結合セルフチェッカー"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_mesa_pipeline import (
    check_catalog,
    check_engine_and_regression,
    check_guard,
    check_templates,
    check_zenith_ingestor,
)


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
    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 5 / Vol.1 Capstone Full-Pipeline Self-Checker")
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--guard-file", required=True)
    parser.add_argument("--routing", required=True)
    parser.add_argument("--zenith-file", required=True)
    parser.add_argument("--engine-file", required=True)
    parser.add_argument("--test-file", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()

    all_issues = []
    all_issues.extend(check_catalog(Path(args.catalog)))
    all_issues.extend(check_guard(Path(args.guard_file)))
    all_issues.extend(check_templates(Path(args.routing), require_terrastay=True))
    all_issues.extend(check_zenith_ingestor(Path(args.zenith_file)))
    all_issues.extend(check_engine_and_regression(Path(args.engine_file), Path(args.test_file)))
    all_issues.extend(check_report(Path(args.report)))

    print("=== Course 5 / Vol.1 総仕上げ演習 フルパイプライン結合チェック結果 ===")
    if all_issues:
        print(f"\n❌ {len(all_issues)} 件の修正ポイントが見つかりました:")
        for iss in all_issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ [1/5] Mesa 全4種 API 種別 ＆ 5大機能仕様カタログ台帳 OK")
    print("  ✅ [2/5] Canyon / Raven 3段境界検問 (IP CIDR・User-Agent・X-Terra-Signature・X-Twilio-Signature) OK")
    print("  ✅ [3/5] テナント別自動起票 (AtlasCargo Redmine / MeridianTravel & TerraStay Backlog) OK")
    print("  ✅ [4/5] Zenith コンテンツ障害報メール 冪等Upsert (OPEN -> INVESTIGATING -> RESOLVED) ＆ Slack連携 OK")
    print("  ✅ [5/5] Mesa 判定エンジン機能改修 (warning->critical 昇格突破・格下げ防止) ＆ 自動回帰テスト OK")
    print("\n🎉 Course 5 / Vol.1 総仕上げ演習の全検査項目をクリアしました！PRを作成してセルフマージしてください！")


if __name__ == "__main__":
    main()
