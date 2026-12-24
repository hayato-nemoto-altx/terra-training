# ⚠️ 第2コマ改修用スターター：重大なセキュリティ違反が4箇所含まれています！
#   1. SSH(22) と MySQL(3306) が 0.0.0.0/0（インターネット全域）に開放されている
#   2. SG-to-SG 参照チェーン (ALB SG -> Mesa EAP SG -> Caldera RDS SG) が使われていない
#   3. RDS が publicly_accessible = true かつ未暗号化になっている
#   4. RDS の password が平文でハードコードされている

resource "aws_security_group" "insecure_all_sg" {
  name   = "insecure-open-sg"
  vpc_id = aws_vpc.mesa_core.id

  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port   = 3306
    to_port     = 3306
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_db_instance" "caldera_db01" {
  identifier          = "cld-dev-db01"
  engine              = "mysql"
  instance_class      = "db.t3.micro"
  allocated_storage   = 20
  username            = "admin"
  password            = "HardcodedPlainPassword123!"
  publicly_accessible = true
  storage_encrypted   = false
}
