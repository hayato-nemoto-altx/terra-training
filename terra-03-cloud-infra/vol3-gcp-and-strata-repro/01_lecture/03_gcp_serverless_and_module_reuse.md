# 座学③：API Gateway / Cloud Functions / Pub/Sub と Terraform モジュールによる環境再現

## 1. GCP サーバーレスによる Public API アラート受付アーキテクチャ

AWS CloudWatch や GCP Cloud Monitoring、あるいは外部SaaSから届くクラウド監視イベント（`api_type: "cloud_public_api"`）を、サーバ管理不要でスケーラブルに受け止めるのが以下の3段サーバーレス構成です。

```text
[外部クラウド監視通知]
   │ HTTPS POST /v1/alerts (X-Terra-Signature & User-Agent)
   ▼
① [Google Cloud API Gateway]
   ・OpenAPI (Swagger) 仕様書で許可パス (/v1/alerts) と POST メソッド以外を入口で遮断
   ・バックエンドの Cloud Functions URL を隠蔽し、専用 Service Account 権限でのみ起動 (OIDC認証)
   ▼
② [Cloud Functions Gen2 (Python 3.11 / Falcon リレー)]
   ・Cloud Functions 単体は一般公開 (allUsers) にせず、API Gateway の SA からの起動のみ許可！
   ・HMAC-SHA256 署名検証・共通スキーマ正規化 (`api_type = "cloud_public_api"`) を実行
   ▼
③ [Cloud Pub/Sub Topic (Gale 中継) + Dead Letter Topic]
   ・正規化済みイベントを Pub/Sub トピックへ非同期 Publish し、即座に `202 Accepted` を応答
   ・下流ワーカー (Strata GKE Pod 等) が複数回処理失敗したメッセージは Dead Letter Topic へ隔離！
```

---

## 2. なぜ「コピペ」ではなく「Terraform Module（モジュール）」で環境再現するのか？

「既存の GCP プロジェクトで動いている Public API 環境を、次世代基盤 `Strata` の開発環境（`str-dev`）にも全く同じ構成で再現してほしい。検証が済んだら本番（`str-prd`）にも展開したい」——これが第4〜6コマで取り組む実践ミッションです。

もし `.tf` ファイルをフォルダごとに丸ごとコピペしてリソース名を書き換えるやり方をすると：
* 「API Gateway の OpenAPI パスを追加したのに、`str-dev` だけ直して `str-prd` に反映し忘れた」
* 「Pub/Sub の Dead Letter Topic 設定が片方の環境だけ抜けていた」
という環境間の構成ズレが必ず発生します。

### モジュール設計（Root Module と Child Module の分離）

```text
gcp_work/
├── modules/
│   └── public_api/          ◀ 【Child Module：金型】環境名やIDを一切ハードコードしない共通設計図
│       ├── variables.tf        (project_id, region, env, sys_prefix, max_delivery_attempts 等を受け取る)
│       ├── main.tf             (API GW + Cloud Functions Gen2 + Pub/Sub + DLQ + 最小権限SA を一括定義)
│       ├── openapi.yaml.tftpl  (API Gateway のルーティング定義テンプレート)
│       └── outputs.tf          (生成された gateway_url や pubsub_topic_name を外へ返す)
│
└── envs/
    ├── strata_dev/          ◀ 【Root Module ①：str-dev 再現環境】モジュールを呼び出し ZONAL SQL 等と結合
    │   └── main.tf             (module "public_api" { source = "../../modules/public_api" env = "dev" ... })
    └── strata_prd/          ◀ 【Root Module ②：str-prd 本番環境】同じ金型を env = "prd" + HA SQL で呼び出す！
        └── main.tf
```

この構造を作れるようになると、たった十数行の `module "public_api" { ... }` ブロックを書くだけで、複雑なサーバーレスパイプライン一式を新しい GCP プロジェクトへ数分で正確にクローン（再現）できるようになります！
