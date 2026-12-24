# 第4コマ：【依頼作業】遠隔監視（VeritasMedia アラートメール/S3取込）の案件専用キュー追加（約40分）

基盤技術チーム（`@platform-ops`）の日常運用で非常に多い定型依頼作業が、**「新規契約した遠隔監視顧客（MSPテナント）について、他社ノイズの巻き添えを受けないよう案件専用の S3 プレフィックスと専用 SQS キューを追加してほしい」** というオンボーディング対応です。

今回は社外MSP顧客 **`VeritasMedia`（テナント：`veritasmedia` / 3文字コード：`vrt`）** からの依頼チケットに対応します！既存の共通キューを壊さず、`incoming/vrt/` 宛てのメール保管イベントだけを専用キュー `gal-${var.env}-sqs-vrt` ➔ `Falcon` Lambda へルーティングする設定を分割ファイルで追加しましょう。

---

## Step 1. 作業ブランチを切り、依頼要件を確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol1-onboard-veritasmedia
```

### 依頼チケット要件（`VeritasMedia` 遠隔メール監視オンボーディング）
1. **S3 プレフィックス**：既存の `aws_s3_bucket.gale_raw` バケット内の **`incoming/vrt/`**（拡張子 `.eml`）
2. **専用 SQS キュー**：`gal-${var.env}-sqs-vrt`（`tenant = "veritasmedia"` タグ付与、`visibility_timeout_seconds = 180`、既存の `aws_sqs_queue.gale_dlq` への `redrive_policy` 設定）
3. **S3 イベント通知 & SQS アクセスポリシー**：S3 バケットから `gal-${var.env}-sqs-vrt` への `sqs:SendMessage` を許可し、`incoming/vrt/` 配下の `s3:ObjectCreated:*` を専用キューへ通知する。
4. **`Falcon` Lambda 連携**：`VeritasMedia` 専用キューに対する `sqs:ReceiveMessage` 等の IAM 権限追加と、`aws_lambda_event_source_mapping` の追加。

---

## Step 2. 案件別分割ファイル `aws_work/remote_tenant_vrt.tf` を新規作成する

既存ファイルを直接大きく書き換えるとコンフリクトの原因になるため、テナント別ファイル **`aws_work/remote_tenant_vrt.tf`** として切り出して実装します！

```bash
cat << 'EOF' > aws_work/remote_tenant_vrt.tf
# MSP契約顧客 VeritasMedia (vrt) 専用 遠隔メール監視キュー ＆ S3プレフィックス連携

resource "aws_sqs_queue" "gale_tenant_vrt" {
  name                       = "gal-${var.env}-sqs-vrt"
  visibility_timeout_seconds = 180
  message_retention_seconds  = 345600

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.gale_dlq.arn
    maxReceiveCount     = 3
  })

  tags = {
    Name       = "gal-${var.env}-sqs-vrt"
    tenant     = "veritasmedia"
    system     = "gale"
    sys_code   = "gal"
    env        = var.env
    managed_by = "terraform"
  }
}

# S3 バケット (gale_raw) から VeritasMedia 専用 SQS へのイベント投入のみを許可する Queue Policy
resource "aws_sqs_queue_policy" "gale_tenant_vrt_s3_allow" {
  queue_url = aws_sqs_queue.gale_tenant_vrt.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "AllowGaleS3EventNotificationForVrt"
      Effect    = "Allow"
      Principal = { Service = "s3.amazonaws.com" }
      Action    = "sqs:SendMessage"
      Resource  = aws_sqs_queue.gale_tenant_vrt.arn
      Condition = {
        ArnEquals = {
          "aws:SourceArn" = aws_s3_bucket.gale_raw.arn
        }
      }
    }]
  })
}

# incoming/vrt/*.eml に届いた障害メール原本のみを専用 SQS キューへ振り分ける
resource "aws_s3_bucket_notification" "gale_raw_notifications" {
  bucket = aws_s3_bucket.gale_raw.id

  queue {
    id            = "vrt-remote-mail-routing"
    queue_arn     = aws_sqs_queue.gale_tenant_vrt.arn
    events        = ["s3:ObjectCreated:*"]
    filter_prefix = "incoming/vrt/"
    filter_suffix = ".eml"
  }

  depends_on = [aws_sqs_queue_policy.gale_tenant_vrt_s3_allow]
}

# Falcon Lambda ロールへ VeritasMedia 専用キューの読み取り最小権限を追加付与
resource "aws_iam_role_policy" "falcon_consume_vrt" {
  name = "flc-${var.env}-consume-vrt-policy"
  role = aws_iam_role.falcon_lambda_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid    = "ConsumeVeritasMediaQueue"
      Effect = "Allow"
      Action = [
        "sqs:ReceiveMessage",
        "sqs:DeleteMessage",
        "sqs:GetQueueAttributes"
      ]
      Resource = [aws_sqs_queue.gale_tenant_vrt.arn]
    }]
  })
}

resource "aws_lambda_event_source_mapping" "vrt_queue_to_falcon" {
  event_source_arn = aws_sqs_queue.gale_tenant_vrt.arn
  function_name    = aws_lambda_function.falcon_ingest.arn
  batch_size       = 5
}
EOF
```

---

## Step 3. テナント分離ルーティング検査と `VeritasMedia` 障害メール疎通テストを実行する！

```bash
set -a && source .env && set +a

python3 05_playground/scripts/inspect_aws_terraform.py   --mode tenant-vrt   --dir aws_work

# incoming/vrt/alert_001.eml に届いた VeritasMedia の障害メールが専用キュー経由で Mesa へ届くことを検証！
python3 05_playground/scripts/simulate_gale_falcon_pipeline.py   --lambda-file lambda_work/falcon_ingest.py   --tf-dir aws_work   --test-tenant vrt
```

`incoming/vrt/` ➔ `gal-dev-sqs-vrt` ➔ `Falcon` ➔ `Mesa`（`tenant: "veritasmedia"`, `api_type: "remote_mail"`）の専用経路開通が確認できました！

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add aws_work/remote_tenant_vrt.tf
git commit -m "Course 3 Vol.1 第4コマ：VeritasMedia(vrt) 遠隔メール監視の案件専用SQSとS3振り分けを追加"
git push -u origin feature/c3vol1-onboard-veritasmedia
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
