# ⚠️ 第5コマ改修用スターター：VPC Peering が通信不能になる典型ミスが含まれています！
#   1. Raven VPC の cidr_block が Mesa VPC と同じ "10.10.0.0/16"（CIDR重複でPeering不可）
#   2. 往路ルートしかなく、復路（Raven RT -> Mesa CIDR）の aws_route が欠落している

resource "aws_vpc" "raven_notify" {
  cidr_block = "10.10.0.0/16"
}

resource "aws_vpc_peering_connection" "mesa_to_raven" {
  vpc_id      = aws_vpc.mesa_core.id
  peer_vpc_id = aws_vpc.raven_notify.id
  auto_accept = true
}

resource "aws_route" "mesa_to_raven_route" {
  route_table_id            = aws_route_table.private_rt.id
  destination_cidr_block    = "10.20.0.0/16"
  vpc_peering_connection_id = aws_vpc_peering_connection.mesa_to_raven.id
}
