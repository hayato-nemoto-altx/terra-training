variable "gcp_project_id" {
  description = "Google Cloud プロジェクトID"
  type        = string
  default     = "terra-strata-sandbox"
}

variable "gcp_region" {
  description = "Google Cloud リージョン"
  type        = string
  default     = "asia-northeast1"
}

variable "env" {
  description = "環境コード (dev / stg / prd の3文字統一)"
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "stg", "prd"], var.env)
    error_message = "env は dev / stg / prd の3文字コードで指定してください。"
  }
}

variable "strata_db_password" {
  description = "Strata Cloud SQL アプリ接続パスワード (TF_VAR_strata_db_password で注入・直書き厳禁)"
  type        = string
  sensitive   = true
}
