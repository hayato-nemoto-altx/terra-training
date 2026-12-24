# 第6コマ：Vol.3 総仕上げ演習（Strata Dev/Prd 環境差分コード一式とインフラ静的監査PR完結）（約45分）

いよいよ **Course 3（`terra-03-cloud-infra`：AWS / GCP 基盤構築・DB無停止保守編 全3巻・18コマ）全体のフィナーレ** となる総仕上げミッションです！

第5コマで次世代基盤 `Strata` の開発環境（`str-dev`）への Public API 再現に成功しました。総仕上げでは、同じ `modules/public_api` モジュールを再利用しつつ、本番要件（**マルチゾーンHA `REGIONAL` Cloud SQL ＋ PITR 有効 ＋ `deletion_protection = true`、GKE Autopilot 本番構成、コールドスタートを防ぐ `min_function_instances = 2`・高スループット上限**）を備えた **`Strata` 本番環境（`gcp_work/envs/strata_prd/`）** を実装し、`str-dev` vs `str-prd` の環境差分設計レポートとともに一括監査を通過させて Pull Request を完結させましょう！

---

## ミッション要件の確認

VS Code で以下の2ファイルを開いて仕様を確認してください。
1. **総仕上げ演習 要件定義書**：`05_playground/missions/vol3_capstone/mission_brief.md`
2. **Strata 次世代基盤 再現・環境差分設計レポート雛形**：`05_playground/missions/vol3_capstone/report_template.md`

---

## Step 1. 作業ブランチを切り、`strata_prd` フォルダとレポート雛形を準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol3-capstone-strata-prd

mkdir -p gcp_work/envs/strata_prd reports
cp 05_playground/terraform_gcp/versions.tf gcp_work/envs/strata_prd/
cp 05_playground/missions/vol3_capstone/report_template.md reports/vol3_capstone_report.md
```

---

## Step 2. `Strata` 本番環境（`gcp_work/envs/strata_prd/main.tf`）を実装する

`mission_brief.md` の仕様に沿って、`gcp_work/envs/strata_prd/main.tf` を作成します。第5コマの `strata_dev/main.tf` と見比べながら、**「どこがモジュール共通で、どこが `dev` と `prd` の意図的な設計差分か」** を意識して記述してください！

```hcl
locals {
  project_id = "terra-strata-prd"
  region     = "asia-northeast1"
  env        = "prd"

  prd_labels = {
    tenant     = "platform"
    system     = "strata"
    sys_code   = "str"
    env        = "prd"
    managed_by = "terraform"
  }
}

provider "google" {
  project = local.project_id
  region  = local.region
}

provider "google-beta" {
  project = local.project_id
  region  = local.region
}

# 1. Strata Prd 専用 VPC & Subnet (str-dev 10.61/16 とも AWS 10.10/16 とも重複しない 10.62.10.0/24)
resource "google_compute_network" "str_prd_vpc" {
  name                    = "str-prd-vpc01"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "str_prd_subnet" {
  name                     = "str-prd-subnet-ane1"
  ip_cidr_range            = "10.62.10.0/24"
  region                   = local.region
  network                  = google_compute_network.str_prd_vpc.id
  private_ip_google_access = true
}

# 2. 非公開 GCS アーカイブバケット & Secret Manager
resource "google_storage_bucket" "fn_source_bucket" {
  name                        = "${local.project_id}-str-prd-fn-src"
  location                    = local.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels                      = local.prd_labels
}

resource "google_secret_manager_secret" "public_api_hmac" {
  secret_id = "str-prd-public-api-hmac"
  labels    = local.prd_labels

  replication {
    auto {}
  }
}

# 3. 同じ Public API モジュールを本番スケール設定 (コールドスタートゼロ min=2 / max=20) で呼び出し
module "strata_public_api" {
  source = "../../modules/public_api"

  project_id             = local.project_id
  region                 = local.region
  tenant                 = "platform"
  system_name            = "strata"
  sys_prefix             = "str"
  env                    = local.env
  function_source_bucket = google_storage_bucket.fn_source_bucket.name
  function_source_object = "releases/public_api_receiver_prd.zip"
  hmac_secret_id         = google_secret_manager_secret.public_api_hmac.secret_id

  min_function_instances = 2
  max_function_instances = 20
  max_delivery_attempts  = 5
  rate_limit_per_minute  = 3000
}

# 4. Strata Prd 本番 GKE Autopilot クラスタ (Private Nodes + 削除保護 ON)
resource "google_container_cluster" "str_prd_gke01" {
  name                = "str-prd-gke01"
  location            = local.region
  enable_autopilot    = true
  deletion_protection = true

  network    = google_compute_network.str_prd_vpc.id
  subnetwork = google_compute_subnetwork.str_prd_subnet.id

  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = false
    master_ipv4_cidr_block  = "172.16.1.32/28"
  }

  release_channel {
    channel = "REGULAR"
  }

  resource_labels = local.prd_labels
}

