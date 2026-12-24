variable "dd_site" {
  description = "Datadog サイトドメイン (例: ap1.datadoghq.com / datadoghq.com / us5.datadoghq.com)"
  type        = string
  default     = "ap1.datadoghq.com"
}

variable "env" {
  description = "環境コード (dev / stg / prd の3文字統一)"
  type        = string

  validation {
    condition     = contains(["dev", "stg", "prd"], var.env)
    error_message = "env は dev / stg / prd のいずれかを指定してください。"
  }
}

variable "canyon_ingest_url" {
  description = "境界検問 Canyon (cny) のアラート受付 Webhook エンドポイント"
  type        = string
}

variable "canyon_webhook_token" {
  description = "Canyon X-Terra-Signature 検証用シークレット (TF_VAR_canyon_webhook_token で注入・直書き厳禁)"
  type        = string
  sensitive   = true
}

variable "cht_warning_threshold" {
  description = "Cheetah (cht) 注文API 5分間エラー Warning 閾値"
  type        = number
  default     = 2
}

variable "cht_critical_threshold" {
  description = "Cheetah (cht) 注文API 5分間エラー Critical 閾値"
  type        = number
  default     = 5
}

variable "bsn_warning_threshold" {
  description = "Bison (bsn) 決済サービス 5分間エラー Warning 閾値"
  type        = number
  default     = 2
}

variable "bsn_critical_threshold" {
  description = "Bison (bsn) 決済サービス 5分間エラー Critical 閾値"
  type        = number
  default     = 5
}
