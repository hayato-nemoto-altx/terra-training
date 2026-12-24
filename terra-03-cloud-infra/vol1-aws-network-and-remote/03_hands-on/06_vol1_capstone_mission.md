# 第6コマ：Vol.1 総仕上げ演習（新規MSP顧客 AtlasCargo 向け遠隔監視パイプライン一式のIaC実装）（約45分）

Course 3 / Vol.1 の集大成となる総仕上げミッションです！

社外MSP契約顧客（国際物流システム）**`AtlasCargo`（テナント：`atlascargo` / 3文字コード：`atc`）** の全国冷凍倉庫センサー網から届く遠隔監視 JSON イベント（`incoming/atc/*.json`）を、既存テナント（`VeritasMedia`）と完全にキュー分離したうえで **`Gale` ➔ `Falcon` ➔ `Mesa`** へ安全に取り込む IaC 拡張と、`Falcon` Lambda のマルチフォーマット対応確認・設計レポート作成を完遂しましょう！

---

## ミッション要件の確認

VS Code で以下の2ファイルを開いて仕様を確認してください。
1. **総仕上げ演習 要件定義書**：`05_playground/missions/vol1_capstone/mission_brief.md`
2. **設計・検証サマリーレポート雛形**：`05_playground/missions/vol1_capstone/report_template.md`

---

## Step 1. 作業ブランチを切り、レポート雛形を準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol1-capstone-atlascargo

mkdir -p aws_work lambda_work reports
cp 05_playground/missions/vol1_capstone/report_template.md reports/vol1_capstone_report.md
```

---

## Step 2. 3つの成果物を完成させる

`mission_brief.md` の仕様に沿って、以下の実装と確認を行います。

### ① `AtlasCargo`（`atc`）専用 SQS キュー＆S3プレフィックス振り分け：`aws_work/remote_tenant_atc.tf`
* **専用 SQS キュー**：`aws_sqs_queue "gale_tenant_atc"`（名前：`gal-${var.env}-sqs-atc`、`visibility_timeout_seconds = 180`、`aws_sqs_queue.gale_dlq.arn` への `redrive_policy` `maxReceiveCount = 3`、必須5共通タグ `tenant = "atlascargo"`, `system = "gale"`, `sys_code = "gal"`, `env = var.env`, `managed_by = "terraform"`）。
* **S3 ➔ SQS Queue Policy**：`aws_s3_bucket.gale_raw.arn` からの `sqs:SendMessage` のみ許可。
* **S3 Bucket Notification の統合**：⚠️ **AWS S3 の重要仕様** として、1つの S3 バケットに対して `aws_s3_bucket_notification` リソースは **1つだけ** 定義する必要があります（2つ別々に作ると後から apply した方が前の通知設定を上書き消去してしまいます！）。
  - 第4コマで作った `aws_work/remote_tenant_vrt.tf` 内の `aws_s3_bucket_notification "gale_raw_notifications"` に **`incoming/vrt/`（`.eml`）と `incoming/atc/`（`.json`）の2つの `queue { ... }` ブロックを並べて統合** してください（または `s3_notifications.tf` に集約してもOKです）。
* **IAM 最小権限 ＆ Event Source Mapping**：`Falcon` Lambda ロールに `aws_sqs_queue.gale_tenant_atc.arn` のコンシューム権限を追加し、`aws_lambda_event_source_mapping` を定義します。

### ② `Falcon` 取込リレー関数：`lambda_work/falcon_ingest.py`
* `.eml` 形式（`VeritasMedia`）と `.json` 形式（`AtlasCargo` 倉庫センサー生データ）の両方を正規化し、もし `api_type` が未指定でも `"remote_mail"` を補完して `X-Terra-Signature` 署名付きで `Mesa` 取込APへ送信できることを確認します（同梱コードは両方に対応済みですが、処理ロジックを一読してレポートに仕組みを記載してください）。

### ③ 設計・検証サマリーレポート：`reports/vol1_capstone_report.md`
* テンプレート内の `TODO:` をすべて自分の言葉で記入します（SG 参照チェーンの利点、S3 Bucket Notification を1リソースに集約する理由、DLQ と `visibility_timeout` 設計、VPC Peering 双方向ルートの要点）。

---

## Step 3. 総仕上げ一括セルフチェッカー（HCL 全層監査 ＋ マルチテナント実動テスト）を実行する！

```bash
set -a && source .env && set +a

python3 05_playground/scripts/inspect_aws_terraform.py   --mode capstone   --dir aws_work   --guard-config configs/raven_callback_guard.json   --lambda-file lambda_work/falcon_ingest.py   --report reports/vol1_capstone_report.md
```

**`🎉 Course 3 / Vol.1 総仕上げ演習の全検査項目をクリアしました！`** と表示されるまでブラッシュアップしましょう！

---

## Step 4. LocalStack コンテナ停止（起動していた方のみ）と PR セルフマージで完走！

LocalStack を起動していた方は `docker compose -f 05_playground/docker-compose.localstack.yml down` で片付けておきます。
`git status` で `.env` や `tmp_out/` が含まれていないことを確認し、コミット＆プッシュして PR セルフマージを行いましょう。

```bash
git status
git add aws_work/*.tf         configs/raven_callback_guard.json         lambda_work/falcon_ingest.py         reports/vol1_capstone_report.md
git commit -m "Course 3 Vol.1 総仕上げ：AtlasCargo 遠隔監視パイプライン追加と AWS 全体IaC監査を完了"
git push -u origin feature/c3vol1-capstone-atlascargo
```

GitHub 上で Pull Request を作成し、`Files changed` をセルフレビューして `main` へマージ（その後 `git checkout main && git pull origin main`）してください。

**Course 3 / Vol.1（AWS基盤構築 ＆ 遠隔監視パイプライン編）完走おめでとうございます！**
次の **Vol.2（`vol2-aurora-upgrade-and-replay`）** では、この基盤上で稼働する2層DB **`Caldera`（Aurora MySQL 想定）のメジャーバージョンアップ事前検証**、**DBメンテナンス中のアラート退避**、**S3保存アラート情報への `api_type` 追加機能改修**、および **メンテ明けの `Mesa` 取込AP（`asg-eap`）への無欠損一括再連携** に挑みます！
