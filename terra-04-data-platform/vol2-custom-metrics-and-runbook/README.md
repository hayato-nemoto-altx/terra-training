# 【Course 4 / Vol.2】Datadogカスタムクエリ連携 ＆ 本番リリース手順書（全4コマ）

ようこそ！このフォルダ（`vol2-custom-metrics-and-runbook/`）は、`terra-04-data-platform`（Course 4：データ基盤 `Orca` 監視編）の後半巻となる **第2巻（Vol.2）** です。

Vol.1 では Apache Airflow の確定失敗監視設計と、Snowflake 最小権限ロール・`XSMALL` ウェアハウス・SnowSQL CLI によるデータ鮮度＆キュー滞留監視 SQL の試作を行いました。

本巻では、その検証済み SQL を **Datadog Agent の Snowflake インテグレーション（`custom_queries`）** に組み込んでカスタムメトリクス（`gauge` ＆ `tag`）へ変換し、**収集間隔（15分）を踏まえた Terraform Monitor 実装（境界検問 `Canyon` 経由での統合監視基盤 `Mesa` 発報連携）**、**上流 Airflow から下流 Snowflake への波及障害（Cascade Failure）切り分け**、そして実務の本番変更で必須となる **切り戻し基準付き本番リリース手順書（Runbook）作成** までを一気通貫で完遂します。

> [!TIP]
> **外部クラウド課金ゼロ・完全オフライン環境でも100%完走できます！**
> Python 3 標準ライブラリのみで動作する **`custom_queries` 実クエリ変換・コスト＆カーディナリティ検証ツール（`validate_custom_queries.py`）**、**DWH Terraform リンター**、**パイプライン波及障害調査ツール**、および **総合演習セルフチェッカー（`inspect_orca_submission.py`）** をすべて同梱しています。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[データ基盤（DWH）・Airflow・Snowflake の超入門ガイド](../docs/01_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.2のゴールと DWH カスタムメトリクス連携フロー）](./00_intro/00_README.md)**
2. **座学編（DWH 監視のコスト爆発・No Data 誤報・リリース事故を防ぐ2講義）**
   - [2-1. Datadog custom_queries による SQL 結果からカスタムメトリクス（gauge / tag）への変換設計](./01_lecture/01_datadog_snowflake_custom_queries.md)
   - [2-2. 収集間隔を踏まえた Terraform Monitor 設計と本番変更管理手順書（Runbook）の書き方](./01_lecture/02_dwh_terraform_and_release_runbook.md)
3. **[環境準備編（作業ディレクトリの切り替えとオフライン擬似DWH確認）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 35〜45分 × 全4コマ）**
   - [第1コマ：Datadog custom_queries マッピング定義とカラム順・高カーディナリティ・コスト検証（約35分）](./03_hands-on/01_datadog_custom_queries_mapping.md)
   - [第2コマ：Orca カスタムメトリクス監視の Terraform 実装と Mesa Webhook 発報連携（約35分）](./03_hands-on/02_custom_metric_terraform_monitor.md)
   - [第3コマ：上流 Airflow スケジューラ停止から下流 Snowflake 鮮度遅延までの波及切り分け（約40分）](./03_hands-on/03_pipeline_cascade_triage.md)
   - [第4コマ：Course 4 総合演習（倉庫別欠品監視SQL・custom_queries・Terraform・本番Runbook作成）（約45分）](./03_hands-on/04_vol2_capstone_mission.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
