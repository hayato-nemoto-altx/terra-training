# 05_playground（Course 4 / Vol.2 ハンズオン資材一式）

このフォルダには、Course 4 / Vol.2（第1コマ〜第4コマ）で使用する Datadog Snowflake `custom_queries` スターター、Terraform スターター、3層パイプライン波及障害ダンプ、本番リリース手順書（Runbook）雛形、および Python 3 標準ライブラリのみで動作する実クエリ変換・HCL検査・総合採点スクリプト一式が格納されています。

## 収録資材一覧

- `.env.example`：`.env` にコピーして使用するローカル検証用環境変数テンプレート
- `datadog_conf/`
  - `snowflake_custom_queries_starter.yaml`：第1コマ改修用（パスワード直書き・15秒間隔ポーリング・高カーディナリティ `order_id` タグ・列順ズレを含む初期設定）
- `terraform_starter/`
  - `versions.tf`, `variables.tf`, `monitors_orca.tf`：第2コマ改修用（15分収集間隔に対して短すぎる `last_5m` 評価ウィンドウになっている初期 HCL）
- `incident_cascade/`
  - `snowflake_mart_status.json`, `otter_s3_output.jsonl`, `airflow_scheduler_host.log`：第3コマで上流〜下流の波及障害を切り分けるための3層ログ・メタデータスナップショット
- `scripts/`（すべて Python 3 標準ライブラリのみで動作・外部 `pip install` 不要）
  - `_yaml_and_dwh_sim.py`：複数行 `query: |` 対応の純粋 Python YAML パーサと、倉庫別在庫（`DIM_INVENTORY`）を含む擬似 Snowflake SQL 実行エンジン
  - `validate_custom_queries.py`：`snowflake_conf.yaml` の認証・収集間隔・カーディナリティ・SQL 実実行＆位置マッピング変換を検証するツール（第1・4コマ）
  - `inspect_orca_terraform.py`：DWH カスタムメトリクスの収集間隔と Terraform 評価ウィンドウ（`last_30m`）・Multi Alert・`Canyon` Webhook 連携を照合検査するリンター（第2・4コマ）
  - `analyze_pipeline_cascade.py`：3層パイプラインのタイムライン集約と波及真因切り分け結果の検証ツール（第3コマ）
  - `inspect_orca_submission.py`：第4コマ（Course 4 総合演習）の全4成果物（欠品SQL・`custom_queries`・Terraform・本番 Runbook）を一括検査するセルフチェッカー
- `missions/vol2_capstone/`
  - `mission_brief.md`, `runbook_template.md`：第4コマ総合演習の要件定義書と本番変更リリース作業手順書（Runbook）テンプレート
