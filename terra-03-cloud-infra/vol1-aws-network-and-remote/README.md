# 【Course 3 / Vol.1】AWS基盤構築 ＆ 遠隔監視パイプライン（全6コマ）

ようこそ！このフォルダ（`vol1-aws-network-and-remote/`）は、`terra-03-cloud-infra` の **第1巻（Vol.1）** です。

中核・統合監視基盤 **`Mesa`（`msa`）** と2層DB **`Caldera`（`cld`）** が稼働する **AWS ネットワーク＆コンピューティング基盤（VPC / Subnet / Route Table / IGW / Security Group / EC2 / RDS）** をゼロから Terraform でコード構築し、さらにエージェント導入不可の顧客環境から障害メールや JSON を非同期で取り込む **`Gale`（S3 / SQS+DLQ）× `Falcon`（Lambda）遠隔監視パイプライン**、および自動架電・起票基盤 **`Raven`（`rvn`）の専用 VPC Peering 分離設計** までを一気通貫で実装します。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[クラウド（AWS / GCP）・VPC・サーバーレス・DB冗長化 の超入門ガイド](../docs/01_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.1のゴールと構築する AWS アーキテクチャ）](./00_intro/00_README.md)**
2. **座学編（手を動かす前に AWS ネットワーク境界とイベント駆動設計を掴もう）**
   - [2-1. AWS VPC（Subnet / Route Table / IGW）と Canyon 境界セキュリティ設計](./01_lecture/01_aws_vpc_and_canyon_security.md)
   - [2-2. Mesa EC2・Caldera RDS の多層防御 SG チェーンと VPC Peering による Raven 分離](./01_lecture/02_ec2_rds_and_least_privilege_sg.md)
   - [2-3. Gale（S3 / SQS+DLQ）× Falcon（Lambda）による遠隔監視イベント駆動アーキテクチャ](./01_lecture/03_gale_falcon_serverless_pipeline.md)
3. **[環境準備編（Terraform / LocalStack またはオフライン検証環境の準備）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 30〜45分 × 全6コマ）**
   - [第1コマ：Terraform × LocalStack で構築する VPC・Public/Private Subnet・Route Table・IGW（約35分）](./03_hands-on/01_aws_vpc_subnet_igw_rt.md)
   - [第2コマ：最小権限セキュリティグループ設計と EC2（Mesa AP）・RDS（Caldera）のコード構築（約35分）](./03_hands-on/02_security_group_and_ec2_rds.md)
   - [第3コマ：S3・SQS（＋DLQ）・Falcon Lambda の Terraform 構築とイベント疎通確認（約40分）](./03_hands-on/03_s3_sqs_dlq_and_falcon_lambda.md)
   - [第4コマ：【依頼作業】遠隔監視（VeritasMedia アラートメール/S3取込）の案件専用キュー追加（約40分）](./03_hands-on/04_remote_monitoring_tenant_onboarding.md)
   - [第5コマ：自動通知環境（Raven）用 VPC 分離・Peering ルート設計とヘッダ検問ルール定義（約35分）](./03_hands-on/05_vpc_peering_raven_isolation.md)
   - [第6コマ：Vol.1 総仕上げ演習（新規MSP顧客 AtlasCargo 向け遠隔監視パイプライン一式のIaC実装）（約45分）](./03_hands-on/06_vol1_capstone_mission.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
