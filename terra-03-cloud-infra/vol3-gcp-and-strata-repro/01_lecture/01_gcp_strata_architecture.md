# 座学①：Google Cloud 上の次世代基盤 Strata（dev / stg / prd）全体アーキテクチャ

AWS（Vol.1・Vol.2）を経験したエンジニアが Google Cloud（GCP）の Terraform コードを書くとき、最初に以下の **5つの構造の違い** を押さえておくと混乱が一気になくなります。

---

## 1. AWS と Google Cloud のコア概念対比表

| 領域 | AWS（`Mesa` 中核基盤） | Google Cloud（`Strata` 次世代基盤） | Terraform 実装上の重要な違い |
| :--- | :--- | :--- | :--- |
| **アカウント境界** | AWS Account | **GCP Project**（例：`terra-strata-dev`, `terra-strata-prd`） | GCP はプロジェクト単位で課金・API有効化・IAM が綺麗に分離されるため、`dev` と `prd` でプロジェクト自体を分けるのが標準です。 |
| **VPC とサブネット** | VPC＝リージョン単位<br>Subnet＝**AZ（ゾーン）単位** | VPC＝**グローバル単位**<br>Subnet＝**リージョン単位** | GCP のサブネット（例：`asia-northeast1`）は1つ作るだけで東京リージョン内の全ゾーン（`-a`, `-b`, `-c`）から共通利用できます！（`auto_create_subnetworks = false` のカスタムモードで作るのが鉄則です。） |
| **ファイアウォール** | Security Group（インスタンス/ENI に紐づく） | **VPC Firewall Rules**（VPC 全体に定義し **Target Service Account** または **Network Tags** で適用先を絞る） | `source_ranges = ["0.0.0.0/0"]` で `22` や `3306` を開けない原則は AWS と全く同じです。 |
| **マシン権限付与** | IAM Role ＋ Instance Profile | **Service Account（SA）** | デフォルトの Compute Engine SA は権限が広すぎる（Editor 相当になる場合がある）ため、必ず **用途別のカスタム Service Account** を作成して最小ロールだけを付与します。 |
| **共通タグ付け** | **`tags = { ... }`** | **`labels = { ... }`** | GCP ではリソース管理用の Key-Value を **`labels`** と呼びます（GCE の `tags = ["..."]` はファイアウォール識別用の単なる文字列リストなので混同注意！）。 |

---

## 2. GCP `labels` における Terra 必須5共通ラベル規約

Google Cloud の `labels` には「キーも値も **すべて小文字英数字・アンダースコア `_`・ハイフン `-` のみ**（大文字禁止）」という厳格なクラウド仕様があります。
私たちが策定した Terra 命名マスター台帳は最初からすべて小文字で統一しているため、そのまま GCP の `labels` に100%適合します！

```hcl
locals {
  strata_labels = {
    tenant     = "platform"
    system     = "strata"
    sys_code   = "str"
    env        = var.env          # "dev" / "stg" / "prd"
    managed_by = "terraform"
  }
}
```
（※ Cloud SQL `google_sql_database_instance` のみ、プロバイダ仕様で `settings { user_labels = local.strata_labels }` という属性名になります。第1コマで実際に体験します！）
