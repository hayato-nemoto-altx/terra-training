# 第4コマ：Terraform による GCP Public API 受付環境のモジュール化・コード化（約35分）

第3コマで Cloud Functions 側のアプリケーションコードが動いたので、第4コマではこの **`API Gateway ➔ Cloud Functions (Gen2) ➔ Cloud Pub/Sub (+ Dead Letter Topic)`** のインフラ一式を、どの GCP プロジェクトや環境（既存環境・`str-dev`・`str-prd`）にも一瞬で展開できる **再利用可能な Terraform モジュール（`gcp_work/modules/public_api/`）** としてコード化します！

---

## Step 1. 作業ブランチを切り、モジュール雛形をコピーする

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol3-public-api-module

mkdir -p gcp_work/modules/public_api
cp 05_playground/terraform_gcp/modules/public_api/* gcp_work/modules/public_api/
```

まずはコピーした直後のモジュール雛形をリンターにかけて、何が不足しているか確認しましょう。

```bash
python3 05_playground/scripts/inspect_gcp_strata_hcl.py   --mode module   --dir gcp_work/modules/public_api
```
初期の `main.tf` には Pub/Sub メイントピックが1つ書いてあるだけで、**Dead Letter Topic・Cloud Functions Gen2・API Gateway（OpenAPI 定義）・および「API Gateway 専用 Service Account だけに Cloud Functions 起動権限（`roles/run.invoker`）を付与する最小権限 IAM」** がまだありません。

---

## Step 2. 再利用可能な `gcp_work/modules/public_api/`（4ファイル）を完成させる

`variables.tf` と `openapi_spec.yaml.tftpl` はすでに雛形として配置されています。VS Code で中身を確認したうえで、**`gcp_work/modules/public_api/main.tf`** と **`outputs.tf`** を以下の内容で実装・保存しましょう！

### ① `gcp_work/modules/public_api/main.tf`
**ポイント**：環境名（`"dev"` 等）やプロジェクト名を一切ハードコードせず、すべて `var.env`・`var.project_id`・`var.sys_prefix` から組み立てます。また Cloud Functions Gen2 をインターネット全体（`allUsers`）へ直接公開せず、API Gateway の専用 SA だけに呼び出しを許可します！

```hcl
locals {
  module_labels = {
    tenant     = var.tenant
    system     = var.system_name
    sys_code   = var.sys_prefix
    env        = var.env
    managed_by = "terraform"
  }
}

# 1. Gale Pub/Sub Dead Letter Topic & メイン受付 Topic
resource "google_pubsub_topic" "public_api_dlq" {
  project = var.project_id
  name    = "gal-${var.env}-pubsub-publicapi-dlq"
  labels  = merge(local.module_labels, { system = "gale", sys_code = "gal" })
}

resource "google_pubsub_topic" "public_api_main" {
  project = var.project_id
  name    = "gal-${var.env}-pubsub-publicapi"
  labels  = merge(local.module_labels, { system = "gale", sys_code = "gal" })
}

resource "google_pubsub_subscription" "public_api_worker_sub" {
  project                    = var.project_id
  name                       = "gal-${var.env}-sub-publicapi"
  topic                      = google_pubsub_topic.public_api_main.id
  ack_deadline_seconds       = 60
  message_retention_duration = "604800s"
  labels                     = merge(local.module_labels, { system = "gale", sys_code = "gal" })

  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.public_api_dlq.id
    max_delivery_attempts = var.max_delivery_attempts
  }
}

# 2. Falcon Cloud Functions (Gen2) 実行用 Service Account & Pub/Sub Publish 最小権限
resource "google_service_account" "falcon_cf_sa" {
  project      = var.project_id
  account_id   = "flc-${var.env}-cf-pubapi-sa"
  display_name = "Falcon Public API Cloud Function SA (${var.env})"
}

resource "google_pubsub_topic_iam_member" "falcon_cf_publisher" {
  project = var.project_id
  topic   = google_pubsub_topic.public_api_main.name
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:${google_service_account.falcon_cf_sa.email}"
}

# 3. Cloud Functions (Gen2) レシーバ関数
resource "google_cloudfunctions2_function" "public_api_receiver" {
  project  = var.project_id
  name     = "flc-${var.env}-cf-publicapi"
  location = var.region
  labels   = merge(local.module_labels, { system = "falcon", sys_code = "flc" })

  build_config {
    runtime     = "python311"
    entry_point = "handle_public_api_request"
    source {
      storage_source {
        bucket = var.function_source_bucket
        object = var.function_source_object
      }
    }
  }

  service_config {
    max_instance_count    = var.max_function_instances
    min_instance_count    = var.min_function_instances
    available_memory      = "256M"
    timeout_seconds       = 30
    service_account_email = google_service_account.falcon_cf_sa.email
    ingress_settings      = "ALLOW_ALL"

    environment_variables = {
      STRATA_ENV        = var.env
      PUBSUB_TOPIC_NAME = google_pubsub_topic.public_api_main.name
    }

    secret_environment_variables {
      key        = "PUBLIC_API_HMAC_SECRET"
      project_id = var.project_id
      secret     = var.hmac_secret_id
      version    = "latest"
    }
  }
}

# 4. API Gateway & 専用呼び出し Service Account (allUsers 公開禁止・API GW からのみ起動許可！)
resource "google_service_account" "apigw_invoker_sa" {
  project      = var.project_id
  account_id   = "${var.sys_prefix}-${var.env}-apigw-sa"
  display_name = "Public API Gateway Invoker SA (${var.env})"
}

resource "google_cloud_run_service_iam_member" "allow_apigw_only" {
  project  = var.project_id
  location = var.region
  service  = google_cloudfunctions2_function.public_api_receiver.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.apigw_invoker_sa.email}"
}

resource "google_api_gateway_api" "public_api" {
  provider = google-beta
  project  = var.project_id
  api_id   = "${var.sys_prefix}-${var.env}-public-api"
  labels   = local.module_labels
}

resource "google_api_gateway_api_config" "public_api_cfg" {
  provider      = google-beta
  project       = var.project_id
  api           = google_api_gateway_api.public_api.api_id
  api_config_id = "${var.sys_prefix}-${var.env}-public-api-cfg"
  labels        = local.module_labels

  openapi_documents {
    document {
      path = "openapi.yaml"
      contents = base64encode(templatefile("${path.module}/openapi_spec.yaml.tftpl", {
        api_title        = "${var.sys_prefix}-${var.env}-public-api"
        backend_func_uri = google_cloudfunctions2_function.public_api_receiver.service_config[0].uri
        rate_limit_quota = var.rate_limit_per_minute
      }))
    }
  }

  gateway_config {
    backend_config {
      google_service_account = google_service_account.apigw_invoker_sa.email
    }
  }
}

resource "google_api_gateway_gateway" "public_api_gw" {
  provider   = google-beta
  project    = var.project_id
  region     = var.region
  gateway_id = "${var.sys_prefix}-${var.env}-apigw01"
  api_config = google_api_gateway_api_config.public_api_cfg.id
  labels     = local.module_labels
}
```

### ② `gcp_work/modules/public_api/outputs.tf`
```bash
cat << 'EOF' > gcp_work/modules/public_api/outputs.tf
output "gateway_default_hostname" {
  description = "デプロイされた Public API Gateway のホスト名"
  value       = google_api_gateway_gateway.public_api_gw.default_hostname
}

output "pubsub_topic_name" {
  description = "正規化イベントが格納される Gale Pub/Sub トピック名"
  value       = google_pubsub_topic.public_api_main.name
}

output "pubsub_dlq_topic_name" {
  description = "失敗メッセージを隔離する Dead Letter Topic 名"
  value       = google_pubsub_topic.public_api_dlq.name
}

output "receiver_function_name" {
  description = "Falcon レシーバ Cloud Functions Gen2 関数名"
  value       = google_cloudfunctions2_function.public_api_receiver.name
}
EOF
```

---

## Step 3. モジュール再利用性＆セキュリティリンターを通して PR マージ！

```bash
python3 05_playground/scripts/inspect_gcp_strata_hcl.py   --mode module   --dir gcp_work/modules/public_api
```

`✅ PASS`（ハードコード環境名ゼロ・`allUsers` 非公開・Secret Manager 参照・DLQ 完備・Outputs 完備）を確認したら、コミット＆プッシュして PR セルフマージを行います！

```bash
git status
git add gcp_work/modules/public_api/*
git commit -m "Course 3 Vol.3 第4コマ：GCP Public API (APIGW+Functions+PubSub+DLQ) 汎用モジュールを作成"
git push -u origin feature/c3vol3-public-api-module
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
