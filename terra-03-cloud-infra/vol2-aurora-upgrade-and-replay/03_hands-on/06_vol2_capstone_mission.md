# 第6コマ：Vol.2 総仕上げ演習（DBアップグレード事前検証レポート＆無欠損再連携テストPR完結）（約45分）

Course 3 / Vol.2 の集大成となる総仕上げミッションです！

第1〜5コマで実装・検証してきた **`Caldera` Aurora MySQL 8.0 アップグレード互換性対策・HA フェイルオーバー設定・S3 退避＆`api_type` 機能改修・`Falcon` 再連携ハンドラ** に加え、この **メンテ再連携パイプライン自身（退避用 S3 バケット・再連携 SQS＋DLQ・`Falcon` Replay Lambda）を構築する AWS Terraform コード（`terraform_replay/maint_replay.tf`）** と **アップグレード＆再連携検証レポート** を仕上げ、一括セルフチェッカーを通して Pull Request を完結させましょう！

---

## ミッション要件の確認

VS Code で以下の2ファイルを開いて仕様を確認してください。
1. **総仕上げ演習 要件定義書**：`05_playground/missions/vol2_capstone/mission_brief.md`
2. **DBアップグレード事前検証＆無欠損再連携レポート雛形**：`05_playground/missions/vol2_capstone/report_template.md`

---

## Step 1. 作業ブランチを切り、Terraform 作業フォルダとレポート雛形を準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol2-capstone-aurora-replay

