# ⚠️ 第7コマ改修用スターター：Provider v3 時代の古い構文で書かれており、Provider v4 ではエラーになります！
#   1. version = "~> 3.0" になっている -> "~> 4.10" へアップグレード
#   2. thresholds = { ... } (マップ代入) は v4 で廃止 -> monitor_thresholds { ... } (ブロック構文) へ修正
#   3. locked = true は v4 で廃止 -> 削除

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    datadog = {
      source  = "DataDog/datadog"
      version = "~> 3.0"
    }
  }
}

resource "datadog_monitor" "mesa_eap_cpu_high" {
  name  = "[Platform][prd][msa] Mesa 取込AP CPU高負荷 ({{host.name}})"
  type  = "query alert"
  query = "avg(last_5m):avg:system.cpu.user{env:prd,sys_code:msa} by {host} >= 90"

  message = "🚨 [CRITICAL][prd] Mesa 取込AP ({{host.name}}) のCPU使用率が90%を超過しました。 @platform-ops"

  thresholds = {
    critical = 90
    warning  = 75
  }

  locked = true

  tags = [
    "tenant:platform",
    "system:mesa",
    "sys_code:msa",
    "env:prd",
    "managed_by:terraform",
  ]
}
