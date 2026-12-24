# 00. Course 3 学習ガイド（マルチクラウド構成と無料ローカル検証環境の進め方）

このドキュメントでは、Course 3（`terra-03-cloud-infra`）で構築・保守する AWS ＆ Google Cloud のインフラ全体像と、クラウド課金を発生させずに手元のPCで安全に検証する手順を整理します。

---

## 1. Terra 全体構成図における Course 3（Vol.1〜Vol.3）の担当領域

```text
==================== [AWS Region: ap-northeast-1 (Vol.1 & Vol.2)] ====================

  [インターネット / 監視発信元]
     │  ① HTTPS (443/tcp: 許可拠点・SaaS IP のみ)        ② 障害通知メール / S3直送
     ▼                                                    ▼
┌─ Mesa Core VPC (10.10.0.0/16) ──────────────────┐   ┌─ Gale & Falcon サーバーレス領域 ─┐
│  [Public Subnet]  Canyon ALB (cny-*-alb01)      │   │  Gale S3 (gal-*-s3-raw)          │
│         │ (SG参照チェーン: 8081/tcp のみ許可)   │   │    └─▶ 案件別 SQS + DLQ          │
│  [Private App]    Mesa 取込AP / Engine (EC2)    │◀──┼─────── Falcon Lambda (flc)       │
│         │ (SG参照チェーン: 3306/tcp のみ許可)   │   │        ・メール/JSON正規化       │
│  [Private DB]     Caldera 2層DB (Aurora/RDS)    │   │        ・欠落 api_type 補完      │
└─────────┼───────────────────────────────────────┘   │        ・DBメンテ明け一括再連携  │
          │ ③ VPC Peering (10.10/16 ◀══▶ 10.20/16)   └──────────────────────────────────┘
          ▼   ※通知ポート(8443/tcp)のみ最小権限許可
┌─ Raven Notification VPC (10.20.0.0/16) ─────────┐
│  [Private App]    Raven 自動通知エンジン (rvn)  │──▶ Twilio架電 / SES / Redmine / Backlog
└─────────────────────────────────────────────────┘

=================== [Google Cloud: asia-northeast1 (Vol.3)] ===================
┌─ Strata Next-Gen Platform (str-dev / str-prd) ──────────────────────────────┐
│  ・API Gateway ➔ Cloud Functions ➔ Pub/Sub (Public API 受付環境のコード再現)│
│  ・GKE Autopilot (ワーカーPod + Datadog Agent Pod) / GCE Ubuntu / GCS       │
│  ・Cloud SQL MySQL (str-dev: シングル構成 / str-prd: マルチゾーンHA構成)    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. クレジットカード不要・課金リスクゼロの2段階検証アプローチ

パブリッククラウド（AWS / GCP）の個人アカウントを教材用に作らせると、「NAT Gateway や RDS、GKE クラスタの `destroy` 忘れで月末に数万円の請求が来る」「誤ってアクセスキーを GitHub に Push して不正利用される」といった事故が後を絶ちません。そのため本コースでは以下の構成を採用しています。

1. **Terraform HCL 静的アーキテクチャ＆セキュリティ監査リンター（全環境共通・必須）**
   - 各巻の `05_playground/scripts/inspect_*.py` が、あなたが書いた `.tf` コードの構文・リソース間参照・CIDR重複・Security Group 最小権限チェーン・SQS DLQ 設定・IAM ワイルドカード禁止・Terra 必須5共通タグを厳密に検査します。
2. **LocalStack（Docker 利用可能環境）＆ Python 標準ライブラリ動作シミュレータ（制限PC環境）**
   - **Docker が使える方**：`docker compose -f 05_playground/docker-compose.localstack.yml up -d` を実行すると、手元の `localhost:4566` に擬似 AWS API（LocalStack Community 版）が立ち上がり、本物の `terraform init / plan / apply` を無料で流せます。
   - **社内PC制限で Docker や Terraform CLI が使えない方**：同梱のローカルイベント駆動シミュレータ（`simulate_gale_falcon_pipeline.py` 等）が S3 ➔ 案件別 SQS（＋DLQ 退避）➔ `Falcon` Lambda ➔ `Canyon`/`Mesa` 連携を Python 3 標準ライブラリだけで忠実に実動テストします。

---

## 3. リポジトリ運用ルール（全コース共通）

* GitHub 上で必ず **`Private`（非公開）** の自分専用リポジトリ（例：`my-terra-03-cloud-infra`）を作成して進めます。
* コマンド実行前に必ず対象巻フォルダ（例：`cd vol1-aws-network-and-remote`）へ移動します（サブフォルダ内での `git init` は厳禁です）。
* `.tfstate`・`.terraform/`・`.env` がコミット対象に含まれていないことを毎回 `git status` と GitHub PR の `Files changed` でセルフレビューしてからセルフマージしてください。
