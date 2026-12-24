#!/usr/bin/env python3
"""Course 3 / Vol.3 全コマ共通：Google Cloud (Strata) Terraform HCL & GKE Kubernetes YAML 静的セキュリティ監査リンター"""
import argparse
from pathlib import Path
import re

CONFLICT_RE = re.compile(r"^(<{7}|={7}|>{7})", re.MULTILINE)
HARDCODED_CRED_RE = re.compile(r'\b(password|credentials)\s*=\s*"[^"$]{6,}"', re.IGNORECASE)
HEX32_K8S_RE = re.compile(r'value:\s*["\']?[0-9a-fA-F]{32}["\']?')


def strip_comments(text: str) -> str:
    return "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#") and not l.lstrip().startswith("//"))


def load_tf_dir(tf_dir: Path) -> tuple[dict[str, str], str, list[str]]:
    if not tf_dir.exists():
        return {}, "", [f"ディレクトリが見つかりません: {tf_dir}"]
    issues = []
    by_file: dict[str, str] = {}
    for p in sorted(tf_dir.glob("*.tf")):
        raw = p.read_text(encoding="utf-8")
        if CONFLICT_RE.search(raw):
            issues.append(f"[{p}] Git コンフリクトマーカーが残っています。")
        cleaned = strip_comments(raw)
        if HARDCODED_CRED_RE.search(cleaned):
            issues.append(f"[{p}] パスワードまたはサービスアカウント認証情報が直書きされています！")
        if cleaned.count("{") != cleaned.count("}"):
            issues.append(f"[{p}] 波括弧 `{{` ({cleaned.count('{')}) と `}}` ({cleaned.count('}')}) の数が一致していません。")
        by_file[p.name] = cleaned

    if list(tf_dir.glob("*.tfstate*")) or list(tf_dir.glob("*credentials*.json")):
        issues.append(f"[{tf_dir}] `.tfstate` またはサービスアカウント JSON 鍵ファイルが置かれています！即座に除外してください。")
    return by_file, "\n".join(by_file.values()), issues


def check_compute_sql(combined: str) -> list[str]:
    issues = []
    if re.search(r"auto_create_subnetworks\s*=\s*true", combined) or not re.search(r"auto_create_subnetworks\s*=\s*false", combined):
        issues.append("VPC (`google_compute_network`) はカスタムモード (`auto_create_subnetworks = false`) で作成してください。")

    # Firewall must not allow 0.0.0.0/0 on port 22
    for fw_name, fw_body in re.findall(r'resource\s+"google_compute_firewall"\s+"([a-zA-Z0-9_]+)"\s*\{(.*?)\n\}', combined, flags=re.DOTALL):
        if '"0.0.0.0/0"' in fw_body and '"22"' in fw_body:
            issues.append(f"[Firewall `{fw_name}`] SSH (`22/tcp`) が `0.0.0.0/0` に開放されています！IAP (`35.235.240.0/20`) 等に限定してください。")

    # GCE checks: custom SA, no cloud-platform full scope, no access_config public IP
    if 'resource "google_service_account"' not in combined:
        issues.append("GCE 用の最小権限カスタム `google_service_account` を定義してください。")
    if "auth/cloud-platform" in combined:
        issues.append("GCE に過剰なフルスコープ `auth/cloud-platform` が指定されています。`logging.write` / `monitoring.write` 等に絞ってください。")
    if re.search(r"\baccess_config\s*\{", combined):
        issues.append("GCE の `network_interface` に `access_config`（外部グローバルIP付与）が残っています。削除して内部IP専用にしてください。")

    # GCS checks
    if not re.search(r"uniform_bucket_level_access\s*=\s*true", combined):
        issues.append("GCS バケットに `uniform_bucket_level_access = true` を設定してください。")
    if not re.search(r'public_access_prevention\s*=\s*"enforced"', combined):
        issues.append("GCS バケットに `public_access_prevention = \"enforced\"` を設定してください。")

    # Cloud SQL checks
    if re.search(r"ipv4_enabled\s*=\s*true", combined) or not re.search(r"ipv4_enabled\s*=\s*false", combined):
        issues.append("Cloud SQL の `ip_configuration` で `ipv4_enabled = false`（パブリックIP無効）を設定してください。")
    if '"REGIONAL"' not in combined or '"ZONAL"' not in combined:
        issues.append("Cloud SQL の `availability_type` で `prd` 時は `REGIONAL`、それ以外は `ZONAL` になる条件式を設定してください。")
    if "user_labels" not in combined:
        issues.append("Cloud SQL の `settings` 内に `user_labels` を設定してください。")

    for lbl in ("tenant", "system", "sys_code", "env", "managed_by"):
        if not re.search(rf"\b{lbl}\s*=", combined):
            issues.append(f"Terra 必須5共通ラベル `{lbl}` が定義されていません。")
    return issues


