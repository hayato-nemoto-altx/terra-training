# Course 4 / Vol.2 総合演習：倉庫別在庫欠品（Stockout）監視のフルスタック実装と本番リリース手順書作成

## ミッション背景
`TerraMart` 物流・在庫SREチームより、Snowflake データマート `ORC_PRD_DWH.MARTS.DIM_INVENTORY` を用いた **「倉庫別（`warehouse_code`）× 商品カテゴリ別（`category`）の欠品 SKU 件数監視」** の新規導入と、本番環境へのリリース作業手順書（Runbook）の作成を依頼されました。

`DIM_INVENTORY` テーブルには数万件の個別 `sku_id` が格納されています。カスタムメトリクス課金爆発を防ぐため **`sku_id` は絶対にタグにせず**、倉庫×カテゴリ単位の欠品件数（`stock_qty <= 0` の件数）へ集約して Datadog ➔ `Canyon` ➔ `Mesa` へ連携してください。

---

## 作成・提出する4つの成果物と必須仕様

### 成果物①：SnowSQL 事前検証済み 欠品集計 SQL
- **ファイルパス**：`sql_work/stockout_by_warehouse.sql`
- **必須仕様**：
  - `ORC_PRD_DWH.MARTS.DIM_INVENTORY` から、`warehouse_code`（1列目）、`category`（2列目）、`stockout_sku_count`（3列目：`stock_qty <= 0` の件数、`COALESCE` による `NULL` ガード付き）の3カラムを `GROUP BY warehouse_code, category` で集計すること。
  - `sku_id` を `SELECT` 出力に含めないこと。

### 成果物②：Datadog Agent Snowflake 設定（3クエリ構成）
- **ファイルパス**：`datadog_work/snowflake_conf.yaml`
- **必須仕様**：
  - 第1コマで実装した「マート鮮度遅延」「ステージング滞留」の2クエリを維持したまま、3つ目の `custom_queries` エントリとして上記欠品集計クエリを追加すること。
  - `metric_prefix: "terra.orca"` とし、`columns` は順番通りに `warehouse_code`（`tag`）、`category`（`tag`）、`inventory.stockout_sku_count`（`gauge`）の3列で定義すること（生成メトリクス名：`terra.orca.inventory.stockout_sku_count`）。
  - `ORC_PRD_MON_WH`、`authenticator: "SNOWFLAKE_JWT"`、`min_collection_interval: 900`、Terra 必須5共通タグを維持すること。

### 成果物③：欠品監視用 Terraform Monitor 定義
- **ファイルパス**：`tf_work/monitors_orca_stockout.tf`（第2コマの `tf_work/monitors_orca.tf` と同居）
- **必須仕様**：
  - `resource "datadog_monitor" "orca_warehouse_stockout"` を定義すること。
  - 15分収集間隔に適合した **`last_30m`（または `last_1h`）** 評価ウィンドウと **`by {warehouse_code,category}`** の Multi Alert を使用すること。
  - `monitor_thresholds` は `warning = 3`、`critical = 5`、`require_full_window = false` とし、`{{#is_alert}}` / `{{#is_warning}}` / `{{#is_recovery}}` 分岐と `@webhook-terra-canyon-${var.env}`、Terra 必須5共通タグを含めること。

### 成果物④：本番変更リリース作業手順書（Release Runbook）
- **ファイルパス**：`reports/orca_stockout_release_runbook.md`（`runbook_template.md` をコピーして作成）
- **必須仕様**：全5セクション（変更概要・事前確認・リリース実施手順・正常性確認・**定量的な切り戻し判断基準とロールバック手順**）を記述し、`TODO:` をすべて解消すること。
