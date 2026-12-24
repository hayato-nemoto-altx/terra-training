variable "env" {
  description = "環境コード (dev / stg / prd の3文字統一)"
  type        = string
  default     = "prd"

  validation {
    condition     = contains(["dev", "stg", "prd"], var.env)
    error_message = "env は dev / stg / prd の3文字コードで指定してください。"
  }
}

variable "freshness_warning_minutes" {
  description = "Orca マート鮮度遅延 Warning 閾値(分)"
  type        = number
  default     = 30
}

variable "freshness_critical_minutes" {
  description = "Orca マート鮮度遅延 Critical 閾値(分)"
  type        = number
  default     = 60
}

variable "backlog_warning_rows" {
  description = "Orca ステージング未処理キュー滞留 Warning 閾値(件)"
  type        = number
  default     = 20
}

variable "backlog_critical_rows" {
  description = "Orca ステージング未処理キュー滞留 Critical 閾値(件)"
  type        = number
  default     = 40
}
