# Course 3 / Vol.1 総仕上げ演習：新規MSP顧客 AtlasCargo 向け遠隔監視パイプライン一式の IaC 実装

## ミッション背景
社外MSP契約顧客 **`AtlasCargo`（テナント：`atlascargo` / 3文字コード：`atc`）** の全国冷凍倉庫ゲートウェイから、S3 バケット（`aws_s3_bucket.gale_raw`）の `incoming/atc/*.json` プレフィックスへ遠隔監視アラート JSON が送信されることになりました。

第1〜5コマで構築した `aws_work/` の AWS 基盤（マルチAZ 3層 VPC・SG参照チェーン・`Gale` S3/DLQ・`VeritasMedia` 専用キュー・`Raven` VPC Peering 分離）を維持したまま、**`AtlasCargo` 専用の SQS キューと S3 プレフィックス振り分けを追加** し、マルチテナント疎通と設計レポートを揃えて Pull Request を完結させてください。

---

## 作成・提出する成果物と必須仕様

### 成果物①：`aws_work/` の AWS Terraform コード一式（`remote_tenant_atc.tf` 追加＋S3通知統合）
1. **`aws_work/remote_tenant_atc.tf` の作成**：
   - `aws_sqs_queue "gale_tenant_atc"`：名前 `gal-${var.env}-sqs-atc`、`visibility_timeout_seconds = 180`、共通 DLQ（`aws_sqs_queue.gale_dlq.arn`）への `redrive_policy`（`maxReceiveCount = 3`）、および必須5共通タグ（`tenant = "atlascargo"`, `system = "gale"`, `sys_code = "gal"`, `env = var.env`, `managed_by = "terraform"`）を設定すること。
   - `aws_sqs_queue_policy`：`aws_s3_bucket.gale_raw.arn` からの `sqs:SendMessage` を許可すること。
   - `aws_iam_role_policy` ＆ `aws_lambda_event_source_mapping`：`Falcon` Lambda が `gale_tenant_atc` キューをコンシュームする最小権限（ワイルドカード `*` 禁止）とトリガーマッピングを追加すること。
2. **S3 イベント通知（`aws_s3_bucket_notification`）の単一リソース統合（重要！）**：
   - AWS の仕様上、1つの S3 バケットに対して `aws_s3_bucket_notification` リソースを複数個に分けて書くと設定が上書き競合します。**`aws_work/` 全体で `aws_s3_bucket_notification` は1リソースのみ** とし、その中に `incoming/vrt/`（`.eml` ➔ `gale_tenant_vrt`）と `incoming/atc/`（`.json` ➔ `gale_tenant_atc`）の **2つの `queue { ... }` ブロック** を並べて定義すること。

### 成果物②：`Falcon` 取込リレー関数＆コールバック検問定義
- `lambda_work/falcon_ingest.py`（`.eml` と `.json` の双方を正規化し `X-Terra-Signature` 付きで `Mesa` へ転送）
- `configs/raven_callback_guard.json`（第5コマで作成した `Raven` コールバック署名検問定義）

### 成果物③：設計・検証サマリーレポート
- **ファイルパス**：`reports/vol1_capstone_report.md`（`report_template.md` をコピーして記入）
- **必須仕様**：テンプレート内の `TODO:` をすべて自分の言葉で記入し、全3セクションを完成させること。
