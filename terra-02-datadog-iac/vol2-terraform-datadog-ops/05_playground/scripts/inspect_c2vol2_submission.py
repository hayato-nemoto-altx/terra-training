#!/usr/bin/env python3
"""Course 2 / Vol.2 総仕上げ演習（第8コマ）用：分割 HCL 一式・本番ドリフトゼロ収束・完了レポートの一括セルフチェッカー"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_hcl_and_security import inspect_by_mode
from simulate_drift_and_plan import build_desired_resources, compute_plan_diff, extract_var_defaults, parse_tfvars


def check_reconciled_prd_state(tf_dir: Path, state_path: Path) -> list[str]:
    if not state_path.exists():
        return [f"解消済み本番ステートファイルが見つかりません: {state_path}"]
    ctx = extract_var_defaults((tf_dir / "variables.tf").read_text(encoding="utf-8"))
    ctx.update(parse_tfvars((tf_dir / "envs/prd.tfvars").read_text(encoding="utf-8")))
    if ctx.get("cht_critical_threshold") != 4:
        return ["`envs/prd.tfvars` の `cht_critical_threshold` は本番正本値 `4` を維持してください（危険な GUI ドリフト値 50 をコードに取り込まないでください）。"]
    if ctx.get("canyon_ingest_url") != "https://cny-prd-apigw01.example.com/ingest":
        return ["`envs/prd.tfvars` の `canyon_ingest_url` は本番正本 URL `https://cny-prd-apigw01.example.com/ingest` を維持してください。"]

    desired = build_desired_resources(tf_dir, ctx)
    remote = json.loads(state_path.read_text(encoding="utf-8")).get("resources", {})
    diffs, _, _, _ = compute_plan_diff(remote, desired)
    if diffs:
        return [f"本番ステート ({state_path}) にまだ未解消のドリフト差分が残っています: {diffs}"]
    if len(desired) < 8:
        return [f"本番リソース数が不足しています（cht + bsn + bvr×3 + pipeline + webhook + dashboard = 計8個必要、現在: {len(desired)}個）。"]
    return []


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
    if "50" not in txt:
        issues.append(f"[{rep_path}] セクション2に本番 `plan` で検知した `Cheetah` の異常閾値ドリフト (`50`) についての記載を含めてください。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 2 / Vol.2 Capstone Submission Self-Checker")
    parser.add_argument("--tf-dir", required=True, help="iac_work ディレクトリパス")
    parser.add_argument("--reconciled-state", required=True, help="tmp_out/capstone_prd_state.json パス")
    parser.add_argument("--report", required=True, help="reports/vol2_capstone_report.md パス")
    args = parser.parse_args()

    tf_dir = Path(args.tf_dir)
    all_issues = []
    all_issues.extend(inspect_by_mode(tf_dir, "capstone"))
    if not all_issues:
        all_issues.extend(check_reconciled_prd_state(tf_dir, Path(args.reconciled_state)))
    all_issues.extend(check_report(Path(args.report)))

    print("=== Course 2 / Vol.2 総仕上げ演習 セルフチェック結果 ===")
    if all_issues:
        print(f"\n❌ {len(all_issues)} 件の修正ポイントが見つかりました:")
        for iss in all_issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ [1/4] システム別分割 HCL (monitors_cht / monitors_bsn / monitors_bvr for_each) OK")
    print("  ✅ [2/4] Grok file() 外部読込 Pipeline・Canyon 署名付き Webhook・Zenith Dashboard OK")
    print("  ✅ [3/4] 本番リモートステートの危険 GUI ドリフト2件修復 ＆ 全8リソース No changes 収束 OK")
    print("  ✅ [4/4] 本番ドリフト監査レポート全項目記入 ＆ 認証キー/State非混入 OK")
    print("\n🎉 Course 2 / Vol.2 総仕上げ演習（および Course 2 全16コマ）の全検査項目をクリアしました！")


if __name__ == "__main__":
    main()
