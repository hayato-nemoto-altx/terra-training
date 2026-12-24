locals {
  common_tags = {
    tenant     = "platform"
    system     = "caldera"
    sys_code   = "cld"
    env        = "prd"
    managed_by = "terraform"
  }
}

resource "terraform_data" "caldera_db_cluster" {
  # ここに含まれる値が変わると -/+ (destroy and then create replacement) が発生する！
  triggers_replace = [
    var.cluster_identifier,
    var.engine_major_version,
  ]

  # ここだけの変更なら ~ (update in-place) で安全に無停止更新される
  input = {
    cluster_identifier    = var.cluster_identifier
    engine_major_version  = var.engine_major_version
    cpu_critical_percent  = var.cpu_critical_percent
    backup_retention_days = var.backup_retention_days
    ha_enabled            = var.ha_enabled
    tags                  = local.common_tags
  }
}
