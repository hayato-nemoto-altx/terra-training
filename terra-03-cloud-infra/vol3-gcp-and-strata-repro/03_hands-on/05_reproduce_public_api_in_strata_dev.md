# 第5コマ：GCP Public API の環境を次世代基盤 Strata Dev（str-dev）に再現するコード実装（約40分）

第4コマで「どこにでも展開できる Public API の金型（`modules/public_api`）」が完成しました！
第5コマでは、このモジュールを呼び出して **次世代基盤 `Strata` の開発環境（`str-dev`：プロジェクト `terra-strata-dev`）に Public API 受付環境とシングル構成バックエンド（GCS / ZONAL Cloud SQL）を一式再現** し、ローカルエミュレータで `str-dev` 環境としてのイベント受付〜Pub/Sub 連携まで疎通確認します！

---

## Step 1. 作業ブランチを切り、`strata_dev` 環境ディレクトリを準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol3-reproduce-strata-dev

mkdir -p gcp_work/envs/strata_dev
cp 05_playground/terraform_gcp/versions.tf gcp_work/envs/strata_dev/
cp 05_playground/terraform_gcp/envs/strata_dev/main.tf gcp_work/envs/strata_dev/
```

---

## Step 2. `gcp_work/envs/strata_dev/main.tf` で Public API 環境を `str-dev` に再現する

VS Code で `gcp_work/envs/strata_dev/main.tf` を開き、以下の通り ① Cloud Functions コード配布用 GCS バケット、② Secret Manager シークレット箱定義、③ **`module "strata_public_api"` の呼び出し（`env = "dev"`, `sys_prefix = "str"`）**、④ 開発コスト最適の **`ZONAL` シングル Cloud SQL（`str-dev-sql01`）** を組み合わせて実装します！

```hcl
locals {
  project_id = "terra-strata-dev"
  region     = "asia-northeast1"
  env        = "dev"

  dev_labels = {
    tenant     = "platform"
    system     = "strata"
    sys_code   = "str"
    env        = "dev"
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

# 1. Strata Dev 専用 VPC & Subnet
resource "google_compute_network" "str_dev_vpc" {
  name                    = "str-dev-vpc01"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "str_dev_subnet" {
  name                     = "str-dev-subnet-ane1"
  ip_cidr_range            = "10.61.10.0/24"
  region                   = local.region
  network                  = google_compute_network.str_dev_vpc.id
  private_ip_google_access = true
}

# 2. Cloud Functions アーカイブ保管用 非公開 GCS バケット & Secret Manager 定義
resource "google_storage_bucket" "fn_source_bucket" {
  name                        = "${local.project_id}-str-dev-fn-src"
  location                    = local.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels                      = local.dev_labels
}

resource "google_secret_manager_secret" "public_api_hmac" {
  secret_id = "str-dev-public-api-hmac"
  labels    = local.dev_labels

  replication {
    auto {}
  }
}

# 3. ★ 第4コマのモジュールを呼び出し、既存 Public API 環境を Strata Dev (str-dev) へ完全再現！
module "strata_public_api" {
  source = "../../modules/public_api"

  project_id             = local.project_id
  region                 = local.region
  tenant                 = "platform"
  system_name            = "strata"
  sys_prefix             = "str"
  env                    = local.env
  function_source_bucket = google_storage_bucket.fn_source_bucket.name
  function_source_object = "releases/public_api_receiver_dev.zip"
  hmac_secret_id         = google_secret_manager_secret.public_api_hmac.secret_id

  # Dev 環境向け軽量スケーリング設定
  min_function_instances = 0
  max_function_instances = 3
  max_delivery_attempts  = 5
  rate_limit_per_minute  = 120
}

# 4. Strata Dev 用 シングル構成 Cloud SQL (ZONAL・削除保護オフで素早く検証可能)
resource "google_sql_database_instance" "str_dev_sql01" {
  name                = "str-dev-sql01"
  database_version    = "MYSQL_8_0"
  region              = local.region
  deletion_protection = false

  settings {
    tier              = "db-f1-micro"
    availability_type = "ZONAL"
    user_labels       = local.dev_labels

    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.str_dev_vpc.id
    }
  }
}

output "strata_dev_public_api_host" {
  value = module.strata_public_api.gateway_default_hostname
}

output "strata_dev_pubsub_topic" {
  value = module.strata_public_api.pubsub_topic_name
}
```

---

## Step 3. `strata_dev` 再現構成リンターと `str-dev` エミュレータ疎通テストを実行する！

```bash
python3 05_playground/scripts/inspect_gcp_strata_hcl.py   --mode strata-dev   --dir gcp_work/envs/strata_dev

# 再現した str-dev パラメータを解決して Public API -> Functions -> gal-dev-pubsub-publicapi 疎通を検証！
python3 05_playground/scripts/simulate_gcp_public_api.py   --function-file functions_work/public_api_receiver.py   --env-tf-dir gcp_work/envs/strata_dev   --target-env dev
```

モジュール化したおかげで、API Gateway・Cloud Functions・Pub/Sub・DLQ・最小権限 SA の複雑な配線ミスを一切起こすことなく、わずか数十行で `str-dev` 環境へ Public API が完全再現されました！

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add gcp_work/envs/strata_dev/*.tf
git commit -m "Course 3 Vol.3 第5コマ：Public API モジュールを用いて次世代基盤 Strata Dev(str-dev) 環境を再現"
git push -u origin feature/c3vol3-reproduce-strata-dev
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
