variable "tenant" {
  description = "テナント識別子（例: terramart / terrapay / platform）"
  type        = string
}

variable "system" {
  description = "システム名・英単語1語（例: bison / cheetah / mesa）"
  type        = string
}

variable "sys_code" {
  description = "3文字システムコード（例: bsn / cht / msa）"
  type        = string

  validation {
    condition     = can(regex("^[a-z]{3}$", var.sys_code))
    error_message = "sys_code は小文字英字3文字（例: bsn, cht, cny）で指定してください。"
  }
}

variable "env" {
  description = "環境コード（dev / stg / prd の3文字統一）"
  type        = string

  validation {
    condition     = contains(["dev", "stg", "prd"], var.env)
    error_message = "env は dev / stg / prd の3文字コードのいずれかを指定してください。"
  }
}

variable "role" {
  description = "サーバ・コンポーネント役割略称（例: api / wrk / eap / apigw）"
  type        = string
  default     = "api"
}

variable "instance_count" {
  description = "稼働インスタンス台数（dev/stg=1, prd=2以上）"
  type        = number
  default     = 1
}

variable "cpu_critical_percent" {
  description = "CPU Critical アラート閾値(%)"
  type        = number
  default     = 85
}
