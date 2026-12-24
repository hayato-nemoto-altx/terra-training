#!/usr/bin/env python3
"""Course 3 / Vol.2 総仕上げ演習（第6コマ）用：Aurora 8.0 事前検証・再連携コード・Terraform・レポート一括セルフチェッカー"""
import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_mysql_upgrade_compat import check_params, check_sql
from simulate_aurora_failover import evaluate_failover_config
from test_maint_replay_flow import check_suppression_window, run_full_replay_test

HARDCODED_SECRET_RE = re.compile(r'\b(canyon_webhook_token|FALCON_HMAC_SECRET)\s*=\s*"[^"$]{6,}"')


def check_replay_terraform(tf_dir: Path) -> list[str]:
    if not tf_dir.exists():
        return [f"Terraform ディレクトリが見つかりません: {tf_dir}"]
    issues = []
    combined = ""
    for p in sorted(tf_dir.glob("*.tf")):
        raw = p.read_text(encoding="utf-8")
        cleaned = "\n".join(l for l in raw.splitlines() if not l.lstrip().startswith("#"))
        if HARDCODED_SECRET_RE.search(cleaned):
            issues.append(f"[{p}] シークレットが HCL に直書きされています！`var.canyon_webhook_token` を参照してください。")
        if cleaned.count("{") != cleaned.count("}"):
            issues.append(f"[{p}] 波括弧 `{{` と `}}` の数が一致していません。")
        combined += "\n" + cleaned

    for req_r in (
        'resource "aws_s3_bucket" "gale_maint_park"',
        'resource "aws_s3_bucket_public_access_block"',
        'resource "aws_sqs_queue" "gale_replay_dlq"',
        'resource "aws_sqs_queue" "gale_maint_replay"',
        'resource "aws_lambda_function" "falcon_maint_replay"',
        'resource "aws_lambda_event_source_mapping"',
    ):
        if req_r not in combined:
            issues.append(f"[Terraform] 必須リソース `{req_r}` が定義されていません。")

    if "redrive_policy" not in combined or "deadLetterTargetArn" not in combined:
        issues.append("[Terraform] 再連携 SQS キューに DLQ への `redrive_policy` が設定されていません。")
    if not re.search(r"visibility_timeout_seconds\s*=\s*(1[89]\d|[2-9]\d\d)", combined):
        issues.append("[Terraform] 再連携 SQS キューの `visibility_timeout_seconds` は `180` 以上に設定してください。")
    if "reserved_concurrent_executions" not in combined:
        issues.append("[Terraform] メンテ明けの DB スパイクを防ぐため Lambda に `reserved_concurrent_executions` を設定してください。")
    if re.search(r'Action\s*=\s*(\[\s*)?"(\*|s3:\*|sqs:\*)"', combined):
        issues.append("[Terraform] IAM ポリシーにワイルドカード `*` が含まれています。最小権限に絞ってください。")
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
    if "api_type" not in txt or "utf8mb4" not in txt:
        issues.append(f"[{rep_path}] `utf8mb4` 移行および S3 `api_type` 改修の要点を記載してください。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 3 / Vol.2 Capstone Self-Checker")
    parser.add_argument("--params", required=True)
    parser.add_argument("--sql", required=True)
    parser.add_argument("--failover", required=True)
    parser.add_argument("--suppression", required=True)
    parser.add_argument("--eap-handler", required=True)
    parser.add_argument("--normalizer", required=True)
    parser.add_argument("--replay-handler", required=True)
    parser.add_argument("--tf-dir", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()

    all_issues = []
    all_issues.extend(check_params(Path(args.params)))
    all_issues.extend(check_sql(Path(args.sql)))
    all_issues.extend(evaluate_failover_config(Path(args.failover), verbose=False))
    all_issues.extend(check_suppression_window(Path(args.suppression)))
    all_issues.extend(run_full_replay_test(Path(args.eap_handler), Path(args.normalizer), Path(args.replay_handler)))
    all_issues.extend(check_replay_terraform(Path(args.tf_dir)))
    all_issues.extend(check_report(Path(args.report)))

    print("=== Course 3 / Vol.2 総仕上げ演習 セルフチェック結果 ===")
    if all_issues:
        print(f"\n❌ {len(all_issues)} 件の修正ポイントが見つかりました:")
        for iss in all_issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ [1/4] Caldera Aurora MySQL 8.0 パラメータグループ・新予約語対応SQL・HA昇格切替設定 OK")
    print("  ✅ [2/4] DBメンテ中の自己監視限定静観 ＆ S3 api_type 自動記録・旧形式後方互換補完 OK")
    print("  ✅ [3/4] S3 ➔ SQS ➔ Falcon ➔ Mesa asg-eap 全5件無欠損再連携 ＆ 重複スキップ冪等性 OK")
    print("  ✅ [4/4] 再連携パイプライン Terraform (DLQ / 同時実行制限 / 最小権限IAM) ＆ 事前検証レポート OK")
    print("\n🎉 Course 3 / Vol.2 総仕上げ演習の全検査項目をクリアしました！PRを作成してセルフマージしてください！")


if __name__ == "__main__":
    main()