def check_gke_and_k8s(combined: str, k8s_path: Path | None) -> list[str]:
    issues = []
    if 'resource "google_container_cluster"' not in combined:
        issues.append("GKE クラスタ (`google_container_cluster`) が定義されていません。")
    if not re.search(r"enable_autopilot\s*=\s*true", combined):
        issues.append("GKE クラスタで `enable_autopilot = true` を有効化してください。")
    if not re.search(r"enable_private_nodes\s*=\s*true", combined):
        issues.append("GKE `private_cluster_config` で `enable_private_nodes = true` を設定してください。")

    if not k8s_path or not k8s_path.exists():
        return issues + [f"Kubernetes マニフェストが見つかりません: {k8s_path}"]

    ktxt = k8s_path.read_text(encoding="utf-8")
    if "\t" in ktxt:
        issues.append(f"[{k8s_path}] YAML 内にタブ文字が含まれています。")
    if HEX32_K8S_RE.search(ktxt):
        issues.append(f"[{k8s_path}] `DD_API_KEY` 等に32文字の生キーが平文 `value:` で直書きされています！`secretKeyRef` を使用してください。")
    if "secretKeyRef:" not in ktxt:
        issues.append(f"[{k8s_path}] `DD_API_KEY` を Kubernetes Secret から参照する `secretKeyRef:` が見つかりません。")
    if "kind: Deployment" not in ktxt or "kind: DaemonSet" not in ktxt:
        issues.append(f"[{k8s_path}] ワーカー `Deployment` と Datadog Agent `DaemonSet` の両方を定義してください。")
    if ktxt.count("requests:") < 2 or ktxt.count("limits:") < 2:
        issues.append(f"[{k8s_path}] GKE Autopilot 要件に従い、両方の Pod コンテナに `resources.requests` と `resources.limits` を定義してください。")
    for lbl in ("tenant:", "system:", "sys_code:", "env:", "managed_by:"):
        if lbl not in ktxt:
            issues.append(f"[{k8s_path}] Terra 必須5共通ラベル `{lbl}` が不足しています。")
    return issues


def check_public_api_module(tf_dir: Path, combined: str) -> list[str]:
    issues = []
    for req_f in ("variables.tf", "main.tf", "outputs.tf", "openapi_spec.yaml.tftpl"):
        if not (tf_dir / req_f).exists():
            issues.append(f"[Module `{tf_dir}`] 必須ファイル `{req_f}` が不足しています。")

    for req_res in (
        'resource "google_pubsub_topic" "public_api_dlq"',
        'resource "google_pubsub_topic" "public_api_main"',
        'resource "google_pubsub_subscription" "public_api_worker_sub"',
        'resource "google_cloudfunctions2_function" "public_api_receiver"',
        'resource "google_cloud_run_service_iam_member" "allow_apigw_only"',
        'resource "google_api_gateway_api" "public_api"',
        'resource "google_api_gateway_api_config" "public_api_cfg"',
        'resource "google_api_gateway_gateway" "public_api_gw"',
    ):
        if req_res not in combined:
            issues.append(f"[Module] 必須リソース `{req_res}` が定義されていません。")

    if "dead_letter_policy" not in combined:
        issues.append("[Module] Pub/Sub サブスクリプションに `dead_letter_policy` が設定されていません。")
    if "secret_environment_variables" not in combined:
        issues.append("[Module] Cloud Functions Gen2 の署名シークレットは `secret_environment_variables` (Secret Manager連携) で注入してください。")
    if "allUsers" in combined or "allAuthenticatedUsers" in combined:
        issues.append("[Module] Cloud Functions が `allUsers` 等へ直接一般公開されています！API Gateway 専用 SA のみに絞ってください。")

    main_only = (tf_dir / "main.tf").read_text(encoding="utf-8") if (tf_dir / "main.tf").exists() else ""
    if re.search(r'"[a-z]{3}-(dev|stg|prd)-', main_only):
        issues.append("[Module `main.tf`] リソース名に `-dev-` や `-prd-` がハードコードされています！`${var.env}` を使用して再利用可能にしてください。")

    out_txt = (tf_dir / "outputs.tf").read_text(encoding="utf-8") if (tf_dir / "outputs.tf").exists() else ""
    if len(re.findall(r'output\s+"[a-zA-Z0-9_]+"', out_txt)) < 3:
        issues.append("[Module `outputs.tf`] ゲートウェイホスト名や Pub/Sub トピック名など3つ以上の `output` を定義してください。")
    return issues


