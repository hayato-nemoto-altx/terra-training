variable "env" {
  description = "環境コード (dev / stg / prd)"
  type        = string
  default     = "prd"

  validation {
    condition     = contains(["dev", "stg", "prd"], var.env)
    error_message = "env は dev / stg / prd の3文字コードで指定してください。"
  }
}

variable "mesa_asg_eap_url" {
  description = "再連携先となる Mesa 取込AP Auto Scaling Group 内部エンドポイント"
  type        = string
  default     = "http://msa-prd-asg-eap.internal:8081/ingest"
}

variable "canyon_webhook_token" {
  description = "Falcon Replay -> Mesa asg-eap HMAC署名シークレット (直書き厳禁)"
  type        = string
  sensitive   = true
}
