#!/usr/bin/env python3
"""Course 3 / Vol.1 全6コマ＆総仕上げ演習共通：AWS Terraform ネットワーク・多層防御SG・SQS/DLQ・テナント分離・Peering 監査リンター"""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from simulate_gale_falcon_pipeline import run_pipeline_simulation

CONFLICT_RE = re.compile(r"^(<{7}|={7}|>{7})", re.MULTILINE)
HARDCODED_SECRET_RE = re.compile(r'\b(password|secret_key|canyon_webhook_token)\s*=\s*"(?!test")[^"$]{6,}"', re.IGNORECASE)


def strip_comments(text: str) -> str:
    out = []
    for line in text.splitlines():
        s = line.lstrip()
        if s.startswith("#") or s.startswith("//"):
            continue
        out.append(line)
    return "\n".join(out)


def load_hcl_dir(tf_dir: Path) -> tuple[dict[str, str], str, list[str]]:
    if not tf_dir.exists():
        return {}, "", [f"ディレクトリが見つかりません: {tf_dir}"]
    issues = []
    by_file: dict[str, str] = {}
    for p in sorted(tf_dir.glob("*.tf")):
        raw = p.read_text(encoding="utf-8")
        if CONFLICT_RE.search(raw):
            issues.append(f"[{p}] Git コンフリクトマーカーが残っています。")
        cleaned = strip_comments(raw)
        if HARDCODED_SECRET_RE.search(cleaned):
            issues.append(f"[{p}] パスワードまたはシークレットが HCL に直書きされています！`var.` 参照を使ってください。")
        if cleaned.count("{") != cleaned.count("}"):
            issues.append(f"[{p}] 波括弧 `{{` ({cleaned.count('{')}) と `}}` ({cleaned.count('}')}) の数が一致していません。")
        by_file[p.name] = cleaned

    if list(tf_dir.glob("*.tfstate*")):
        issues.append(f"[{tf_dir}] 直下に `.tfstate` ファイルが置かれています（`tmp_out/` へ分離してください）。")

    return by_file, "\n".join(by_file.values()), issues


def check_network(combined: str) -> list[str]:
    issues = []
    if 'resource "aws_vpc" "mesa_core"' not in combined:
        issues.append("`aws_vpc.mesa_core` が定義されていません。")
    if 'resource "aws_internet_gateway" "mesa_igw"' not in combined:
        issues.append("`aws_internet_gateway.mesa_igw` が定義されていません。")

    req_subnets = ("public_1a", "public_1c", "private_app_1a", "private_app_1c", "private_db_1a", "private_db_1c")
    for sb in req_subnets:
        if f'resource "aws_subnet" "{sb}"' not in combined:
            issues.append(f"マルチAZ 3層構成の必須サブネット `aws_subnet.{sb}` が定義されていません。")

    if re.search(r"map_public_ip_on_launch\s*=\s*true", combined):
        issues.append("セキュリティ原則に従いサブネットの `map_public_ip_on_launch` はすべて `false` にしてください。")

    if 'resource "aws_route_table" "public_rt"' not in combined or 'resource "aws_route_table" "private_rt"' not in combined:
        issues.append("`public_rt` と `private_rt` の2つのルートテーブルを分離定義してください。")

    # Ensure private_rt does NOT have an internet_gateway route to 0.0.0.0/0
    priv_m = re.search(r'resource\s+"aws_route_table"\s+"private_rt"\s*\{(.*?)\n\}', combined, flags=re.DOTALL)
    if priv_m and ("internet_gateway" in priv_m.group(1) or "0.0.0.0/0" in priv_m.group(1)):
        issues.append("`aws_route_table.private_rt` に `0.0.0.0/0` (IGW) ルートを含めないでください！")

    rta_count = len(re.findall(r'resource\s+"aws_route_table_association"\s+"[a-zA-Z0-9_]+"', combined))
    if rta_count < 6:
        issues.append(f"6つすべてのサブネットに対して `aws_route_table_association` を定義してください（現在: {rta_count}/6）。")

    for tag in ("tenant", "system", "sys_code", "env", "managed_by"):
        if not re.search(rf"\b{tag}\s*=", combined):
            issues.append(f"Terra 必須5共通タグ `{tag}` が定義されていません。")
    return issues


