# 05_playground（Course 3 / Vol.1 ハンズオン資材一式）

このフォルダには、Course 3 / Vol.1（第1コマ〜第6コマ）で使用する LocalStack コンテナ定義、AWS Terraform スターターコード、`Falcon`（`flc`）Lambda 関数コード、遠隔監視テストイベント、および Python 3 標準ライブラリのみで動作する HCL アーキテクチャ監査リンター＆イベント駆動パイプラインシミュレータが格納されています。

## 収録資材一覧

- `.env.example`：`.env` にコピーして使用するローカル検証用環境変数（LocalStack ダミー認証・`TF_VAR_caldera_db_password`・`TF_VAR_canyon_webhook_token`）
- `docker-compose.localstack.yml`：Docker 利用可能環境向けの LocalStack Community Edition（`:4566`）起動定義
- `terraform_aws/`
  - `versions.tf`, `providers.tf`, `variables.tf`：実 AWS への誤送信を防ぐ LocalStack エンドポイント設定済みプロバイダと共通変数定義
  - `network.tf`：第1コマ改修用（Private App/DB サブネットと Private Route Table が未実装の初期ネットワーク定義）
  - `security_compute_starter.tf`：第2コマ改修用（`22`/`3306` フルオープン・公開 RDS・パスワード直書きの脆弱スターター）
  - `gale_falcon_starter.tf`：第3コマ改修用（DLQ 欠落・`visibility_timeout` 不足・IAM `*` ワイルドカードの初期サーバーレス定義）
  - `peering_raven_starter.tf`：第5コマ改修用（CIDR 重複・復路ルート欠落の初期 VPC Peering 定義）
- `lambda_src/`
  - `falcon_ingest.py`：`Gale`（S3/SQS）から届く障害メール（`.eml`）およびセンサー JSON を正規化し、`X-Terra-Signature` 署名付きで `Mesa` 取込APへ転送する `Falcon` Lambda 実装
  - `falcon_dummy_pkg.txt`：オフライン HCL 参照用のダミーパッケージファイル
- `sample_events/`
  - `veritasmedia_alert_mail.eml`：`VeritasMedia`（`vrt`）から届く遠隔監視アラートメール原本
  - `malformed_corrupt_mail.eml`：パース失敗 ➔ 3回リトライ ➔ `gal-*-sqs-dlq01` 自動隔離を検証するための破損メール
  - `atlascargo_freezer_alert.json`：第6コマ総仕上げで検証する `AtlasCargo`（`atc`）冷凍倉庫センサー JSON イベント
- `scripts/`（すべて Python 3 標準ライブラリのみで動作・外部 `pip install` 不要）
  - `inspect_aws_terraform.py`：全6コマ対応の AWS Terraform トポロジ・SG参照チェーン・DLQ・S3単一Notification・VPC Peering双方向ルート・IAM最小権限リンター
  - `simulate_gale_falcon_pipeline.py`：Docker / LocalStack なしでも `S3 プレフィックス振り分け ➔ 案件専用 SQS (+DLQ 隔離) ➔ Falcon Lambda ➔ Canyon/Mesa 署名検問` を実動テストできるシミュレータ
- `missions/vol1_capstone/`
  - `mission_brief.md`, `report_template.md`：第6コマの `AtlasCargo`（`atc`）遠隔監視オンボーディング要件定義書とレポート雛形
