# 第3コマ：S3・SQS（＋DLQ）・Falcon Lambda の Terraform 構築とイベント疎通確認（約40分）

第3コマでは、遠隔監視メールや JSON を非同期で受け止める **`Gale`（`gal`：S3 バケット ＋ SQS キュー ＋ Dead Letter Queue）** と、イベントを共通 JSON（`api_type: "remote_mail"`）へ正規化して `Mesa` 取込APへ転送する **`Falcon`（`flc`：Lambda 関数）** のサーバーレスパイプラインを構築し、ローカルパイプラインシミュレータで実動疎通＆DLQ 隔離動作を検証します！

---

## Step 1. 作業ブランチを切り、サーバーレススターターと `Falcon` Lambda コードを配置する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol1-gale-falcon-pipeline

mkdir -p aws_work lambda_work
cp 05_playground/terraform_aws/gale_falcon_starter.tf aws_work/serverless_gale_falcon.tf
cp 05_playground/lambda_src/falcon_ingest.py lambda_work/falcon_ingest.py
```

まずはコピー直後の `serverless_gale_falcon.tf` をリンターにかけて問題点を確認しましょう。

```bash
python3 05_playground/scripts/inspect_aws_terraform.py   --mode serverless   --dir aws_work
```
スターターには **① DLQ（`redrive_policy`）が未設定、② SQS の `visibility_timeout_seconds` が 10秒（Lambda 30秒より短い！）、③ IAM ポリシーが `"Action": "*"`（過剰権限ワイルドカード）** という3つの欠陥があります。

---

## Step 2. パブリックブロック付き S3・DLQ 付き SQS・最小権限 IAM・`Falcon` Lambda を実装する

VS Code で `aws_work/serverless_gale_falcon.tf` を開き、以下の堅牢な構成に書き換えて保存します。

```hcl
# 1. Gale 遠隔監視原本保管 S3 バケット (パブリックアクセス完全遮断 + SSE暗号化)
resource "aws_s3_bucket" "gale_raw" {
  bucket = "gal-${var.env}-s3-raw-events"

  tags = merge(local.core_tags, {
    Name     = "gal-${var.env}-s3-raw-events"
    system   = "gale"
    sys_code = "gal"
  })
}

resource "aws_s3_bucket_public_access_block" "gale_raw_pab" {
  bucket                  = aws_s3_bucket.gale_raw.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "gale_raw_sse" {
  bucket = aws_s3_bucket.gale_raw.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# 2. Gale 共通 Dead Letter Queue (DLQ: パース失敗メッセージを最大14日間保全)
resource "aws_sqs_queue" "gale_dlq" {
  name                      = "gal-${var.env}-sqs-dlq01"
  message_retention_seconds = 1209600

  tags = merge(local.core_tags, {
    Name     = "gal-${var.env}-sqs-dlq01"
    system   = "gale"
    sys_code = "gal"
  })
}

# 3. Gale デフォルト遠隔監視 SQS キュー (Lambda timeout 30s の6倍 = 180s + maxReceiveCount=3 で DLQ 退避)
resource "aws_sqs_queue" "gale_remote_shared" {
  name                       = "gal-${var.env}-sqs-remote-shared"
  visibility_timeout_seconds = 180
  message_retention_seconds  = 345600

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.gale_dlq.arn
    maxReceiveCount     = 3
  })

  tags = merge(local.core_tags, {
    Name     = "gal-${var.env}-sqs-remote-shared"
    system   = "gale"
    sys_code = "gal"
  })
}

# 4. Falcon Lambda 用 最小権限 IAM Role & Policy (ワイルドカード '*' 禁止！)
resource "aws_iam_role" "falcon_lambda_role" {
  name = "flc-${var.env}-iam-role01"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })

  tags = merge(local.core_tags, {
    Name     = "flc-${var.env}-iam-role01"
    system   = "falcon"
    sys_code = "flc"
  })
}

resource "aws_iam_role_policy" "falcon_least_privilege" {
  name = "flc-${var.env}-least-priv-policy"
  role = aws_iam_role.falcon_lambda_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ReadRawAlertObjectsOnly"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = ["${aws_s3_bucket.gale_raw.arn}/*"]
      },
      {
        Sid    = "ConsumeGaleQueuesOnly"
        Effect = "Allow"
        Action = [
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes"
        ]
        Resource = [
          aws_sqs_queue.gale_remote_shared.arn
        ]
      }
    ]
  })
}

# 5. Falcon 高速取込リレー Lambda 関数 & SQS イベントソースマッピング
resource "aws_lambda_function" "falcon_ingest" {
  function_name = "flc-${var.env}-lambda-ingest"
  role          = aws_iam_role.falcon_lambda_role.arn
  runtime       = "python3.11"
  handler       = "falcon_ingest.lambda_handler"
  filename      = "${path.module}/../05_playground/lambda_src/falcon_dummy_pkg.txt"
  timeout       = 30
  memory_size   = 256

  environment {
    variables = {
      MESA_INGEST_URL     = "http://msa-${var.env}-eap01.internal:8081/ingest"
      FALCON_HMAC_SECRET  = var.canyon_webhook_token
      DEFAULT_API_TYPE    = "remote_mail"
    }
  }

  tags = merge(local.core_tags, {
    Name     = "flc-${var.env}-lambda-ingest"
    system   = "falcon"
    sys_code = "flc"
  })
}

resource "aws_lambda_event_source_mapping" "gale_shared_to_falcon" {
  event_source_arn = aws_sqs_queue.gale_remote_shared.arn
  function_name    = aws_lambda_function.falcon_ingest.arn
  batch_size       = 5
}
```

---

## Step 3. HCL 検査と `S3 ➔ SQS (+DLQ) ➔ Falcon ➔ Mesa` 実動シミュレーションを実行する！

まず Terraform 静的検査を実行し、続けて `lambda_work/falcon_ingest.py` を使ったイベント駆動パイプライン実動テストを走らせます！

```bash
set -a && source .env && set +a

python3 05_playground/scripts/inspect_aws_terraform.py   --mode serverless   --dir aws_work

# 正常な障害メール (.eml) は Mesa に届き、破損メールは3回リトライ後に DLQ へ退避されることを実動確認！
python3 05_playground/scripts/simulate_gale_falcon_pipeline.py   --lambda-file lambda_work/falcon_ingest.py   --tf-dir aws_work
```

* 正常メール：`api_type: "remote_mail"`・`User-Agent: Terra-Falcon-Relay/1.0`・`X-Terra-Signature` 付きで `Mesa` 受口に `202 Accepted`！
* 破損メール：3回失敗後に `gal-dev-sqs-dlq01` へ安全隔離（メッセージ消失ゼロ）！

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add aws_work/serverless_gale_falcon.tf lambda_work/falcon_ingest.py
git commit -m "Course 3 Vol.1 第3コマ：Gale(S3/SQS+DLQ) と Falcon(Lambda) 遠隔監視パイプラインを構築"
git push -u origin feature/c3vol1-gale-falcon-pipeline
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
