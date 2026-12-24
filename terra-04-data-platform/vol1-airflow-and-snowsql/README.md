# 【Course 4 / Vol.1】Airflowバッチ監視 ＆ Snowflake最小権限・SnowSQL調査（全4コマ）

ようこそ！このフォルダ（`vol1-airflow-and-snowsql/`）は、`terra-04-data-platform`（Course 4）の **第1巻（Vol.1）** です。

Web API（`Cheetah` や `Bison`）の監視と、データ基盤 **`Orca`（`orc`：Airflow × Snowflake）** の監視には決定的な違いがあります。データ基盤では **「サーバのCPUも正常でエラーログも出ていないのに、上流ジョブが止まっていて昨日の売上データのまま更新されていない（サイレント鮮度遅延）」** や **「1つのタスクが落ちた瞬間に下流15タスクが一斉に `upstream_failed` になって通知嵐が起きる」** といった固有の課題が発生します。

本巻の全4コマでは、Airflow の状態遷移を踏まえたバッチ失敗監視設計から、Snowflake の最小権限・コスト保護 DDL 実装、そして **SnowSQL CLI（`-f` / `-D` 変数置換）** を駆使したロードエラー調査とデータ鮮度・滞留監視クエリの試作までを実践します。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[データ基盤（DWH）・Airflow・Snowflake の超入門ガイド](../docs/01_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.1のゴールと Orca パイプライン構造）](./00_intro/00_README.md)**
2. **座学編（手を動かす前にバッチ＆DWH監視の急所を押さえよう）**
   - [2-1. Airflow の DAG / Task 階層と失敗伝播（up_for_retry / upstream_failed / failed）](./01_lecture/01_airflow_dag_and_task_states.md)
   - [2-2. Snowflake ウェアハウス課金の鉄則・メタデータ遅延・RSAキーペア認証と SnowSQL](./01_lecture/02_snowflake_warehouse_and_keypair.md)
3. **[環境準備編（RSAキーペア生成・.env保護・SnowSQL / オフライン環境準備）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 35〜45分 × 全4コマ）**
   - [第1コマ：ローカル Airflow で体験する Orca 日次バッチの確定失敗監視設計（約35分）](./03_hands-on/01_airflow_dag_and_task_monitoring.md)
   - [第2コマ：Snowflake 無料トライアル開設・XSMALL 監視ウェアハウス・最小権限ロール・RSA鍵登録（約40分）](./03_hands-on/02_snowflake_trial_and_keypair_role.md)
   - [第3コマ：SnowSQL CLI 実践操作（-f ファイル実行・-D 変数置換）とロード失敗履歴のメタデータ調査（約40分）](./03_hands-on/03_snowsql_cli_and_load_history.md)
   - [第4コマ：SnowSQL で試作するデータ鮮度遅延＆注文取り込みキュー滞留監視クエリ【Vol.1総仕上げ】（約45分）](./03_hands-on/04_snowsql_freshness_and_backlog_sql.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
