# Course 3 / Vol.1 総仕上げ演習 AWS基盤・遠隔監視設計レポート

- **実施日**：2026-MM-DD
- **作業ブランチ**：`feature/c3vol1-capstone-atlascargo`

---

## 1. AWS マルチAZ 3層ネットワークと SG-to-SG 多層防御設計

- **Public / Private サブネット分離と SG 参照チェーンのメリット**：
  - TODO: Private Route Table から IGW ルートを排除した理由と、IP ではなく Security Group ID (`cny_alb_sg -> msa_eap_sg -> cld_rds_sg`) で通信許可を繋ぐメリットを記載してください

---

## 2. Gale × Falcon 遠隔監視パイプラインと案件別キュー分離

- **案件専用 SQS 分離・DLQ・S3 Notification 単一化の設計理由**：
  - TODO: `VeritasMedia` (`vrt`) と `AtlasCargo` (`atc`) のキューを分ける理由（ノイジーネイバー対策）、DLQ と `visibility_timeout=180s` の役割、および `aws_s3_bucket_notification` を1リソースに統合する理由を記載してください

---

## 3. Raven 自動通知 VPC Peering 分離と機密保護確認

- **双方向ルート設計と PR 機密チェック結果**：
  - TODO: VPC Peering で非重複 CIDR と往復2本の `aws_route` が必要な理由、および `.env` / `.tfstate` が Git に含まれていないことの確認結果を記載してください
