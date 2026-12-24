# ⚠️ 第2コマ改修用スターター：15分間隔メトリクスに対して評価ウィンドウが last_5m (5分) と短すぎるためデータ欠損します！
# また、by {mart_table,source_sys_code} の Multi Alert 化、require_full_window = false、Canyon Webhook、必須5タグも不足しています。

resource "datadog_monitor" "orca_mart_freshness_delay" {
  name    = "Orca Freshness Monitor"
  type    = "query alert"
  query   = "max(last_5m):max:terra.orca.mart.freshness_delay_minutes{env:${var.env}} >= 60"
  message = "Freshness delayed!"

  monitor_thresholds {
    critical = 60
  }

  tags = [
    "sys_code:orc",
  ]
}
