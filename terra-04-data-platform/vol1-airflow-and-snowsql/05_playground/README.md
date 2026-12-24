# 05_playground（Course 4 / Vol.1 ハンズオン資材一式）

このフォルダには、Course 4 / Vol.1（第1コマ〜第4コマ）で使用するローカル Airflow 構成・DAG 定義、Snowflake セットアップ＆調査用 SQL スターター、および Python 3 標準ライブラリのみで動作する Airflow 状態遷移シミュレータ・擬似 Snowflake / SnowSQL エンジン・自動検査ツールが格納されています。

## 収録資材一覧

- `.env.example`：`.env` にコピーして使用する Snowflake アカウント識別子・RSA秘密鍵パス設定テンプレート
- `airflow/`
  - `docker-compose.yml`：Docker 利用可能環境でローカル Apache Airflow Standalone を立ち上げられる構成定義
  - `dags/orca_daily_mart_etl.py`：`TerraMart` の売上・在庫データマート `Orca`（`orc`）を更新する5ステップ ETL DAG 定義
  - `airflow_alert_noisy_starter.json`：第1コマ改修用（`up_for_retry` 誤報・`upstream_failed` 通知嵐・スケジューラ停止見逃しを含む初期ルール）
- `sql/`
  - `01_setup_monitoring_role.sql`：第2コマ改修用（`LARGE` ウェアハウス・`ACCOUNTADMIN` 過剰権限・平文パスワード直書きを含む危険な初期 DDL）
  - `02_check_load_errors.sql`：第3コマ改修用（反映遅延のある `ACCOUNT_USAGE` を参照して直近の破損ファイルを見逃す初期調査 SQL）
  - `03_freshness_and_queue_metrics.sql`：第4コマ改修用（`SELECT *` や `NULL` 未対策が残る初期監視クエリ）
- `scripts/`（すべて Python 3 標準ライブラリのみで動作・外部 `pip install` 不要）
  - `run_airflow_sim.py`：`orca_daily_mart_etl` の3日間稼働シナリオ（リトライ回復・確定失敗・スケジューラ停止）に対する監視ルール評価シミュレータ（第1コマ）
  - `_mock_snowflake_db.py`：内蔵 `sqlite3` 上に Snowflake の複数スキーマ（`MARTS` / `STAGING`）・`INFORMATION_SCHEMA.COPY_HISTORY`（リアルタイム）vs `ACCOUNT_USAGE.COPY_HISTORY`（遅延あり）・`TIMESTAMPDIFF` 関数をエミュレートする擬似 DWH エンジン
  - `run_local_snowsql_sim.py`：本物の `snowsql` CLI と同じ `-f`（SQLファイル実行）および `-D key=value`（`&key` 変数置換）でローカル擬似 Snowflake へクエリを実行できるツール（第2・3・4コマ）
  - `inspect_c4vol1_submission.py`：第2・3コマの個別検査および第4コマ（Vol.1 総仕上げ）の全成果物一括セルフチェッカー
- `missions/vol1_capstone/`
  - `report_template.md`：第4コマ（Vol.1 総仕上げ）で作成する調査・設計サマリーレポート雛形
