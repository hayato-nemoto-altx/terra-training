# 第1コマ：Terraform × LocalStack で構築する VPC・Public/Private Subnet・Route Table・IGW（約35分）

いよいよ Course 3（クラウドインフラ構築編）の実践スタートです！
第1コマでは、統合監視基盤 **`Mesa`（`msa`）**・境界検問 **`Canyon`（`cny`）**・2層DB **`Caldera`（`cld`）** を収容する AWS ネットワーク基盤（VPC `10.10.0.0/16`）を Terraform でコード構築します。

スターターの `network.tf` には「Private Subnet がまだ存在せず、しかも Route Table の関連付けが漏れている」という未完成箇所があります。マルチAZ（`1a` / `1c`）の3層サブネット構成（Public / Private App / Private DB）を完成させましょう！

---

## Step 1. 作業ブランチを切り、Terraform AWS スターターを `aws_work/` に準備する

`vol1-aws-network-and-remote` 直下にいることを確認してブランチを作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol1-aws-vpc-network

mkdir -p aws_work
cp 05_playground/terraform_aws/versions.tf aws_work/
cp 05_playground/terraform_aws/providers.tf aws_work/
cp 05_playground/terraform_aws/variables.tf aws_work/
cp 05_playground/terraform_aws/network.tf aws_work/
```

まずはコピー直後の状態で、同梱の AWS Terraform 設計＆セキュリティ監査リンターを実行してみましょう！

```bash
python3 05_playground/scripts/inspect_aws_terraform.py   --mode network   --dir aws_work
```

未完成ポイント（Private App / DB サブネット不足、Private Route Table 未分離など）が表示されました。

---

## Step 2. マルチAZ 3層サブネット・IGW・Public/Private Route Table を実装する

VS Code で `aws_work/network.tf` を開き、以下のネットワーク構成を完成させて保存しましょう。

* **VPC**：`10.10.0.0/16`（`Name = "msa-${var.env}-vpc01"`、`enable_dns_support = true`、`enable_dns_hostnames = true`）
* **Public Subnet（`1a`: `10.10.1.0/24`, `1c`: `10.10.2.0/24`）**：`Canyon` ALB 用。Internet Gateway（`igw`）への `0.0.0.0/0` ルートを持つ **Public Route Table** を紐づける（セキュリティのため `map_public_ip_on_launch = false`）。
* **Private App Subnet（`1a`: `10.10.11.0/24`, `1c`: `10.10.12.0/24`）**：`Mesa` 取込AP・Engine（EC2）用。**IGW へのルートを持たない Private Route Table** を紐づける。
* **Private DB Subnet（`1a`: `10.10.21.0/24`, `1c`: `10.10.22.0/24`）**：`Caldera` RDS 用。同じく **Private Route Table** を紐づける。

```hcl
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
  cidr_block           = var.mesa_vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(local.core_tags, {
    Name = "msa-${var.env}-vpc01"
  })
}

resource "aws_internet_gateway" "mesa_igw" {
  vpc_id = aws_vpc.mesa_core.id

  tags = merge(local.core_tags, {
    Name = "msa-${var.env}-igw01"
  })
}

# --- Public Subnets (Canyon Edge ALB Tier: Multi-AZ 1a / 1c) ---
resource "aws_subnet" "public_1a" {
  vpc_id                  = aws_vpc.mesa_core.id
  cidr_block              = "10.10.1.0/24"
  availability_zone       = "${var.aws_region}a"
  map_public_ip_on_launch = false

  tags = merge(local.core_tags, {
    Name = "cny-${var.env}-pub-sub1a"
    tier = "public"
  })
}

resource "aws_subnet" "public_1c" {
  vpc_id                  = aws_vpc.mesa_core.id
  cidr_block              = "10.10.2.0/24"
  availability_zone       = "${var.aws_region}c"
  map_public_ip_on_launch = false

  tags = merge(local.core_tags, {
    Name = "cny-${var.env}-pub-sub1c"
    tier = "public"
  })
}

