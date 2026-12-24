# Course 4 / Vol.1 総仕上げ 調査・監視設計サマリーレポート

- **実施日**：2026-MM-DD
- **対象データ基盤**：`TerraMart` データマート基盤 `Orca`（`sys_code: orc`）
- **作業ブランチ**：`feature/c4vol1-freshness-capstone`

---

## 1. Airflow バッチ監視（`orca_daily_mart_etl`）の誤報・通知嵐・見逃し対策

- **`up_for_retry` と `upstream_failed` を除外し、SLA/Heartbeat 監視を有効化した理由**：
  - TODO: リトライ途中の誤報、下流タスク連鎖によるアラート嵐、およびスケジューラ停止によるサイレント未実行をそれぞれどう防いだか記載してください

---

## 2. Snowflake 最小権限・コスト保護 DDL と `COPY_HISTORY` ロードエラー調査結果

- **監視専用ウェアハウス（`ORC_PRD_MON_WH`）と RSA キーペア認証の設計要点**：
  - TODO: `XSMALL` + `AUTO_SUSPEND = 60` + `RESOURCE MONITOR` を使う理由と、パスワード認証を避けて RSA 公開鍵登録＋`.keys/` Git除外を採用した理由を記載してください
- **特定したロード失敗ファイルと鮮度遅延テーブル**：
  - TODO: `ACCOUNT_USAGE` ではなく `INFORMATION_SCHEMA.COPY_HISTORY` を使って特定した破損 Parquet ファイル名と、その影響で鮮度遅延（195分）を起こしていたマートテーブル名（`FACT_ORDERS`）を記載してください

---

## 3. 次巻（Datadog `custom_queries`）に向けた SQL 設計と機密保護確認

- **低カーディナリティ列・`COALESCE` 設計と秘密鍵（`.p8`）未混入確認**：
  - TODO: タグ列に `order_id` を含めず `mart_table` / `source_sys_code` に絞った理由と、`git status` で `.keys/` や `.env` が除外されていることの確認結果を記載してください
