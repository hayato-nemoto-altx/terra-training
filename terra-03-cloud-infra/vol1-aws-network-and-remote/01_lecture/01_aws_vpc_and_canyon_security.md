# 座学①：AWS VPC（Subnet / Route Table / IGW）と Canyon 境界セキュリティ設計

## 1. 「名前が Private Subnet」なだけではプライベートにならない！

AWS でネットワークを設計するとき、初学者が一番誤解しやすいのが **「Public Subnet と Private Subnet の違いを決めるのは、サブネットの名前ではなく『紐づいている Route Table（ルートテーブル）に Internet Gateway（IGW）へのルートがあるかどうか』である」** という点です。

```text
┌─────────────────── Mesa Core VPC: 10.10.0.0/16 (msa-dev-vpc01) ───────────────────┐
│                                                                                   │
│  [Internet Gateway (igw)] ◀══ 0.0.0.0/0 ルートを持つのが Public Route Table！     │
│         ▲                                                                         │
│         ├── Public Subnet 1a (10.10.1.0/24)  : Canyon ALB (cny-dev-alb01)         │
│         └── Public Subnet 1c (10.10.2.0/24)  : Canyon ALB (マルチAZ冗長)          │
│                                                                                   │
│  --- ここから下は IGW への直接ルートを持たない Private Route Table (外部直結不可) --- │
│                                                                                   │
│         ├── Private App Subnet 1a (10.10.11.0/24) : Mesa 取込AP / Engine (EC2)    │
│         ├── Private App Subnet 1c (10.10.12.0/24) : Mesa 取込AP / Engine (EC2)    │
│         ├── Private DB Subnet 1a  (10.10.21.0/24) : Caldera Primary DB (RDS)      │
│         └── Private DB Subnet 1c  (10.10.22.0/24) : Caldera Standby/Replica (RDS) │
└───────────────────────────────────────────────────────────────────────────────────┘
```

### ネットワーク設計の3つの鉄則
1. **マルチAZ（Availability Zone）配置**：データセンター1棟の電源・通信障害で監視基盤全体が止まらないよう、ALB や RDS サブネットグループは必ず `ap-northeast-1a` と `ap-northeast-1c` の2つ以上の独立した AZ にまたがって配置します。
2. **`map_public_ip_on_launch = false` の徹底**：Private Subnet はもちろん、Public Subnet であっても EC2 インスタンスに無造作にパブリックIPを自動付与しない（外部公開窓口は `Canyon` の ALB / API Gateway に一本化する）設定が安全です。
3. **CIDR ブロックの計画的確保**：将来別 VPC（第5コマで作る自動通知 `Raven` 用 VPC：`10.20.0.0/16`）と **VPC Peering** で繋ぐ際、もし両方ともデフォルト感覚で `10.0.0.0/16` にしてしまっていると **IP帯が重複して絶対に Peering 接続できません**。最初から第2オクテット（`10.10.x.x` vs `10.20.x.x`）を分けて設計します。
