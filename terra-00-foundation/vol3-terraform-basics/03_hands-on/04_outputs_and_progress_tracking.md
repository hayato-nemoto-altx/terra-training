# 第4コマ：outputs 設計・機密変数の安全な注入と Terraform 進捗確認表・PR運用（約35分）

Terraform でインフラや監視リソースを構築したあと、「生成されたホスト識別子やエンドポイントURL、設定ファイルパスを確認したい」「後続のスクリプトや別モジュールへ値を渡したい」という場面で使うのが **`output`（出力値）** です。また、APIキーやWebhook署名シークレットをコードに1文字も書かずに安全に注入する **`TF_VAR_` 環境変数 ＋ `sensitive = true`** の型もここで身につけます。

さらに後半では、ここまでの習得状況を可視化する **「Terraform 進捗確認表」** を作成してセルフレビュー運用を確立します。

---

## Step 1. 作業ブランチを切り、第2コマの `step2_envs` に機密変数と `outputs.tf` を追加する

```bash
git checkout main
git pull origin main
git checkout -b feature/vol3-outputs-and-progress
```

第2コマで作成した `tf_work/step2_envs/variables.tf` の末尾に、**デフォルト値を持たない `sensitive = true` の機密変数** `webhook_signing_secret` を追記します。

```bash
cat << 'EOF' >> tf_work/step2_envs/variables.tf

variable "webhook_signing_secret" {
  description = "Canyon 境界検問向け Webhook 署名シークレット（TF_VAR_ 環境変数で注入・直書き厳禁）"
  type        = string
  sensitive   = true
}
EOF
```

次に、`tf_work/step2_envs/outputs.tf` を新規作成し、通常の出力値3つと、`sensitive = true` でマスク保護した出力値1つを定義します。

```bash
cat << 'EOF' > tf_work/step2_envs/outputs.tf
output "host_identifier" {
  description = "Terra 3文字コード規約で生成されたホスト識別子"
  value       = local.host_id
}

output "manifest_file_path" {
  description = "生成されたマニフェストJSONのパス"
  value       = local_file.service_manifest.filename
}

output "applied_common_tags" {
  description = "付与された必須5共通タグ"
  value       = local.common_tags
}

output "webhook_secret_preview" {
  description = "注入された署名シークレット（画面露出防止のため sensitive 指定）"
  value       = "hmac-sha256:${substr(sha256(var.webhook_signing_secret), 0, 12)}"
  sensitive   = true
}
EOF
```

---

## Step 2. `TF_VAR_` 環境変数でシークレットを注入し、`outputs` のマスク動作を確認する！

`.tf` にも `.tfvars` にもシークレットを1文字も書かず、ターミナルの環境変数 `TF_VAR_webhook_signing_secret` 経由で値を渡して `apply` してみましょう！

```bash
export TF_VAR_webhook_signing_secret="local-dummy-canyon-hmac-key-2026"

# Terraform CLI の方
terraform -chdir=tf_work/step2_envs fmt
terraform -chdir=tf_work/step2_envs validate
terraform -chdir=tf_work/step2_envs apply -auto-approve   -var-file=envs/prd.tfvars -state=tmp_out/prd.tfstate
```
> *(※シミュレータの方：`python3 05_playground/scripts/simulate_terraform_local.py --dir tf_work/step2_envs --tfvars envs/prd.tfvars --action apply`)*

### 出力結果の確認
```text
Outputs:

applied_common_tags = {
  "env" = "prd"
  "managed_by" = "terraform"
  "sys_code" = "bsn"
  "system" = "bison"
  "tenant" = "terramart"
}
host_identifier = "bsn-prd-api01"
manifest_file_path = ".../tmp_out/bsn-prd-api01.json"
webhook_secret_preview = <sensitive>
```
`webhook_secret_preview` が **`<sensitive>`** としてターミナル上で安全にマスクされました！（どうしても確認したいときだけ `terraform -chdir=tf_work/step2_envs output -state=tmp_out/prd.tfstate -raw webhook_secret_preview` で個別に取り出せます。）

静的セキュリティリンターを実行し、`.tf` / `.tfvars` 内にシークレット直書きがないことを検査します。
```bash
python3 05_playground/scripts/inspect_tf_basics.py --dir tf_work/step2_envs --require-outputs
```

---

## Step 3. 「Terraform 進捗確認表」を作成・更新する

基礎から実践までの到達度を自分でトラッキングできるよう、スプレッドシート貼り付け互換の **Terraform 進捗確認表** テンプレートを `reports/terraform_progress_tracker.md` にコピーして記録します。

```bash
mkdir -p reports
cp 05_playground/templates/terraform_progress_tracker.md reports/terraform_progress_tracker.md
```

VS Code で `reports/terraform_progress_tracker.md` を開き、今日完了した第1コマ〜第4コマの行の `実施ステータス` を `FALSE` ➔ **`TRUE`** に、`完了日` を今日の日付（例：`2026-12-24`）に更新して保存してください（第5コマ総仕上げの行は次のコマで `TRUE` にします）。

---

## Step 4. `git status` 指差し確認と PR セルフマージ

```bash
git status
git add tf_work/step2_envs/variables.tf         tf_work/step2_envs/outputs.tf         reports/terraform_progress_tracker.md
git commit -m "Course 0 Vol.3 第4コマ：sensitive outputs 設計と Terraform 進捗確認表を追加"
git push -u origin feature/vol3-outputs-and-progress
```

GitHub 上で PR を作成し、`Files changed` タブで「生のシークレット文字列や `.tfstate` が1バイトも混入していないこと」をセルフレビューしてから `main` へマージ（その後 `git checkout main && git pull origin main`）しましょう！
