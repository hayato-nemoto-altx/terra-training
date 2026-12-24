# ⚠️ 第1コマ改修用スターター：Public Subnet 1a のみで、マルチAZ・Private App/DB Subnet・Private Route Table が未実装です！
locals {
  core_tags = {
    tenant     = "platform"
    system     = "mesa"
    sys_code   = "msa"
    env        = var.env
    managed_by = "terraform"
  }
}

resource "aws_vpc" "mesa_core" {
  cidr_block = var.mesa_vpc_cidr
  tags       = local.core_tags
}

resource "aws_subnet" "public_1a" {
  vpc_id                  = aws_vpc.mesa_core.id
  cidr_block              = "10.10.1.0/24"
  availability_zone       = "${var.aws_region}a"
  map_public_ip_on_launch = true
  tags                    = local.core_tags
}