def check_compute(combined: str) -> list[str]:
    issues = []
    # Forbid 0.0.0.0/0 on ingress blocks (only allowed in egress)
    for sg_name, sg_body in re.findall(r'resource\s+"aws_security_group"\s+"([a-zA-Z0-9_]+)"\s*\{(.*?)\n\}', combined, flags=re.DOTALL):
        for ing_body in re.findall(r'ingress\s*\{(.*?)\}', sg_body, flags=re.DOTALL):
            if '"0.0.0.0/0"' in ing_body:
                issues.append(f"[SG `{sg_name}`] `ingress`（着信）に `0.0.0.0/0` フルオープンが含まれています！")
            if re.search(r"\b(from_port|to_port)\s*=\s*22\b", ing_body):
                issues.append(f"[SG `{sg_name}`] SSH (`22/tcp`) の開放が残っています。")

    for req_sg in ("cny_alb_sg", "msa_eap_sg", "cld_rds_sg"):
        if f'resource "aws_security_group" "{req_sg}"' not in combined:
            issues.append(f"必須 Security Group `aws_security_group.{req_sg}` が定義されていません。")

    if "aws_security_group.cny_alb_sg.id" not in combined:
        issues.append("`msa_eap_sg` の送信元に `aws_security_group.cny_alb_sg.id` (SG参照チェーン) を指定してください。")
    if "aws_security_group.msa_eap_sg.id" not in combined:
        issues.append("`cld_rds_sg` の送信元に `aws_security_group.msa_eap_sg.id` (SG参照チェーン) を指定してください。")

    if 'resource "aws_instance" "msa_eap01"' not in combined:
        issues.append("`aws_instance.msa_eap01` が定義されていません。")
    if 'resource "aws_db_instance" "caldera_db01"' not in combined:
        issues.append("`aws_db_instance.caldera_db01` が定義されていません。")
    if re.search(r"publicly_accessible\s*=\s*true", combined) or not re.search(r"publicly_accessible\s*=\s*false", combined):
        issues.append("`aws_db_instance.caldera_db01` には `publicly_accessible = false` を明示してください。")
    if not re.search(r"storage_encrypted\s*=\s*true", combined):
        issues.append("`aws_db_instance.caldera_db01` には `storage_encrypted = true` を設定してください。")
    return issues


def check_serverless(combined: str) -> list[str]:
    issues = []
    for req_r in (
        'resource "aws_s3_bucket" "gale_raw"',
        'resource "aws_s3_bucket_public_access_block"',
        'resource "aws_sqs_queue" "gale_dlq"',
        'resource "aws_sqs_queue" "gale_remote_shared"',
        'resource "aws_lambda_function" "falcon_ingest"',
    ):
        if req_r not in combined:
            issues.append(f"必須リソース `{req_r}` が定義されていません。")

    if "redrive_policy" not in combined or "deadLetterTargetArn" not in combined:
        issues.append("SQS キューに Dead Letter Queue への `redrive_policy` が設定されていません。")

    for qname, qbody in re.findall(r'resource\s+"aws_sqs_queue"\s+"([a-zA-Z0-9_]+)"\s*\{(.*?)\n\}', combined, flags=re.DOTALL):
        if "dlq" in qname:
            continue
        vm = re.search(r"visibility_timeout_seconds\s*=\s*(\d+)", qbody)
        if not vm or int(vm.group(1)) < 180:
            issues.append(f"[SQS `{qname}`] `visibility_timeout_seconds` は Lambda timeout(30s) の6倍以上 (`180`以上) に設定してください。")

    # Forbid IAM wildcard Action = "*" or "s3:*" or "sqs:*"
    if re.search(r'Action\s*=\s*(\[\s*)?"(\*|s3:\*|sqs:\*)"', combined):
        issues.append("IAM ポリシーに過剰なワイルドカード権限 (`*`, `s3:*`, `sqs:*`) が使われています。最小権限に絞ってください。")
    return issues


def check_tenant_onboarding(combined: str, tenant_code: str, tenant_name: str, ext: str) -> list[str]:
    issues = []
    q_res = f'resource "aws_sqs_queue" "gale_tenant_{tenant_code}"'
    if q_res not in combined:
        issues.append(f"`{tenant_name}` 専用キュー `{q_res}` が定義されていません。")
    if f'"gal-${{var.env}}-sqs-{tenant_code}"' not in combined:
        issues.append(f"専用キュー名 `gal-${{var.env}}-sqs-{tenant_code}` が見つかりません。")
    if f'tenant     = "{tenant_name}"' not in combined and f'tenant = "{tenant_name}"' not in combined:
        issues.append(f"専用キューのタグに `tenant = \"{tenant_name}\"` を設定してください。")
    if f'filter_prefix = "incoming/{tenant_code}/"' not in combined or f'filter_suffix = "{ext}"' not in combined:
        issues.append(f"`aws_s3_bucket_notification` に `incoming/{tenant_code}/` (`{ext}`) の振り分け設定がありません。")

    notif_blocks = re.findall(r'resource\s+"aws_s3_bucket_notification"\s+"[a-zA-Z0-9_]+"', combined)
    if len(notif_blocks) != 1:
        issues.append(f"AWS S3 の仕様上、`aws_s3_bucket_notification` リソースはバケット全体で1つだけに統合してください（現在: {len(notif_blocks)}個）。")
    return issues