mkdir -p terraform_replay reports
cp 05_playground/terraform_replay_starter/*.tf terraform_replay/
cp 05_playground/missions/vol2_capstone/report_template.md reports/vol2_capstone_report.md
```

---

## Step 2. メンテ退避・再連携インフラの Terraform 定義（`terraform_replay/maint_replay.tf`）を実装する

`mission_brief.md` の要件に沿って、`terraform_replay/maint_replay.tf` を作成します。

```bash
cat << 'EOF' > terraform_replay/maint_replay.tf
locals {
  replay_common_tags = {
    tenant     = "platform"
    env        = var.env
    managed_by = "terraform"
  }
}

# 1. Gale DBメンテナンス退避専用 S3 バケット (パブリックアクセス完全遮断 + 暗号化)
resource "aws_s3_bucket" "gale_maint_park" {
  bucket = "gal-${var.env}-s3-maint-park"

  tags = merge(local.replay_common_tags, {
    Name     = "gal-${var.env}-s3-maint-park"
    system   = "gale"
    sys_code = "gal"
  })
}

resource "aws_s3_bucket_public_access_block" "gale_maint_park_pab" {
  bucket                  = aws_s3_bucket.gale_maint_park.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# 2. Gale 再連携用 Dead Letter Queue & メイン SQS キュー (visibility_timeout >= 180s)
resource "aws_sqs_queue" "gale_replay_dlq" {
  name                      = "gal-${var.env}-sqs-maint-replay-dlq"
  message_retention_seconds = 1209600

  tags = merge(local.replay_common_tags, {
    Name     = "gal-${var.env}-sqs-maint-replay-dlq"
    system   = "gale"
    sys_code = "gal"
  })
}

resource "aws_sqs_queue" "gale_maint_replay" {
  name                       = "gal-${var.env}-sqs-maint-replay"
  visibility_timeout_seconds = 180
  message_retention_seconds  = 345600

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.gale_replay_dlq.arn
    maxReceiveCount     = 3
  })

  tags = merge(local.replay_common_tags, {
    Name     = "gal-${var.env}-sqs-maint-replay"
    system   = "gale"
    sys_code = "gal"
  })
}

# 3. Falcon Replay Lambda 用 最小権限 IAM Role & Policy (ワイルドカード '*' 禁止)
resource "aws_iam_role" "falcon_replay_role" {
  name = "flc-${var.env}-iam-replay-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })

  tags = merge(local.replay_common_tags, {
    Name     = "flc-${var.env}-iam-replay-role"
    system   = "falcon"
    sys_code = "flc"
  })
}

resource "aws_iam_role_policy" "falcon_replay_least_priv" {
  name = "flc-${var.env}-replay-policy"
  role = aws_iam_role.falcon_replay_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ReadParkedAlertsFromS3"
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:ListBucket"]
        Resource = [aws_s3_bucket.gale_maint_park.arn, "${aws_s3_bucket.gale_maint_park.arn}/*"]
      },
      {
        Sid      = "ConsumeReplayQueueOnly"
        Effect   = "Allow"
        Action   = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"]
        Resource = [aws_sqs_queue.gale_maint_replay.arn]
      }
    ]
  })
}

# 4. Falcon Replay Lambda 関数 (同時実行数 reserved_concurrent_executions で復帰直後の asg-eap / DB 過負荷を防止！)
resource "aws_lambda_function" "falcon_maint_replay" {
  function_name                  = "flc-${var.env}-lambda-maint-replay"
  role                           = aws_iam_role.falcon_replay_role.arn
  runtime                        = "python3.11"
  handler                        = "replay_handler.lambda_handler"
  filename                       = "${path.module}/../05_playground/falcon_replay/replay_dummy_pkg.txt"
  timeout                        = 30
  memory_size                    = 256
  reserved_concurrent_executions = 5

  environment {
    variables = {
      MESA_ASG_EAP_URL   = var.mesa_asg_eap_url
      FALCON_HMAC_SECRET = var.canyon_webhook_token
    }
  }

  tags = merge(local.replay_common_tags, {
    Name     = "flc-${var.env}-lambda-maint-replay"
    system   = "falcon"
    sys_code = "flc"
  })
}

resource "aws_lambda_event_source_mapping" "replay_sqs_to_falcon" {
  event_source_arn = aws_sqs_queue.gale_maint_replay.arn
  function_name    = aws_lambda_function.falcon_maint_replay.arn
  batch_size       = 10
}
EOF
```
（※注目ポイント：Lambda に `reserved_concurrent_executions = 5` を設定することで、何万件の退避アラートが溜まっていても復帰直後の `Mesa` `asg-eap` と新 `Caldera` DB をスパイク負荷で潰さない流量制御が効きます！）

---

## Step 3. レポートを完成させ、全6コマ統合セルフチェッカーを実行する！

VS Code で `reports/vol2_capstone_report.md` を開き、すべての `TODO:` 欄を自分の言葉で記入して保存します。
準備ができたら、以下の総仕上げ一括検査スクリプトを実行しましょう！

```bash
python3 05_playground/scripts/inspect_c3vol2_submission.py   --params db_work/caldera_aurora80_params.json   --sql db_work/caldera_v80_queries.sql   --failover db_work/caldera_failover_config.json   --suppression db_work/maint_suppression_window.json   --eap-handler mesa_park_work/eap_park_handler.py   --normalizer falcon_work/s3_alert_normalizer.py   --replay-handler falcon_work/replay_handler.py   --tf-dir terraform_replay   --report reports/vol2_capstone_report.md
```

**`🎉 Course 3 / Vol.2 総仕上げ演習の全検査項目をクリアしました！`** と表示されれば完全合格です！

---

## Step 4. PR セルフレビュー＆セルフマージで Vol.2 を完走する！

```bash
git status
git add db_work/*         mesa_park_work/*.py         falcon_work/*.py         terraform_replay/*.tf         reports/vol2_capstone_report.md
git commit -m "Course 3 Vol.2 総仕上げ：Aurora 8.0事前検証・api_type改修・メンテ明け無欠損再連携パイプラインを完成"
git push -u origin feature/c3vol2-capstone-aurora-replay
```

GitHub 上で Pull Request を作成し、`Files changed` タブで `.env` や `tmp_out/` が含まれていないことをセルフレビューして `main` へマージ（その後 `git checkout main && git pull origin main`）してください。

**Course 3 / Vol.2（Auroraバージョンアップ検証 ＆ メンテ再連携・機能改修編）完走おめでとうございます！**
次はいよいよ Course 3 の最終巻となる **Vol.3（`vol3-gcp-and-strata-repro`：Google Cloud サーバー／サーバーレス／GKE 構築 ＆ 次世代基盤 `Strata` Dev 環境への Public API 再現）** へ進みましょう！
