# ⚠️ 第1コマ改修用スターター：GCP 初学者が陥りやすい重大なセキュリティ違反が5箇所含まれています！
#   1. auto_create_subnetworks = true かつ SSH(22) が 0.0.0.0/0 に全開放されている
#   2. GCE に access_config {} (外部グローバルIP) が付き、過剰な cloud-platform フルスコープが使われている
#   3. GCS バケットに uniform_bucket_level_access と public_access_prevention = "enforced" がない
#   4. Cloud SQL が ipv4_enabled = true (パブリックIP公開) かつ DB パスワードが平文直書きされている
#   5. GCP の共通ラベル (labels / user_labels) に Terra 必須5共通ラベルが設定されていない

resource "google_compute_network" "strata_vpc" {
  name                    = "str-bad-auto-vpc"
  auto_create_subnetworks = true
}

resource "google_compute_firewall" "bad_ssh_open" {
  name    = "allow-ssh-from-anywhere"
  network = google_compute_network.strata_vpc.name

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }

  source_ranges = ["0.0.0.0/0"]
}

resource "google_compute_instance" "strata_gce01" {
  name         = "str-dev-gce01"
  machine_type = "e2-medium"
  zone         = "asia-northeast1-a"

  boot_disk {
    initialize_params {
      image = "ubuntu-os-cloud/ubuntu-2204-lts"
    }
  }

  network_interface {
    network = google_compute_network.strata_vpc.id
    access_config {}
  }

  service_account {
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
  }
}

resource "google_storage_bucket" "strata_archive" {
  name     = "str-dev-insecure-bucket"
  location = "asia-northeast1"
}

resource "google_sql_database_instance" "strata_sql01" {
  name             = "str-dev-sql01"
  database_version = "MYSQL_8_0"
  region           = "asia-northeast1"

  settings {
    tier = "db-f1-micro"
    ip_configuration {
      ipv4_enabled = true
    }
  }
}

resource "google_sql_user" "strata_app_user" {
  name     = "strata_app"
  instance = google_sql_database_instance.strata_sql01.name
  password = "PlainHardcodedGcpSqlPassword!"
}
