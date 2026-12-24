variable "aws_region" {
  description = "AWS リージョン"
  type        = string
  default     = "ap-northeast-1"
}

variable "localstack_endpoint" {
  description = "LocalStack AWS エミュレータエンドポイント"
  type        = string
  default     = "http://localhost:4566"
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

variable "mesa_vpc_cidr" {
  description = "Mesa 中核監視基盤 VPC CIDR"
  type        = string
  default     = "10.10.0.0/16"
}

variable "raven_vpc_cidr" {
  description = "Raven 自動通知基盤 分離 VPC CIDR (Mesa VPC と重複禁止)"
  type        = string
  default     = "10.20.0.0/16"
}

variable "allowed_edge_cidrs" {
  description = "Canyon 境界 ALB へ HTTPS(443) 接続を許可する拠点・監視SaaS CIDRリスト (RFC 5737)"
  type        = list(string)
  default     = ["203.0.113.0/24", "198.51.100.0/24"]
}

variable "ubuntu_ami_id" {
  description = "Mesa EC2 用 Ubuntu 22.04 LTS ダミー AMI ID"
  type        = string
  default     = "ami-0abcdef1234567890"
}

variable "caldera_db_password" {
  description = "Caldera RDS 管理者パスワード (TF_VAR_caldera_db_password で注入)"
  type        = string
  sensitive   = true
}

variable "canyon_webhook_token" {
  description = "Falcon -> Canyon/Mesa HMAC署名シークレット (TF_VAR_canyon_webhook_token で注入)"
  type        = string
  sensitive   = true
}
