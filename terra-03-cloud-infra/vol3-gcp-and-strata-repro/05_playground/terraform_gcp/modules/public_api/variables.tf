variable "project_id" {
  description = "展開先の GCP プロジェクトID"
  type        = string
}

variable "region" {
  description = "展開先の GCP リージョン"
  type        = string
  default     = "asia-northeast1"
}

variable "tenant" {
  description = "テナント識別子"
  type        = string
  default     = "platform"
}

variable "system_name" {
  description = "システム名 (例: strata)"
  type        = string
  default     = "strata"
}

variable "sys_prefix" {
  description = "3文字システムコード (例: str)"
  type        = string
  default     = "str"

  validation {
    condition     = can(regex("^[a-z]{3}$", var.sys_prefix))
    error_message = "sys_prefix は小文字英字3文字で指定してください。"
  }
}

variable "env" {
  description = "環境コード (dev / stg / prd)"
  type        = string

  validation {
    condition     = contains(["dev", "stg", "prd"], var.env)
    error_message = "env は dev / stg / prd のいずれかで指定してください。"
  }
}

variable "function_source_bucket" {
  description = "Cloud Functions ソースZIPが格納された GCS バケット名"
  type        = string
}

variable "function_source_object" {
  description = "Cloud Functions ソースZIPオブジェクトパス"
  type        = string
}

variable "hmac_secret_id" {
  description = "Secret Manager 上の X-Terra-Signature 検証用シークレットID"
  type        = string
}

variable "min_function_instances" {
  description = "Cloud Functions Gen2 最小常駐インスタンス数 (dev=0, prd=2以上推奨)"
  type        = number
  default     = 0
}

variable "max_function_instances" {
  description = "Cloud Functions Gen2 最大スケールインスタンス数"
  type        = number
  default     = 5
}

variable "max_delivery_attempts" {
  description = "Pub/Sub Dead Letter Topic へ隔離するまでの最大配信試行回数"
  type        = number
  default     = 5
}

variable "rate_limit_per_minute" {
  description = "API Gateway OpenAPI クォータ上限 (req/min)"
  type        = number
  default     = 300
}