# 5. Strata Prd 本番 マルチゾーンHA Cloud SQL (REGIONAL + 削除保護 ON + PITR/バイナリログ ON)
resource "google_sql_database_instance" "str_prd_sql01" {
  name                = "str-prd-sql01"
  database_version    = "MYSQL_8_0"
  region              = local.region
  deletion_protection = true

  settings {
    tier              = "db-custom-2-7680"
    availability_type = "REGIONAL"
    user_labels       = local.prd_labels

    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.str_prd_vpc.id
    }

    backup_configuration {
      enabled                        = true
      binary_log_enabled             = true
      point_in_time_recovery_enabled = true
    }
  }
}

output "strata_prd_public_api_host" {
  value = module.strata_public_api.gateway_default_hostname
}

output "strata_prd_pubsub_topic" {
  value = module.strata_public_api.pubsub_topic_name
}
```

---

## Step 3. レポートを記入し、Vol.3 総仕上げ一括セルフチェッカーを実行する！

VS Code で `reports/vol3_capstone_report.md` を開き、`str-dev` と `str-prd` の環境差分設計やセキュリティポイントを記入（`TODO:` をすべて解消）します。
準備ができたら、以下の総仕上げ一括検査スクリプトを実行しましょう！

```bash
python3 05_playground/scripts/inspect_c3vol3_submission.py   --base-dir gcp_work/base_infra   --k8s-manifest gcp_work/k8s_manifests/strata_workloads.yaml   --module-dir gcp_work/modules/public_api   --dev-dir gcp_work/envs/strata_dev   --prd-dir gcp_work/envs/strata_prd   --function-file functions_work/public_api_receiver.py   --report reports/vol3_capstone_report.md
```

**`🎉 Course 3 / Vol.3 総仕上げ演習（および Course 3 全18コマ）の全検査項目をクリアしました！`** と表示されれば完全合格です！

---

## Step 4. PR セルフレビュー＆セルフマージで Course 3 を完走する！

```bash
git status
git add gcp_work/base_infra/*.tf         gcp_work/k8s_manifests/*.yaml         gcp_work/modules/public_api/*         gcp_work/envs/strata_dev/*.tf         gcp_work/envs/strata_prd/*.tf         functions_work/public_api_receiver.py         reports/vol3_capstone_report.md
git commit -m "Course 3 Vol.3 総仕上げ：Strata Dev/Prd 環境再現 Terraform 一式とインフラ静的監査を完了"
git push -u origin feature/c3vol3-capstone-strata-prd
```

GitHub 上で Pull Request を作成し、`Files changed` タブでサービスアカウント鍵（`*.json`）や `.env`、`.tfstate` が一切混入していないことをセルフレビューしてから `main` へマージ（その後 `git checkout main && git pull origin main`）してください。

---

## 🎓 Course 3（`terra-03-cloud-infra` 全3巻・18コマ）完走おめでとうございます！

これで **AWS ネットワーク＆サーバーレス遠隔監視（Vol.1）・`Caldera` Aurora MySQL 8.0 アップグレード＆無欠損メンテ再連携（Vol.2）・Google Cloud 次世代基盤 `Strata` と Public API モジュール環境再現（Vol.3）** まで、マルチクラウド基盤エンジニアの中核スキルをすべて制覇しました！

残るコースは以下の2つです。
* **`Course 4`（`terra-04-data-platform`）**：データマート基盤 `Orca`（Airflow × Snowflake 30日間無料トライアル・SnowSQL・Datadog カスタムクエリ・本番 Runbook 編）
* **`Course 5`（`terra-05-platform-ops`）**：統合監視基盤 `Mesa` 仕様深掘り・Redmine/Backlog 依頼対応・機能改修・商用エラー調査・`@platform-ops` 問い合わせ対応の実務総仕上げ編