def check_peering(combined: str, guard_path: Path | None) -> list[str]:
    issues = []
    if 'resource "aws_vpc" "raven_notify"' not in combined:
        issues.append("`aws_vpc.raven_notify` が定義されていません。")
    rv_m = re.search(r'resource\s+"aws_vpc"\s+"raven_notify"\s*\{(.*?)\n\}', combined, flags=re.DOTALL)
    if rv_m and '"10.10.0.0/16"' in rv_m.group(1):
        issues.append("`raven_notify` VPC の CIDR が `Mesa` VPC (`10.10.0.0/16`) と重複しています！`var.raven_vpc_cidr` (`10.20.0.0/16`) を使用してください。")

    if 'resource "aws_vpc_peering_connection" "mesa_to_raven"' not in combined:
        issues.append("`aws_vpc_peering_connection.mesa_to_raven` が定義されていません。")

    peering_routes = re.findall(r'resource\s+"aws_route"\s+"[a-zA-Z0-9_]+"(.*?)\n\}', combined, flags=re.DOTALL)
    pcx_routes = [r for r in peering_routes if "aws_vpc_peering_connection.mesa_to_raven.id" in r]
    if len(pcx_routes) < 2:
        issues.append(f"VPC Peering には往路（Mesa -> Raven）と復路（Raven -> Mesa）の双方向2つの `aws_route` が必要です（現在: {len(pcx_routes)}本）。")

    if 'resource "aws_security_group" "rvn_notifier_sg"' not in combined:
        issues.append("`aws_security_group.rvn_notifier_sg` が定義されていません。")

    if guard_path:
        if not guard_path.exists():
            issues.append(f"検問ポリシーファイルが見つかりません: {guard_path}")
        else:
            gdata = json.loads(guard_path.read_text(encoding="utf-8"))
            pol = gdata.get("callback_security_policy", {})
            if pol.get("required_signature_header") != "X-Twilio-Signature" or "TwilioProxy/" not in pol.get("allowed_user_agent_prefixes", []):
                issues.append(f"[{guard_path}] `X-Twilio-Signature` と `TwilioProxy/` の検問定義を確認してください。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Terra AWS Infrastructure & Remote Monitoring HCL Auditor")
    parser.add_argument("--mode", choices=["network", "compute", "serverless", "tenant-vrt", "peering", "capstone"], required=True)
    parser.add_argument("--dir", required=True, help="Terraform ディレクトリ (aws_work)")
    parser.add_argument("--guard-config", help="configs/raven_callback_guard.json")
    parser.add_argument("--lambda-file", help="lambda_work/falcon_ingest.py (capstone 用)")
    parser.add_argument("--report", help="reports/vol1_capstone_report.md (capstone 用)")
    args = parser.parse_args()

    _, combined, issues = load_hcl_dir(Path(args.dir))
    if not issues:
        issues.extend(check_network(combined))
        if args.mode in ("compute", "serverless", "tenant-vrt", "peering", "capstone"):
            issues.extend(check_compute(combined))
        if args.mode in ("serverless", "tenant-vrt", "peering", "capstone"):
            issues.extend(check_serverless(combined))
        if args.mode in ("tenant-vrt", "peering", "capstone"):
            issues.extend(check_tenant_onboarding(combined, "vrt", "veritasmedia", ".eml"))
        if args.mode in ("peering", "capstone"):
            issues.extend(check_peering(combined, Path(args.guard_config) if args.guard_config else None))
        if args.mode == "capstone":
            issues.extend(check_tenant_onboarding(combined, "atc", "atlascargo", ".json"))
            issues.extend(run_pipeline_simulation(Path(args.lambda_file), test_tenant="all"))
            rep_p = Path(args.report)
            if not rep_p.exists():
                issues.append(f"レポートが見つかりません: {rep_p}")
            else:
                rtxt = rep_p.read_text(encoding="utf-8")
                if "TODO:" in rtxt or "TODO：" in rtxt:
                    issues.append(f"[{rep_p}] 未記入の `TODO:` が残っています。")
                for sec in ("## 1.", "## 2.", "## 3."):
                    if sec not in rtxt:
                        issues.append(f"[{rep_p}] 必須セクション `{sec}` が不足しています。")

    print(f"=== AWS Terraform アーキテクチャ・セキュリティ監査 (mode={args.mode}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の修正ポイントがあります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    if args.mode == "capstone":
        print("  ✅ [1/4] Mesa マルチAZ 3層 VPC ＆ SG参照チェーン (ALB -> Mesa EC2 -> Caldera 非公開暗号化RDS) OK")
        print("  ✅ [2/4] Gale (S3/SQS+DLQ) × Falcon (Lambda) 最小権限 IAM ＆ 案件別キュー分離 (vrt / atc 単一S3通知統合) OK")
        print("  ✅ [3/4] Raven 自動通知専用 VPC (10.20.0.0/16) 双方向 Peering ルート ＆ 署名検問ルール OK")
        print("  ✅ [4/4] マルチテナント遠隔取込 E2E 実動検証 ＆ 設計サマリーレポート全項目 OK")
        print("\n🎉 Course 3 / Vol.1 総仕上げ演習の全検査項目をクリアしました！PRを作成してセルフマージしてください！")
    else:
        print("✅ PASS (すべての AWS クラウド設計・セキュリティ基準を満たしています！)")


if __name__ == "__main__":
    main()
