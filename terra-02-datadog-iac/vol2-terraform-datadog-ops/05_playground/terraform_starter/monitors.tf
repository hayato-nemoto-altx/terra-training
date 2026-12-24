# ⚠️ 第1コマ改修用スターター：Multi Alert (.by("host,error_code"))・monitor_thresholds ブロック・Terra 必須5共通タグが未完成です！
resource "datadog_monitor" "cheetah_order_error" {
  name    = "[TerraMart][${var.env}][cht] Cheetah 注文受付APIエラー"
  type    = "log alert"
  query   = "logs(\"env:${var.env} sys_code:cht status:error\").index(\"*\").rollup(\"count\").last(\"5m\") >= ${var.cht_critical_threshold}"
  message = "TODO: add conditional alert/warning/recovery blocks and @webhook-terra-canyon-${var.env}"

  # TODO(第1コマ Step 2): Provider v4 標準の monitor_thresholds { ... } と必須5共通タグを実装してください
  tags = [
    "sys_code:cht",
  ]
}
