# 座学①：Datadog Provider v4 の環境変数認証と default_tags 設計

## 1. なぜ Terraform には「2本の鍵（API Key と Application Key）」が必要なのか？

Vol.1 のログ送信や Agent 稼働では `DD_API_KEY` の1本だけを使いましたが、Terraform で Datadog リソースを作成・更新・削除するには **`DD_API_KEY` と `DD_APP_KEY`（Application Key）の2本** が必須になります。

| 環境変数名 | 鍵の種類 | 権限と役割 |
| :--- | :--- | :--- |
| **`DD_API_KEY`** | API Key | 「どの Datadog 組織（Organization）宛ての通信か」を識別する組織キー（データ送信のみ可、設定読み書き不可） |
| **`DD_APP_KEY`** | Application Key | 「誰の権限で Monitor や Pipeline・Webhook を作成・変更・削除するか」を認可する操作キー（実務ではサービスアカウントや最小権限スコープを付与して発行） |

### コードには1文字も鍵を書かない標準パターン
公式の **`DataDog/datadog` Provider（v4系）** は、実行環境の環境変数 `DD_API_KEY` と `DD_APP_KEY` を **自動的に読み取る** 仕様になっています。したがって、`providers.tf` にはリージョン URL（`api_url`）と共通タグだけを書きます。

```hcl
provider "datadog" {
  # api_key と app_key は書かない！（環境変数 DD_API_KEY / DD_APP_KEY から自動取得）
  api_url = "https://api.${var.dd_site}/"

  default_tags {
    tags = {
      managed_by = "terraform"
      env        = var.env
    }
  }
}
```
> **ハマり防止ポイント**：`api_url` の末尾スラッシュや `var.dd_site`（例：`ap1.datadoghq.com` や `datadoghq.com`）が自分のトライアル組織リージョンとズレていると、鍵が合っていても `403 Forbidden` エラーになります。

---

## 2. `default_tags` による「野良モニター」の見分け方

Provider ブロックに `default_tags`（`managed_by = "terraform"`）を設定しておくと、Terraform から作成したすべての Monitor に自動で `managed_by:terraform` タグが付与されます。

これにより、Datadog Web 画面（Manage Monitors）を開いた瞬間に：
* **`managed_by:terraform` が付いているモニター** ➔ 「コード管理対象だから画面から直接いじらず Git の PR で変更しよう！」
* **`managed_by:terraform` が付いていないモニター** ➔ 「誰かが画面から手動で作ったまま放置した野良モニターだ！」

と一目で判別でき、チームの運用規律が劇的に向上します。
