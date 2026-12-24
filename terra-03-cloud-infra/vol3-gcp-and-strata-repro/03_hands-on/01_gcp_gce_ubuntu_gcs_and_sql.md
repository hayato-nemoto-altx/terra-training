# 第1コマ：GCP サーバー＆DB構築の Terraform 化（GCE Ubuntu / Cloud Storage GCS / Cloud SQL MySQL）（約35分）

いよいよ Google Cloud 次世代基盤 **`Strata`（3文字コード：`str`）** の構築スタートです！
第1コマでは、`Strata` の基礎インフラとなる **カスタム VPC/Subnet・GCE Ubuntu インスタンス・Cloud Storage（GCS）バケット・Cloud SQL（MySQL 8.0）** を `hashicorp/google` プロバイダでコード化します。

スターターの `compute_storage_sql_starter.tf` には、GCP 初学者がよくやってしまう **「GCE へのパブリックIP自動付与と過剰権限デフォルトSA」「パブリック公開可能な GCS バケット」「`ipv4_enabled = true` で外部露出した Cloud SQL」「`tags` と `labels` の取り違え」** が含まれています。これらをすべてセキュアな本番基準へ改修しましょう！

---

## Step 1. 作業ブランチを切り、脆弱な GCP スターターをリンターで診断する

`vol3-gcp-and-strata-repro` 直下にいることを確認してブランチを作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol3-gcp-gce-gcs-sql

mkdir -p gcp_work/base_infra
cp 05_playground/terraform_gcp/versions.tf gcp_work/base_infra/
cp 05_playground/terraform_gcp/variables.tf gcp_work/base_infra/
cp 05_playground/terraform_gcp/compute_storage_sql_starter.tf gcp_work/base_infra/main.tf
```

まずはコピー直後の状態で、GCP アーキテクチャ＆セキュリティ監査リンターを実行してみましょう！

```bash
python3 05_playground/scripts/inspect_gcp_strata_hcl.py   --mode compute-sql   --dir gcp_work/base_infra
```

セキュリティ違反と設計不備が一覧で検出されました！

---

## Step 2. 最小権限 SA・プライベート GCE・非公開強制 GCS・環境連動 HA Cloud SQL を実装する

VS Code で `gcp_work/base_infra/main.tf` を開き、以下のセキュアな Google Cloud 構成に書き換えて保存しましょう。

### 改修の4大ポイント
1. **カスタムモード VPC ＆ IAP 限定 SSH ファイアウォール**：`auto_create_subnetworks = false` で不要な全リージョンサブネット自動生成を防ぎ、SSH（`22/tcp`）はインターネット `0.0.0.0/0` ではなく Google Identity-Aware Proxy（**`35.235.240.0/20`**）からのみ許可します。
2. **GCE Ubuntu（`str-${var.env}-gce01`）**：専用 `google_service_account` を作成して割り当て、`network_interface` に `access_config` を書かずパブリックIPなし（内部IPのみ）にします。
3. **Cloud Storage（`str-${var.env}-gcs-archive`）**：`uniform_bucket_level_access = true` と `public_access_prevention = "enforced"` を両方有効化します。
4. **Cloud SQL MySQL 8.0（`str-${var.env}-sql01`）**：`var.env == "prd" ? "REGIONAL" : "ZONAL"` で開発シングル／本番マルチゾーンHAを自動切り替えし、`ipv4_enabled = false`（プライベート接続のみ）と `user_labels = local.strata_labels` を設定します。

```hcl
locals {
  strata_labels = {
    tenant     = "platform"
    system     = "strata"
    sys_code   = "str"
    env        = var.env
    managed_by = "terraform"
  }
}

# 1. Strata カスタムモード VPC & 東京リージョン Subnet
resource "google_compute_network" "strata_vpc" {
  name                    = "str-${var.env}-vpc01"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "strata_app_subnet" {
  name                     = "str-${var.env}-subnet-ane1"
  ip_cidr_range            = "10.60.10.0/24"
  region                   = var.gcp_region
  network                  = google_compute_network.strata_vpc.id
  private_ip_google_access = true
}

# IAP (Identity-Aware Proxy: 35.235.240.0/20) 経由のみ管理 SSH を許可（0.0.0.0/0 開放禁止！）
resource "google_compute_firewall" "allow_iap_ssh_only" {
  name    = "str-${var.env}-fw-allow-iap-ssh"
  network = google_compute_network.strata_vpc.name

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }

  source_ranges = ["35.235.240.0/20"]
  target_tags   = ["strata-gce-worker"]
}

# 2. GCE Ubuntu 22.04 インスタンス & 最小権限カスタム Service Account
resource "google_service_account" "strata_gce_sa" {
  account_id   = "str-${var.env}-gce-sa"
  display_name = "Strata GCE Worker Custom Service Account (${var.env})"
}

resource "google_compute_instance" "strata_gce01" {
  name         = "str-${var.env}-gce01"
  machine_type = "e2-medium"
  zone         = "${var.gcp_region}-a"
  tags         = ["strata-gce-worker"]
  labels       = local.strata_labels

  boot_disk {
    initialize_params {
      image = "ubuntu-os-cloud/ubuntu-2204-lts"
      size  = 30
      type  = "pd-balanced"
    }
  }

  # access_config ブロックを持たせないことで外部パブリックIPの付与を防止！
  network_interface {
    subnetwork = google_compute_subnetwork.strata_app_subnet.id
  }

  metadata = {
    enable-oslogin = "TRUE"
  }

  service_account {
    email  = google_service_account.strata_gce_sa.email
    scopes = ["https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring.write"]
  }
}

# 3. Cloud Storage (GCS) イベントアーカイブバケット (パブリック公開強制ブロック + 均一アクセス制御)
resource "google_storage_bucket" "strata_archive" {
  name                        = "${var.gcp_project_id}-str-${var.env}-gcs-archive"
  location                    = var.gcp_region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels                      = local.strata_labels

  versioning {
    enabled = true
  }
}

# 4. Cloud SQL MySQL 8.0 (dev/stg は ZONAL シングル、prd は REGIONAL マルチゾーンHA)
resource "google_sql_database_instance" "strata_sql01" {
  name                = "str-${var.env}-sql01"
  database_version    = "MYSQL_8_0"
  region              = var.gcp_region
  deletion_protection = var.env == "prd" ? true : false

  settings {
    tier              = var.env == "prd" ? "db-custom-2-7680" : "db-f1-micro"
    availability_type = var.env == "prd" ? "REGIONAL" : "ZONAL"
    user_labels       = local.strata_labels

    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.strata_vpc.id
    }

    backup_configuration {
      enabled            = true
      binary_log_enabled = var.env == "prd" ? true : false
    }
  }
}

resource "google_sql_user" "strata_app_user" {
  name     = "strata_app"
  instance = google_sql_database_instance.strata_sql01.name
  password = var.strata_db_password
}
```

---

## Step 3. GCP 静的セキュリティ検査を通過させて PR セルフマージする！

```bash
python3 05_playground/scripts/inspect_gcp_strata_hcl.py   --mode compute-sql   --dir gcp_work/base_infra
```

`✅ PASS` を確認したら、`git status` で `.env` が追跡されていないことを確かめてコミット＆PRセルフマージを行います。

```bash
git status
git add gcp_work/base_infra/*.tf
git commit -m "Course 3 Vol.3 第1コマ：Strata GCE Ubuntu・非公開GCS・環境連動HA Cloud SQLをコード化"
git push -u origin feature/c3vol3-gcp-gce-gcs-sql
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
