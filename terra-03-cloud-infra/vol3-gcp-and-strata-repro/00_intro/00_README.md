# Vol.3 の目的と次世代基盤 Strata アーキテクチャ

企業グループ `Terra` の基盤技術チーム（`@platform-ops`）では、AWS 上の既存基盤 `Mesa` と並行して、コンテナワークロードやパブリッククラウドイベント（`api_type: "cloud_public_api"`）を柔軟にスケール処理するための次世代基盤 **`Strata`（3文字コード：`str`）** を Google Cloud 上に展開しています。

現場でよく起きる課題が、**「過去に先行構築された GCP Public API 環境がコンソール手作業やベタ書きコードで作られており、次世代基盤 `Strata` の開発環境（`str-dev`）や本番環境（`str-prd`）へ同じ構成を再現しようとすると設定漏れが頻発する」** という問題です。本巻ではこれを Terraform モジュール設計で美しく解決します。

---

## Vol.3 修了時の到達ゴール

1. **AWS と対比した Google Cloud コアインフラのセキュアな Terraform 実装**
   - カスタム Service Account を用いた GCE Ubuntu、パブリックアクセス強制遮断付きの Cloud Storage（GCS）、プライベートIP限定の Cloud SQL MySQL 8.0（`ZONAL` シングル vs `REGIONAL` マルチゾーンHA）を `hashicorp/google` プロバイダで記述できる。
   - AWS の `tags` に相当する GCP の **`labels`**（小文字英数字・ハイフン・アンダースコア規約）に Terra 必須5共通ラベル（`tenant`, `system`, `sys_code`, `env`, `managed_by`）を統一付与できる。
2. **GKE Autopilot クラスタと Datadog 監視 Pod のコード定義**
   - プライベートノード構成の GKE Autopilot クラスタを Terraform で定義し、その上で稼働するキュー処理ワーカー Deployment と Datadog Agent 監視設定（Secret 参照・リソース制限付き Kubernetes YAML）を設計できる。
3. **GCP サーバーレス Public API パイプラインのモジュール化と `Strata` 環境再現**
   - `API Gateway ➔ Cloud Functions (Gen2) ➔ Cloud Pub/Sub (+ Dead Letter Topic)` の非同期受付パイプラインを実装・ローカル実動検証できる。
   - 環境固有値を排除した再利用可能な `modules/public_api` モジュールを切り出し、`strata_dev`（コスト最適シングル構成）と `strata_prd`（高可用性・削除保護付き本番構成）を最小のコード差分で安全に再現できる。

---

## 演習で構築・再現する Google Cloud `Strata` アーキテクチャ

```text
[外部クラウド監視イベント (api_type: cloud_public_api)]
   │ HTTPS POST /v1/alerts (User-Agent 検問 + X-Terra-Signature HMAC署名)
   ▼
┌─────────────── Google Cloud Project: terra-strata-{dev|prd} ───────────────┐
│                                                                            │
│  📦 [Module: modules/public_api]  ◀── 既存 Public API 環境をモジュール再現！│
│   ├─ [API Gateway] (str-{env}-apigw-public) : OpenAPI 定義 & レート制限    │
│   ├─ [Cloud Functions Gen2] (flc-{env}-cf-publicapi) : 署名検証 & 正規化   │
│   └─ [Cloud Pub/Sub] (gal-{env}-pubsub-publicapi + Dead Letter Topic)      │
│                          │                                                 │
│                          ▼ (非同期 Pull / Push サブスクリプション)         │
│  ☸️ [GKE Autopilot Cluster] (str-{env}-gke01 / Private Nodes)              │
│   ├─ Worker Deployment (strata-queue-worker Pods)                          │
│   └─ Datadog Agent Monitoring (Secret経由 DD_API_KEY / Pod メトリクス収集) │
│                                                                            │
│  🖥️ [GCE Ubuntu] (str-{env}-gce01)  🗄️ [Cloud SQL MySQL 8.0] (str-{env}-sql01)
│  🪣 [Cloud Storage] (str-{env}-gcs)    ・dev/stg : ZONAL (シングル構成)    │
│                                        ・prd     : REGIONAL (マルチゾーンHA)│
└────────────────────────────────────────────────────────────────────────────┘
```

---

## 作業ディレクトリの注意

コマンドを実行する際は、必ずターミナルで **`cd vol3-gcp-and-strata-repro`** に移動した状態で作業してください（Vol.2 からの移動時は `cd ../vol3-gcp-and-strata-repro`）。
