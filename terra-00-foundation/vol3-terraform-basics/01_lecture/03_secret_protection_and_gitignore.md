# 座学③：IaC運用における機密情報保護と Terraform 進捗管理ルール

## 1. Terraform における機密情報（シークレット）管理の3原則

後続のコースでは、Datadog の API Key / Application Key や、境界検問 `Canyon` の Webhook 署名シークレット、DB パスワードなどを Terraform から扱います。以下の3原則を必ず守ってください。

### 原則①：`.tf` や `.tfvars` に生のパスワード・APIキーを絶対に直書きしない
Git に一度でもコミットして Push してしまうと、後から行を消して再コミットしても **Git の過去履歴（`git log -p`）に永久に残ってしまいます**。

### 原則②：機密値は環境変数 `TF_VAR_<変数名>` で実行時に渡す
Terraform には **`TF_VAR_`** で始まる環境変数を自動的に `variable "<変数名>"` へ読み込む標準機能が備わっています。
```hcl
# variables.tf（コードには箱の定義だけを書く。デフォルト値は置かない！）
variable "webhook_signing_secret" {
  description = "Canyon Webhook HMAC署名用シークレット"
  type        = string
  sensitive   = true
}
```
```bash
# ターミナル実行時（または .gitignore 済みの .env から読み込んで渡す）
export TF_VAR_webhook_signing_secret="local-dummy-secret-for-dev"
terraform plan
```
`sensitive = true` を付けておくと、`terraform plan` や `apply` のターミナル画面上で値が `(sensitive value)` と自動的にマスク表示され、画面共有中やログ貼り付け時のうっかり漏洩を防げます。

### 原則③：`sensitive = true` でも `.tfstate` の中身は平文！だから `.gitignore` が必須
よくある誤解が「`sensitive = true` を付ければ `.tfstate` の中も暗号化される」と思い込むことです。実際には `.tfstate` ファイル内には値そのものが記録されます。
だからこそ、以下のファイル群が `.gitignore` に入っていること、そして `git add` 前に **`git status` で追跡対象になっていないこと** を毎回確認します。
* `**/.terraform/`（数百MBになるプロバイダバイナリ本体）
* `*.tfstate` および `*.tfstate.*`（状態ファイルとバックアップ）
* `.env` / `*secret*.tfvars` / `*.pem` / `*.p8`

---

## 2. Terraform 進捗確認表と PR セルフレビューによる着実な習得

Terraform は「コマンドをなんとなくコピペして動いた気になる」のと「State・環境分離・`plan` 差分・機密保護を自分の言葉で説明できる」の間に大きな差が出ます。

第4コマおよび第5コマ（総仕上げ演習）では、以下の項目を構造化した **Terraform 進捗確認表** を自分のリポジトリ内で更新しながら進めます。

| カテゴリ | 習得スキル項目 | セルフレビュー確認観点 |
| :--- | :--- | :--- |
| 環境セットアップ | ローカル Terraform CLI セットアップ | `terraform version`（またはオフラインシミュレータ）が正常動作するか |
| 基本操作 | `init` ➔ `fmt` ➔ `validate` ➔ `plan` ➔ `apply` ➔ `destroy` | 冪等性（2回目の `plan` が `No changes`）と手動削除からの自動復旧を確認したか |
| 環境分離 | 3文字コード変数化と `dev`/`stg`/`prd` の `tfvars`・State分離 | `{sys_code}-{env}-{role}{seq}` と共通5タグが自動生成されるか |
| 差分読解 | `plan` 差分の `~`（更新）と `-/+`（再作成）の見極め | `forces replacement` の危険を検知し `0 to destroy` を確認できるか |
| 機密・出力設計 | `outputs` 設計・`sensitive = true`・`.gitignore` 保護 | `git status` と GitHub PR の `Files changed` に `.tfstate` や平文秘密情報がないか |
