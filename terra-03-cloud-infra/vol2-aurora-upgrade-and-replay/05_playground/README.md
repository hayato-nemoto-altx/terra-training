# 05_playground（Course 3 / Vol.2 ハンズオン資材一式）

このフォルダには、Course 3 / Vol.2（第1コマ〜第6コマ）で使用する MySQL 8.0 コンテナ定義、アップグレード前パラメータ＆レガシーSQLサンプル、HAフェイルオーバー設定スターター、S3 退避・`api_type` 補完・メンテ明け再連携スターター、および Python 3 標準ライブラリのみで動作する全自動検証ツール群が格納されています。

## 収録資材一覧

- `.env.example`：`.env` にコピーして使用するローカル検証用環境変数（`FALCON_HMAC_SECRET` / `TF_VAR_canyon_webhook_token`）
- `docker-compose.db.yml`：Docker 利用可能環境で実物の MySQL 8.0（`cld-dev-db01` / `cld-dev-db02`）を起動して SQL 検証できるオプション定義
- `sample_db_upgrade/`
  - `caldera_params_57.json`：第1コマ改修用（MySQL 8.0 で廃止された `query_cache_*`・`tx_isolation`・`utf8` が残っている旧パラメータ定義）
  - `legacy_caldera_queries.sql`：第1コマ改修用（8.0 新予約語 `system` / `rank` 未クォート衝突および廃止構文 `GROUP BY ... ASC` を含む旧 SQL）
  - `failover_config_unsafe.json`：第2コマ改修用（インスタンス直指定・長すぎる DNS TTL・旧 Writer 書込許容による Split-Brain を起こす初期設定）
  - `maint_suppression_broad.json`：第3コマ改修用（全テナントの通常監視までミュートしてしまう広すぎる静観設定）
- `sample_s3_alerts/`
  - `legacy_s3_event_no_apitype.json`：第4・5コマで扱う、`api_type` フィールドが欠落したまま S3 に保存されていた旧形式アラート JSON
- `falcon_replay/`
  - `eap_park_handler_starter.py`：第3・4コマで改修する `Mesa` 取込APの DBメンテ時 S3 退避＆`api_type` 確定付与ハンドラ雛形
  - `replay_handler_starter.py`：第5コマで改修する `Falcon` メンテ明け一括再連携 Lambda ハンドラ雛形
  - `replay_dummy_pkg.txt`：第6コマの Terraform Lambda パッケージ参照用ダミーファイル
- `terraform_replay_starter/`
  - `versions.tf`, `variables.tf`：第6コマ総仕上げで `maint_replay.tf` と組み合わせる Terraform 共通定義
- `scripts/`（すべて Python 3 標準ライブラリのみで動作・外部 `pip install` 不要）
  - `check_mysql_upgrade_compat.py`：Aurora MySQL 8.0 パラメータグループ＆新予約語・廃止SQL構文・実クエリ実行互換性チェッカー（第1コマ）
  - `simulate_aurora_failover.py`：`Caldera` Primary ➔ Replica 昇格時の DNS キャッシュ・Split-Brain・RTO シミュレータ（第2コマ）
  - `test_maint_replay_flow.py`：DBメンテ退避・`api_type` 自動付与＆後方互換補完・SQS 重複配信込み `Mesa` `asg-eap` 一括再連携テストハーネス（第3・4・5コマ）
  - `inspect_c3vol2_submission.py`：第6コマ（Vol.2 総仕上げ演習）の全成果物を一括検査するセルフチェッカー
- `missions/vol2_capstone/`
  - `mission_brief.md`, `report_template.md`：第6コマの総仕上げ要件定義書と事前検証・無欠損再連携レポート雛形
