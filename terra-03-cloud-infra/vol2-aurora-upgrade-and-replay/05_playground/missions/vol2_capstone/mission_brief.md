# Course 3 / Vol.2 総仕上げ演習：Caldera Aurora MySQL 8.0 アップグレード事前検証と無欠損メンテ再連携パイプライン完成

## ミッション背景
統合監視基盤 `Mesa` のバックエンド2層DB **`Caldera`（Aurora MySQL）** を本番環境で MySQL 8.0（Aurora MySQL 3）へアップグレードする変更リリースを実施します。
第1〜5コマで整備した DB パラメータ・互換 SQL・フェイルオーバー設定・S3 退避ハンドラ（`api_type` 自動付与対応）・後方互換ノーマライザ・`Falcon` 再連携ハンドラに加え、**再連携サーバーレス基盤（`Gale` 退避S3・再連携SQS＋DLQ・`Falcon` Replay Lambda）の Terraform コード一式** と **本番変更事前検証レポート** を完成させて Pull Request をマージしてください。

---

## 作成・提出する成果物一覧

1. **Aurora MySQL 8.0 事前互換性対策（第1・2コマ成果物）**
   - `db_work/caldera_aurora80_params.json`（`aurora-mysql8.0` ファミリー・廃止パラメータ除去・`utf8mb4`）
   - `db_work/caldera_v80_queries.sql`（新予約語衝突解消・`GROUP BY` 暗黙ソート廃止対応）
   - `db_work/caldera_failover_config.json`（Cluster Writer Endpoint・短 DNS TTL・旧ノード Read-Only 保護）
2. **DBメンテ静観・S3退避・`api_type` 機能改修・再連携コード（第3・4・5コマ成果物）**
   - `db_work/maint_suppression_window.json`（`Caldera` DB自己監視のみスコープ限定静観・テナント受付継続）
   - `mesa_park_work/eap_park_handler.py`（`DB_MAINT_MODE` 時の S3 退避・`User-Agent` からの `api_type` 記録・`event_id` 重複排除）
   - `falcon_work/s3_alert_normalizer.py`（旧形式 S3 イベントに対する `api_type` 後方互換推論補完）
   - `falcon_work/replay_handler.py`（`Terra-Falcon-Relay/1.0` ＆ `X-Terra-Signature` 付き `Mesa` `asg-eap` 再連携）
3. **メンテ再連携パイプラインの Terraform コード：`terraform_replay/maint_replay.tf`（第6コマ新規作成）**
   - `aws_s3_bucket "gale_maint_park"` ＋ `aws_s3_bucket_public_access_block`
   - `aws_sqs_queue "gale_replay_dlq"` ＋ `aws_sqs_queue "gale_maint_replay"`（`visibility_timeout_seconds >= 180`、`redrive_policy` 設定）
   - 最小権限 IAM Role / Policy（ワイルドカード `"*"` 禁止）
   - `aws_lambda_function "falcon_maint_replay"`（復帰直後の DB スパイクを防ぐ `reserved_concurrent_executions` 指定、秘密鍵は `var.canyon_webhook_token` 参照）＋ `aws_lambda_event_source_mapping`
4. **事前検証＆無欠損再連携サマリーレポート：`reports/vol2_capstone_report.md`**
   - `report_template.md` をコピーし、すべての `TODO:` を自分の言葉で埋めること。
