# 第2コマ：最小権限セキュリティグループ設計と EC2（Mesa AP）・RDS（Caldera）のコード構築（約35分）

第1コマで作った3層ネットワークの上に、いよいよ境界検問 **`Canyon`（ALB SG）**・中核監視基盤 **`Mesa` 取込AP（EC2）**・2層データベース **`Caldera`（RDS MySQL）** を配置します！

初期スターター（`security_compute_starter.tf`）には、現場のコードレビューで一発却下される **「SSH `22` や DB `3306` の `0.0.0.0/0` 開放」「RDS の `publicly_accessible = true`」「DB パスワードの直書き」** が入っています。これらを **SG-to-SG 参照チェーン** と `sensitive` 変数注入で堅牢化しましょう！

---

## Step 1. 作業ブランチを切り、脆弱な初期コードをリンターで診断する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol1-sg-ec2-rds

cp 05_playground/terraform_aws/security_compute_starter.tf aws_work/security_and_compute.tf
```

監査リンターを `--mode compute` で走らせてみます。

```bash
python3 05_playground/scripts/inspect_aws_terraform.py   --mode compute   --dir aws_work
```

重大なセキュリティ指摘がズラリと検出されました！

---

## Step 2. SG 参照チェーン（`ALB ➔ Mesa EC2 ➔ Caldera RDS`）と非公開暗号化 RDS を実装する

VS Code で `aws_work/security_and_compute.tf` を開き、以下の多層防御コードに書き換えて保存しましょう。

1. **`cny_alb_sg`（境界 ALB 用）**：許可送信元リスト `var.allowed_edge_cidrs`（拠点・監視SaaS IP帯のみ、`0.0.0.0/0` 不使用）からの **`443/tcp`** だけを許可。
2. **`msa_eap_sg`（Mesa 取込AP EC2 用）**：`cny_alb_sg` を持つロードバランサからの **`8081/tcp`** だけを **`security_groups = [aws_security_group.cny_alb_sg.id]`** で許可（SSH `22` は外部開放ゼロ！）。
3. **`cld_rds_sg`（Caldera DB 用）**：`msa_eap_sg` を持つ AP サーバからの **`3306/tcp`** だけを **`security_groups = [aws_security_group.msa_eap_sg.id]`** で許可。
4. **EC2 ＆ RDS 配置**：EC2 は `private_app_1a` へ、RDS は `private_db_1a`/`1c` を束ねた `aws_db_subnet_group` へ配置し、**`publicly_accessible = false`**・**`storage_encrypted = true`**・環境変数 `var.caldera_db_password` 参照を徹底する。

```hcl
# 1. Canyon 境界 ALB 用 Security Group (許可グローバルIPからの HTTPS 443 のみ受付)
resource "aws_security_group" "cny_alb_sg" {
  name        = "cny-${var.env}-alb-sg01"
  description = "Canyon Edge ALB SG: allow 443 only from trusted webhook/office CIDRs"
  vpc_id      = aws_vpc.mesa_core.id

  ingress {
    description = "HTTPS from trusted source CIDRs"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = var.allowed_edge_cidrs
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(local.core_tags, {
    Name     = "cny-${var.env}-alb-sg01"
    system   = "canyon"
    sys_code = "cny"
  })
}

# 2. Mesa 取込AP (EC2) 用 Security Group (Canyon ALB SG からの 8081/tcp のみ許可！)
resource "aws_security_group" "msa_eap_sg" {
  name        = "msa-${var.env}-eap-sg01"
  description = "Mesa Ingest AP SG: allow 8081 strictly from Canyon ALB SG"
  vpc_id      = aws_vpc.mesa_core.id

  ingress {
    description     = "HTTP 8081 from Canyon ALB SG only"
    from_port       = 8081
    to_port         = 8081
    protocol        = "tcp"
    security_groups = [aws_security_group.cny_alb_sg.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(local.core_tags, {
    Name = "msa-${var.env}-eap-sg01"
  })
}

# 3. Caldera 2層DB (RDS) 用 Security Group (Mesa AP SG からの 3306/tcp のみ許可！)
resource "aws_security_group" "cld_rds_sg" {
  name        = "cld-${var.env}-rds-sg01"
  description = "Caldera DB SG: allow 3306 strictly from Mesa EAP SG"
  vpc_id      = aws_vpc.mesa_core.id

  ingress {
    description     = "MySQL 3306 from Mesa EAP SG only"
    from_port       = 3306
    to_port         = 3306
    protocol        = "tcp"
    security_groups = [aws_security_group.msa_eap_sg.id]
  }

  tags = merge(local.core_tags, {
    Name     = "cld-${var.env}-rds-sg01"
    system   = "caldera"
    sys_code = "cld"
  })
}

# 4. Mesa 取込AP EC2 インスタンス (Private App Subnet 配置・IMDSv2 強制)
resource "aws_instance" "msa_eap01" {
  ami                         = var.ubuntu_ami_id
  instance_type               = "t3.small"
  subnet_id                   = aws_subnet.private_app_1a.id
  vpc_security_group_ids      = [aws_security_group.msa_eap_sg.id]
  associate_public_ip_address = false

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }

  tags = merge(local.core_tags, {
    Name = "msa-${var.env}-eap01"
  })
}

# 5. Caldera 2層DB サブネットグループ ＆ RDS インスタンス (Private DB Subnet 配置・非公開・暗号化)
resource "aws_db_subnet_group" "caldera_db_subgrp" {
  name       = "cld-${var.env}-db-subgrp01"
  subnet_ids = [aws_subnet.private_db_1a.id, aws_subnet.private_db_1c.id]

  tags = merge(local.core_tags, {
    Name     = "cld-${var.env}-db-subgrp01"
    system   = "caldera"
    sys_code = "cld"
  })
}

resource "aws_db_instance" "caldera_db01" {
  identifier             = "cld-${var.env}-db01"
  engine                 = "mysql"
  engine_version         = "8.0"
  instance_class         = "db.t3.micro"
  allocated_storage      = 20
  db_name                = "event_db"
  username               = "caldera_admin"
  password               = var.caldera_db_password
  db_subnet_group_name   = aws_db_subnet_group.caldera_db_subgrp.name
  vpc_security_group_ids = [aws_security_group.cld_rds_sg.id]

  publicly_accessible = false
  storage_encrypted   = true
  multi_az            = var.env == "prd" ? true : false
  skip_final_snapshot = true

  tags = merge(local.core_tags, {
    Name     = "cld-${var.env}-db01"
    system   = "caldera"
    sys_code = "cld"
  })
}
```

---

## Step 3. 多層防御リンター検査を通過させて PR セルフマージする！

```bash
python3 05_playground/scripts/inspect_aws_terraform.py   --mode compute   --dir aws_work
```

`✅ PASS` を確認したらコミット＆プッシュし、GitHub PR でセルフレビュー＆マージします。

```bash
git status
git add aws_work/security_and_compute.tf
git commit -m "Course 3 Vol.1 第2コマ：SG参照チェーン(ALB->Mesa->Caldera)と非公開RDSを構築"
git push -u origin feature/c3vol1-sg-ec2-rds
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
