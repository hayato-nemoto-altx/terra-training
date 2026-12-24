# 第5コマ：自動通知環境（Raven）用 VPC 分離・Peering ルート設計とヘッダ検問ルール定義（約35分）

第5コマでは、夜間自動電話架電（Twilio）や顧客別チケット自動起票（Redmine / Backlog）を実行する自動通知ワーカー **`Raven`（`rvn`）** を、中核 `Mesa` VPC（`10.10.0.0/16`）とは独立した **専用 VPC（`10.20.0.0/16`）** として構築し、**VPC Peering の双方向ルーティング** と **Twilio コールバック署名ヘッダ検問ポリシー** を設計します！

---

## Step 1. 作業ブランチを切り、片道ルート欠落スターターを診断する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol1-raven-vpc-peering

cp 05_playground/terraform_aws/peering_raven_starter.tf aws_work/raven_vpc_peering.tf
```

まずは初期ファイルをリンターにかけてみましょう！

```bash
python3 05_playground/scripts/inspect_aws_terraform.py   --mode peering   --dir aws_work
```

実務の VPC Peering トラブルで一番多いミスが見つかりました！
1. **`Raven` VPC の CIDR が `10.10.0.0/16`（`Mesa` VPC と重複！）** になっており Peering 不可。
2. **復路ルート（`Raven` ➔ `Mesa` の `aws_route`）が書き忘れられている** ため、パケットが行きっぱなしで TCP ハンドシェイクが成立しない。
3. `Raven` の Security Group が VPC 全体や外部へ広く開きすぎている。

---

## Step 2. 非重複 CIDR（`10.20.0.0/16`）・双方向 Peering ルート・検問ポリシーを実装する

VS Code で `aws_work/raven_vpc_peering.tf` を開き、以下の構成に修正して保存します。

```hcl
locals {
  raven_tags = {
    tenant     = "platform"
    system     = "raven"
    sys_code   = "rvn"
    env        = var.env
    managed_by = "terraform"
  }
}

# 1. Raven 自動通知専用 VPC (Mesa 10.10.0.0/16 と重複しない 10.20.0.0/16)
resource "aws_vpc" "raven_notify" {
  cidr_block           = var.raven_vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(local.raven_tags, {
    Name = "rvn-${var.env}-vpc01"
  })
}

resource "aws_subnet" "raven_private_1a" {
  vpc_id                  = aws_vpc.raven_notify.id
  cidr_block              = "10.20.11.0/24"
  availability_zone       = "${var.aws_region}a"
  map_public_ip_on_launch = false

  tags = merge(local.raven_tags, {
    Name = "rvn-${var.env}-app-sub1a"
    tier = "private_app"
  })
}

resource "aws_route_table" "raven_private_rt" {
  vpc_id = aws_vpc.raven_notify.id

  tags = merge(local.raven_tags, {
    Name = "rvn-${var.env}-priv-rt01"
  })
}

resource "aws_route_table_association" "raven_app_1a" {
  subnet_id      = aws_subnet.raven_private_1a.id
  route_table_id = aws_route_table.raven_private_rt.id
}

# 2. Mesa Core VPC <===> Raven Notification VPC Peering Connection
resource "aws_vpc_peering_connection" "mesa_to_raven" {
  vpc_id      = aws_vpc.mesa_core.id
  peer_vpc_id = aws_vpc.raven_notify.id
  auto_accept = true

  tags = merge(local.raven_tags, {
    Name = "msa-to-rvn-${var.env}-pcx01"
  })
}

# 往路ルート: Mesa Private RT -> Raven VPC (10.20.0.0/16)
resource "aws_route" "mesa_to_raven_route" {
  route_table_id            = aws_route_table.private_rt.id
  destination_cidr_block    = var.raven_vpc_cidr
  vpc_peering_connection_id = aws_vpc_peering_connection.mesa_to_raven.id
}

# 復路ルート: Raven Private RT -> Mesa VPC (10.10.0.0/16) ★これを忘れると通信できない！
resource "aws_route" "raven_to_mesa_route" {
  route_table_id            = aws_route_table.raven_private_rt.id
  destination_cidr_block    = var.mesa_vpc_cidr
  vpc_peering_connection_id = aws_vpc_peering_connection.mesa_to_raven.id
}

# 3. Raven 自動通知ワーカー用 SG: Mesa App Subnet (10.10.11.0/24, 10.10.12.0/24) からの 8443/tcp のみ許可
resource "aws_security_group" "rvn_notifier_sg" {
  name        = "rvn-${var.env}-notifier-sg01"
  description = "Allow internal notification trigger 8443 strictly from Mesa Private App Subnets"
  vpc_id      = aws_vpc.raven_notify.id

  ingress {
    description = "HTTPS 8443 from Mesa Engine private subnets via VPC Peering"
    from_port   = 8443
    to_port     = 8443
    protocol    = "tcp"
    cidr_blocks = ["10.10.11.0/24", "10.10.12.0/24"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(local.raven_tags, {
    Name = "rvn-${var.env}-notifier-sg01"
  })
}
```

あわせて、外部からの架電応答コールバック（Twilio ➔ `Canyon` ➔ `Raven`）で適用するヘッダ検問ルール定義を `configs/raven_callback_guard.json` として明文化します。

```bash
mkdir -p configs
cat << 'EOF' > configs/raven_callback_guard.json
{
  "target_service": "raven",
  "sys_code": "rvn",
  "peering_internal_port": 8443,
  "callback_security_policy": {
    "require_https": true,
    "allowed_user_agent_prefixes": ["TwilioProxy/"],
    "required_signature_header": "X-Twilio-Signature",
    "signature_algorithm": "HMAC-SHA1-TWILIO-SPEC",
    "reject_status_code_on_mismatch": 403
  }
}
EOF
```

---

## Step 3. 双方向 Peering ＆ 検問ルール検査を通過させて PR セルフマージする！

```bash
python3 05_playground/scripts/inspect_aws_terraform.py   --mode peering   --dir aws_work   --guard-config configs/raven_callback_guard.json
```

`✅ PASS` を確認したらコミット＆プッシュし、PR セルフマージを行います。

```bash
git status
git add aws_work/raven_vpc_peering.tf configs/raven_callback_guard.json
git commit -m "Course 3 Vol.1 第5コマ：Raven 自動通知VPC分離・双方向Peeringルート・署名検問定義を実装"
git push -u origin feature/c3vol1-raven-vpc-peering
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