def check_strata_env(tf_dir: Path, combined: str, expected_env: str) -> list[str]:
    issues = []
    if 'module "strata_public_api"' not in combined or not re.search(r'source\s*=\s*"\.\./\.\./modules/public_api"', combined):
        issues.append(f"[{tf_dir}] `module \"strata_public_api\"` (`source = \"../../modules/public_api\"`) を呼び出してください。")
    if not (tf_dir / "../../modules/public_api/main.tf").resolve().exists():
        issues.append(f"[{tf_dir}] 参照先モジュール `../../modules/public_api/main.tf` が存在しません。")

    if not re.search(rf'\benv\s*=\s*"{expected_env}"', combined):
        issues.append(f"[{tf_dir}] 環境識別子 `env = \"{expected_env}\"` を設定してください。")
    if not re.search(r"ipv4_enabled\s*=\s*false", combined):
        issues.append(f"[{tf_dir}] Cloud SQL は `ipv4_enabled = false`（プライベートIPのみ）にしてください。")
    if not re.search(r'public_access_prevention\s*=\s*"enforced"', combined):
        issues.append(f"[{tf_dir}] GCS バケットに `public_access_prevention = \"enforced\"` を設定してください。")

    if expected_env == "dev":
        if '"ZONAL"' not in combined:
            issues.append("[strata_dev] 開発環境の Cloud SQL はコスト最適のシングル構成 (`availability_type = \"ZONAL\"`) にしてください。")
    elif expected_env == "prd":
        if '"REGIONAL"' not in combined:
            issues.append("[strata_prd] 本番環境の Cloud SQL はマルチゾーンHA構成 (`availability_type = \"REGIONAL\"`) にしてください。")
        if not re.search(r"point_in_time_recovery_enabled\s*=\s*true", combined):
            issues.append("[strata_prd] 本番 Cloud SQL では `point_in_time_recovery_enabled = true` を有効化してください。")
        if len(re.findall(r"deletion_protection\s*=\s*true", combined)) < 2:
            issues.append("[strata_prd] 本番の GKE クラスタと Cloud SQL の両方で `deletion_protection = true` を有効化してください。")
        if 'resource "google_container_cluster" "str_prd_gke01"' not in combined:
            issues.append("[strata_prd] 本番 GKE Autopilot クラスタ `google_container_cluster.str_prd_gke01` を定義してください。")
        m_min = re.search(r"min_function_instances\s*=\s*(\d+)", combined)
        if not m_min or int(m_min.group(1)) < 2:
            issues.append("[strata_prd] 本番 Public API のコールドスタートを防ぐため `min_function_instances` は `2` 以上に設定してください。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Terra Google Cloud & Next-Gen Strata HCL / K8s Auditor")
    parser.add_argument("--mode", choices=["compute-sql", "gke-k8s", "module", "strata-dev", "strata-prd"], required=True)
    parser.add_argument("--dir", required=True, help="検査対象の Terraform ディレクトリ")
    parser.add_argument("--k8s-manifest", help="第2コマの Kubernetes YAML パス")
    args = parser.parse_args()

    tf_dir = Path(args.dir)
    _, combined, issues = load_tf_dir(tf_dir)
    if not issues:
        if args.mode == "compute-sql":
            issues.extend(check_compute_sql(combined))
        elif args.mode == "gke-k8s":
            issues.extend(check_compute_sql(combined))
            issues.extend(check_gke_and_k8s(combined, Path(args.k8s_manifest) if args.k8s_manifest else None))
        elif args.mode == "module":
            issues.extend(check_public_api_module(tf_dir, combined))
        elif args.mode == "strata-dev":
            issues.extend(check_strata_env(tf_dir, combined, "dev"))
        elif args.mode == "strata-prd":
            issues.extend(check_strata_env(tf_dir, combined, "prd"))

    print(f"=== GCP & Strata インフラ静的セキュリティ監査 (mode={args.mode}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の修正ポイントがあります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("✅ PASS (すべての Google Cloud 設計・最小権限・Terra ラベル規約を満たしています！)")


if __name__ == "__main__":
    main()
