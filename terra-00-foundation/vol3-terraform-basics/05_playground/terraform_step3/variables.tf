variable "cluster_identifier" {
  description = "Caldera DBクラスタ識別子（※変更するとDB再作成 -/+ が発生する不変属性）"
  type        = string
  default     = "cld-prd-db01"
}

variable "engine_major_version" {
  description = "MySQL/Aurora メジャーバージョン（※変更すると再作成が発生する属性）"
  type        = string
  default     = "8.0"
}

variable "cpu_critical_percent" {
  description = "CPU Critical 監視閾値（無停止で ~ 更新可能な可変属性）"
  type        = number
  default     = 85
}

variable "backup_retention_days" {
  description = "自動バックアップ保持日数（無停止で ~ 更新可能な可変属性）"
  type        = number
  default     = 7
}

variable "ha_enabled" {
  description = "Primary / Replica マルチAZ冗長構成フラグ"
  type        = bool
  default     = true
}
