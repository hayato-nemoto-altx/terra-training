# Vol.1：AWS基盤構築 ＆ 遠隔監視パイプライン（全6コマ）

> **[SKELETON / TODO]** このファイルは構成確認用のプレースホルダーです。後続ステップで本文を執筆します。

## 概要
- terra-03-cloud-infra / vol1-aws-network-and-remote の目次ページです。

## 収録予定トピック
- `03_hands-on/01_aws_vpc_subnet_igw_rt.md` : 第1コマ：Terraform × LocalStack で構築する VPC・Public/Private Subnet・Route Table・IGW
- `03_hands-on/02_security_group_and_ec2_rds.md` : 第2コマ：最小権限セキュリティグループ設計と EC2（Mesa AP）・RDS（Caldera）のコード構築
- `03_hands-on/03_s3_sqs_dlq_and_falcon_lambda.md` : 第3コマ：S3・SQS（＋DLQ）・Falcon Lambda の Terraform 構築とイベント疎通確認
- `03_hands-on/04_remote_monitoring_tenant_onboarding.md` : 第4コマ：【依頼作業】遠隔監視（VeritasMedia アラートメール/S3取込）の案件専用キュー追加
- `03_hands-on/05_vpc_peering_raven_isolation.md` : 第5コマ：自動通知環境（Raven）用 VPC 分離・Peering ルート設計とヘッダ検問ルール定義
- `03_hands-on/06_vol1_capstone_mission.md` : 第6コマ：Vol.1 総仕上げ演習（新規MSP顧客向け遠隔監視パイプライン一式のIaC実装）