# --- Private App Subnets (Mesa Ingest AP & Engine Tier: Multi-AZ 1a / 1c) ---
resource "aws_subnet" "private_app_1a" {
  vpc_id                  = aws_vpc.mesa_core.id
  cidr_block              = "10.10.11.0/24"
  availability_zone       = "${var.aws_region}a"
  map_public_ip_on_launch = false

  tags = merge(local.core_tags, {
    Name = "msa-${var.env}-app-sub1a"
    tier = "private_app"
  })
}

resource "aws_subnet" "private_app_1c" {
  vpc_id                  = aws_vpc.mesa_core.id
  cidr_block              = "10.10.12.0/24"
  availability_zone       = "${var.aws_region}c"
  map_public_ip_on_launch = false

  tags = merge(local.core_tags, {
    Name = "msa-${var.env}-app-sub1c"
    tier = "private_app"
  })
}

# --- Private DB Subnets (Caldera 2-Tier Aurora/RDS Tier: Multi-AZ 1a / 1c) ---
resource "aws_subnet" "private_db_1a" {
  vpc_id                  = aws_vpc.mesa_core.id
  cidr_block              = "10.10.21.0/24"
  availability_zone       = "${var.aws_region}a"
  map_public_ip_on_launch = false

  tags = merge(local.core_tags, {
    Name = "cld-${var.env}-db-sub1a"
    tier = "private_db"
  })
}

resource "aws_subnet" "private_db_1c" {
  vpc_id                  = aws_vpc.mesa_core.id
  cidr_block              = "10.10.22.0/24"
  availability_zone       = "${var.aws_region}c"
  map_public_ip_on_launch = false

  tags = merge(local.core_tags, {
    Name = "cld-${var.env}-db-sub1c"
    tier = "private_db"
  })
}

# --- Route Tables & Explicit Subnet Associations ---
resource "aws_route_table" "public_rt" {
  vpc_id = aws_vpc.mesa_core.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.mesa_igw.id
  }

  tags = merge(local.core_tags, {
    Name = "cny-${var.env}-pub-rt01"
  })
}

resource "aws_route_table_association" "pub_1a" {
  subnet_id      = aws_subnet.public_1a.id
  route_table_id = aws_route_table.public_rt.id
}

resource "aws_route_table_association" "pub_1c" {
  subnet_id      = aws_subnet.public_1c.id
  route_table_id = aws_route_table.public_rt.id
}

# Private Route Table: IGW への 0.0.0.0/0 ルートを持たず外部からの直接侵入を構造的に遮断する
resource "aws_route_table" "private_rt" {
  vpc_id = aws_vpc.mesa_core.id

  tags = merge(local.core_tags, {
    Name = "msa-${var.env}-priv-rt01"
  })
}

resource "aws_route_table_association" "app_1a" {
  subnet_id      = aws_subnet.private_app_1a.id
  route_table_id = aws_route_table.private_rt.id
}

resource "aws_route_table_association" "app_1c" {
  subnet_id      = aws_subnet.private_app_1c.id
  route_table_id = aws_route_table.private_rt.id
}

resource "aws_route_table_association" "db_1a" {
  subnet_id      = aws_subnet.private_db_1a.id
  route_table_id = aws_route_table.private_rt.id
}

resource "aws_route_table_association" "db_1c" {
  subnet_id      = aws_subnet.private_db_1c.id
  route_table_id = aws_route_table.private_rt.id
}
```

---

## Step 3. アーキテクチャ監査リンター（＋任意で LocalStack apply）を実行して PR マージ！

```bash
python3 05_playground/scripts/inspect_aws_terraform.py   --mode network   --dir aws_work
```
> *(※LocalStack コンテナを起動している方は、`set -a && source .env && set +a && terraform -chdir=aws_work init && terraform -chdir=aws_work apply -auto-approve -state=tmp_out/aws_dev.tfstate` で実際に VPC と6サブネットを作成できます！)*

`✅ PASS` を確認したら、`git status` で `.env` や `tmp_out/` が含まれていないことを確かめてコミット＆PRセルフマージを行います。

```bash
git status
git add aws_work/*.tf
git commit -m "Course 3 Vol.1 第1コマ：Mesa Core VPC マルチAZ 3層サブネットと Route Table 分離を構築"
git push -u origin feature/c3vol1-aws-vpc-network
```
（※GitHub で PR マージ後、`git checkout main && git pull origin main` で同期します。）
