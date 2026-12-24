# 第4コマ：Course 4 総合演習（倉庫別欠品監視SQL・custom_queries・Terraform・本番Runbook作成）（約45分）

いよいよ **Course 4（`terra-04-data-platform`：データ基盤 `Orca` 監視編 全8コマ）のフィナーレ** となる総合演習です！

`TerraMart` の在庫・物流事業部から、以下の本番監視追加オーダーが入りました。
> **【新規監視オーダー】倉庫×商品カテゴリ別の在庫欠品（Stockout）急増監視**
> Snowflake の在庫マート `ORC_PRD_DWH.MARTS.DIM_INVENTORY`（数万 SKU 収録）を15分間隔で監視し、**倉庫（`warehouse_code`）× カテゴリ（`category`）ごとの欠品 SKU 数（`stock_qty <= 0` の件数）** が Warning `3件`・Critical `5件` 以上に達したら、統合監視基盤 `Mesa`（`@webhook-terra-canyon-prd`）および在庫SREチームへ通知したい。また、今夜の本番リリースに向けた **変更管理手順書（Runbook）** もあわせて提出してほしい。

ここまで学んだ **① SnowSQL 事前クエリ検証（高カーディナリティ `sku_id` の集約除外）、② Datadog `custom_queries` 追加マッピング、③ 収集間隔対応 Terraform Monitor、④ 切り戻し基準付き本番リリース Runbook** の4点セットを一気通貫で仕上げましょう！

---

## ミッション要件の確認

VS Code で以下の2ファイルを開いて仕様を確認してください。
1. **総合演習 要件定義書**：`05_playground/missions/vol2_capstone/mission_brief.md`
2. **本番リリース作業手順書（Runbook）雛形**：`05_playground/missions/vol2_capstone/runbook_template.md`

---

## Step 1. 作業ブランチを切り、Runbook 雛形を準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/c4vol2-capstone-stockout-release

mkdir -p sql_work datadog_work tf_work reports
cp 05_playground/missions/vol2_capstone/runbook_template.md reports/orca_stockout_release_runbook.md
```

---

## Step 2. 4つの成果物を実装・検証する

### 成果物①：倉庫×カテゴリ別の欠品 SKU 集計 SQL（`sql_work/stockout_by_warehouse.sql`）
`sku_id` をそのまま出さず、`warehouse_code` と `category` で `GROUP BY` して `stock_qty <= 0` の件数（`stockout_sku_count`）を集計します（欠品0件の倉庫×カテゴリも `0` として出力されるよう `SUM(CASE WHEN stock_qty <= 0 THEN 1 ELSE 0 END)` を使うのがプロの技です！）。

```bash
cat << 'EOF' > sql_work/stockout_by_warehouse.sql
-- TerraMart Orca (orc) 倉庫×カテゴリ別 欠品SKU件数集計クエリ (低カーディナリティ集約済)
SELECT
    warehouse_code,
    category,
    COALESCE(SUM(CASE WHEN stock_qty <= 0 THEN 1 ELSE 0 END), 0) AS stockout_sku_count
FROM ORC_PRD_DWH.MARTS.DIM_INVENTORY
GROUP BY warehouse_code, category
ORDER BY stockout_sku_count DESC, warehouse_code ASC;
EOF
```

### 成果物②：`datadog_work/snowflake_conf.yaml` への欠品 `custom_queries` 追加
第1コマで作成した `datadog_work/snowflake_conf.yaml` の `custom_queries:` リスト末尾に、3つ目のクエリ定義として上記 SQL を追記します（インデントを上の2つの `- metric_prefix: "terra.orca"` とぴったり揃えてください）。

```yaml
      - metric_prefix: "terra.orca"
        query: |
          SELECT
            warehouse_code,
            category,
            COALESCE(SUM(CASE WHEN stock_qty <= 0 THEN 1 ELSE 0 END), 0) AS stockout_sku_count
          FROM ORC_PRD_DWH.MARTS.DIM_INVENTORY
          GROUP BY warehouse_code, category
        columns:
          - name: "warehouse_code"
            type: "tag"
          - name: "category"
            type: "tag"
          - name: "inventory.stockout_sku_count"
            type: "gauge"
