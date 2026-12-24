# 第2コマ：Orca カスタムメトリクス監視の Terraform 実装と Mesa Webhook 発報連携（約35分）

第1コマで Datadog に `terra.orca.mart.freshness_delay_minutes` と `terra.orca.staging.pending_rows` が15分間隔（`900s`）で届くようになりました。
第2コマでは、このカスタムメトリクスを評価して統合監視基盤 **`Mesa`（`msa`）** へアラート連携する **Terraform（Datadog Provider v4）Monitor** を構築します！

スターターの `monitors_orca.tf` には、DWH 監視で一番多い **「15分間隔メトリクスなのに `last_5m` で評価してデータ欠損（No Data）を起こすバグ」** が潜んでいます。`last_30m` ウィンドウと Multi Alert に改修しましょう！

---

## Step 1. 作業ブランチを切り、スターターのウィンドウ不整合バグを確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c4vol2-orca-terraform-monitor

mkdir -p tf_work
cp 05_playground/terraform_starter/*.tf tf_work/
```

まずはコピー直後の状態で DWH Terraform 監査リンターを実行してみましょう！

```bash
python3 05_playground/scripts/inspect_orca_terraform.py   --tf-dir tf_work   --conf datadog_work/snowflake_conf.yaml
```

リンターが `snowflake_conf.yaml` の `min_collection_interval: 900`（15分）と `monitors_orca.tf` の `last_5m`（5分）を照合し、**`評価ウィンドウ (5分) が収集間隔 (15分) より短いためデータポイント欠損が発生します！`** と検知してくれました！

---

## Step 2. `last_30m` 評価ウィンドウ・Multi Alert・`Canyon` Webhook 連携モニターを実装する

VS Code で `tf_work/monitors_orca.tf` を開き、①マート鮮度遅延モニター（Warning `30分` / Critical `60分`）と ②ステージング滞留モニター（Warning `20件` / Critical `40件`）の2リソースを以下の通り実装して保存します。

```hcl
# 1. Orca データマート鮮度遅延モニター (15分収集間隔に対し2倍の last_30m ウィンドウで安定評価)
resource "datadog_monitor" "orca_mart_freshness_delay" {
  name = "[TerraMart][${var.env}][orc] Orca マート鮮度遅延 ({{mart_table.name}} / 上流:{{source_sys_code.name}})"
  type = "query alert"

  query = "max(last_30m):max:terra.orca.mart.freshness_delay_minutes{env:${var.env},sys_code:orc} by {mart_table,source_sys_code} >= ${var.freshness_critical_minutes}"

  message = <<-EOT
    {{#is_alert}}
    🚨 [CRITICAL][${var.env}] TerraMart Orca (orc) データ鮮度遅延が発生しています！
    ・対象マートテーブル: {{mart_table.name}} (上流システム: {{source_sys_code.name}})
    ・最終ロードからの経過時間: {{value}} 分 (Critical閾値: ${var.freshness_critical_minutes} 分)

    ■ 初動切り分けステップ
    1. 全マート同時に遅延している場合は Airflow (orc-prd-afw01) Scheduler 稼働状況を確認してください。
    2. 特定テーブルのみ遅延している場合は SnowSQL で INFORMATION_SCHEMA.COPY_HISTORY のエラー有無を確認してください。
    通知先: @webhook-terra-canyon-${var.env} @platform-ops
    {{/is_alert}}
    {{#is_warning}}
    ⚠️ [WARNING][${var.env}] Orca マート鮮度遅延予兆: table={{mart_table.name}} ({{value}} 分経過) #alert-terramart-data
    {{/is_warning}}
    {{#is_recovery}}
    ✅ [RESOLVED][${var.env}] Orca マート鮮度が正常回復しました: table={{mart_table.name}} @webhook-terra-canyon-${var.env}
    {{/is_recovery}}
  EOT

  monitor_thresholds {
    critical = var.freshness_critical_minutes
    warning  = var.freshness_warning_minutes
  }

  require_full_window = false
  notify_no_data      = false
  renotify_interval   = 60

  tags = [
    "tenant:terramart",
    "system:orca",
    "sys_code:orc",
    "env:${var.env}",
    "managed_by:terraform",
  ]
}

# 2. Orca ステージング未処理キュー滞留モニター
resource "datadog_monitor" "orca_staging_queue_backlog" {
  name = "[TerraMart][${var.env}][orc] Orca ステージング取込キュー滞留 (上流:{{source_sys_code.name}})"
  type = "query alert"

  query = "max(last_30m):max:terra.orca.staging.pending_rows{env:${var.env},sys_code:orc} by {source_sys_code} >= ${var.backlog_critical_rows}"

  message = <<-EOT
    {{#is_alert}}
    🚨 [CRITICAL][${var.env}] TerraMart Orca (orc) ステージング未処理キュー滞留: source={{source_sys_code.name}} ({{value}} 件)
    1. Airflow DAG (orca_daily_mart_etl) のタスク失敗または停止を確認してください。
    通知先: @webhook-terra-canyon-${var.env} @platform-ops
    {{/is_alert}}
    {{#is_warning}}
    ⚠️ [WARNING][${var.env}] Orca ステージング滞留予兆: source={{source_sys_code.name}} ({{value}} 件) #alert-terramart-data
    {{/is_warning}}
    {{#is_recovery}}
    ✅ [RESOLVED][${var.env}] Orca ステージング滞留が解消しました: source={{source_sys_code.name}} @webhook-terra-canyon-${var.env}
    {{/is_recovery}}
  EOT

  monitor_thresholds {
    critical = var.backlog_critical_rows
    warning  = var.backlog_warning_rows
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
```

---

## Step 3. 収集間隔⇔評価ウィンドウ整合リンターを再実行して PR マージ！

```bash
python3 05_playground/scripts/inspect_orca_terraform.py   --tf-dir tf_work   --conf datadog_work/snowflake_conf.yaml
```

メトリクス名一致・評価ウィンドウ（30分 ≧ 15分×2）・Multi Alert タグ一致・`@webhook-terra-canyon-${var.env}` 連携・必須5共通タグすべて `✅ PASS` となりました！

```bash
git status
git add tf_work/*.tf
git commit -m "Course 4 Vol.2 第2コマ：15分収集間隔に適合した Orca 鮮度・滞留 Terraform モニターを実装"
git push -u origin feature/c4vol2-orca-terraform-monitor
```
（※GitHub で PR マージ後、`git checkout main && git pull origin main` で同期します。）