```

追記したら `validate_custom_queries.py` を走らせ、`TYO-WH01`（`beverages` カテゴリで欠品 `6` 件発生中！）などがカスタムメトリクス `terra.orca.inventory.stockout_sku_count` に正しく変換されることを確認します！
```bash
python3 05_playground/scripts/validate_custom_queries.py --conf datadog_work/snowflake_conf.yaml
```

### 成果物③：倉庫×カテゴリ別 Multi Alert Terraform 定義（`tf_work/monitors_orca_stockout.tf`）
15分収集間隔に合わせて **`last_30m`**・**`by {warehouse_code,category}`**・Warning `3` / Critical `5`・`@webhook-terra-canyon-${var.env}` 連携で実装します。

```bash
cat << 'EOF' > tf_work/monitors_orca_stockout.tf
resource "datadog_monitor" "orca_warehouse_stockout" {
  name = "[TerraMart][${var.env}][orc] 倉庫別欠品SKU急増 ({{warehouse_code.name}} / {{category.name}})"
  type = "query alert"

  query = "max(last_30m):max:terra.orca.inventory.stockout_sku_count{env:${var.env},sys_code:orc} by {warehouse_code,category} >= 5"

  message = <<-EOT
    {{#is_alert}}
    🚨 [CRITICAL][${var.env}] TerraMart 倉庫別欠品SKU数が閾値を超過しました！
    ・対象倉庫 / カテゴリ: {{warehouse_code.name}} / {{category.name}}
    ・現在欠品SKU数: {{value}} 件 (Critical閾値: 5 件)

    ■ 初動対応ステップ
    1. 在庫引当ワーカー Beaver (bvr) の補充バッチ遅延または実在庫枯渇を確認してください。
    2. 統合監視基盤 Mesa へ自動連携します: @webhook-terra-canyon-${var.env} @platform-ops
    {{/is_alert}}
    {{#is_warning}}
    ⚠️ [WARNING][${var.env}] 倉庫別欠品予兆: warehouse={{warehouse_code.name}} category={{category.name}} ({{value}} 件) #alert-terramart-inventory
    {{/is_warning}}
    {{#is_recovery}}
    ✅ [RESOLVED][${var.env}] 倉庫別欠品アラートが解消しました: {{warehouse_code.name}} / {{category.name}} @webhook-terra-canyon-${var.env}
    {{/is_recovery}}
  EOT

  monitor_thresholds {
    critical = 5
    warning  = 3
  }

  require_full_window = false
  notify_no_data      = false

  tags = [
    "tenant:terramart",
    "system:orca",
    "sys_code:orc",
    "env:${var.env}",
    "managed_by:terraform",
  ]
}
EOF
```

### 成果物④：本番変更リリース作業手順書（`reports/orca_stockout_release_runbook.md`）
VS Code で `reports/orca_stockout_release_runbook.md` を開き、全5セクション（変更概要・事前確認・実施手順・正常性確認・**定量的な切り戻し判断基準と `git revert` ロールバック手順**）の `TODO:` をすべて自分の言葉で記入して完成させます。

---

## Step 3. Course 4 総合セルフチェッカーで全4成果物を一括検査する！

```bash
python3 05_playground/scripts/inspect_orca_submission.py   --sql sql_work/stockout_by_warehouse.sql   --conf datadog_work/snowflake_conf.yaml   --tf-dir tf_work   --runbook reports/orca_stockout_release_runbook.md
```

**`🎉 Course 4 / Vol.2 総合演習（および Course 4 全8コマ）の全検査項目をクリアしました！`** と表示されれば完全合格です！

---

## Step 4. PR セルフレビュー＆セルフマージで Course 4 を完走する！

```bash
git status
git add sql_work/stockout_by_warehouse.sql         datadog_work/snowflake_conf.yaml         tf_work/*.tf         reports/orca_stockout_release_runbook.md
git commit -m "Course 4 Vol.2 総仕上げ：Orca 倉庫別欠品監視(SQL/custom_queries/Terraform)と本番Runbookを完成"
git push -u origin feature/c4vol2-capstone-stockout-release
```

GitHub 上で Pull Request を作成し、`Files changed` タブで `.env` や秘密鍵（`.p8`）、`.tfstate` が一切混入していないことをセルフレビューしてから `main` へマージ（その後 `git checkout main && git pull origin main`）してください。

---

## 🎓 Course 4（`terra-04-data-platform` 全2巻・8コマ）完走おめでとうございます！

これで **Airflow バッチ確定失敗監視・Snowflake 最小権限＆コスト保護 DDL・SnowSQL 調査・Datadog `custom_queries` マッピング・Terraform モニター実装・波及障害切り分け・本番リリース Runbook 作成** まで、データ基盤 SRE の実戦スキルがすべて揃いました！

次はいよいよ本エコシステム全体の最終コースとなる **`Course 5`（`terra-05-platform-ops`：監視基盤 `Mesa` 仕様深掘り・Redmine/Backlog 依頼作業・機能改修・商用エラー調査・`@platform-ops` 問い合わせ対応編 全2巻・12コマ）** へ進みましょう！
