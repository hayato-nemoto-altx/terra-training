# 第3コマ：Canyon 経由で Mesa へ通知する Webhook 統合と Dashboard の Terraform 実装（約40分）

第1コマの Monitor メッセージ内に書いた **`@webhook-terra-canyon-${var.env}`** を実際に機能させるため、第3コマでは **`datadog_webhook` リソース** をコード化して境界検問 **`Canyon`（`cny`）** 経由で中核監視基盤 **`Mesa`（`msa`）** へ標準アラート JSON（`api_type: "datadog_webhook"`）を自動連携します！
あわせて、Vol.1 第7コマで作った **`Zenith`（`znt`）** 埋め込み用統合ダッシュボードも **`datadog_dashboard_json`** リソースでコード管理下に入れます。

---

## Step 1. 作業ブランチを切り、`Canyon` 向け署名付き Webhook（`webhooks_canyon.tf`）を実装する

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol2-webhook-and-dashboard
```

`terra-training-hub` の共通仕様通り、`Canyon` 境界ゲートウェイを通過するには `User-Agent: Datadog/...` と `X-Terra-Signature` ヘッダ、および `api_type: "datadog_webhook"` を含む正規化 JSON ボディが必要です。
`var.canyon_webhook_token`（`sensitive = true`、`.env` の `TF_VAR_canyon_webhook_token` から注入）を使って、`iac_work/webhooks_canyon.tf` を作成しましょう！

```bash
cat << 'EOF' > iac_work/webhooks_canyon.tf
resource "datadog_webhook" "terra_canyon" {
  # モニター本文からは @webhook-terra-canyon-stg / @webhook-terra-canyon-prd として呼び出せる
  name      = "terra-canyon-${var.env}"
  url       = var.canyon_ingest_url
  encode_as = "json"

  custom_headers = jsonencode({
    "User-Agent"        = "Datadog/Terraform-Webhook-1.0"
    "X-Terra-Signature" = var.canyon_webhook_token
  })

  # Datadog 組込変数 ($ID, $EVENT_TITLE, $ALERT_TRANSITION, $TEXT_ONLY_MSG, $TAGS) を Mesa 標準JSONへマッピング
  payload = jsonencode({
    event_id    = "$ID"
    occurred_at = "$DATE"
    api_type    = "datadog_webhook"
    tenant      = "terramart"
    env         = var.env
    severity    = "critical"
    status      = "$ALERT_TRANSITION"
    title       = "$EVENT_TITLE"
    message     = "$TEXT_ONLY_MSG"
    dd_tags     = "$TAGS"
  })
}
EOF
```

---

## Step 2. `Zenith` 埋め込み用 Dashboard を `templatefile()` ＋ `datadog_dashboard_json` でコード化する

Dashboard はウィジェット階層が深いため、Vol.1 で検証・エクスポートした JSON をテンプレート（`.json.tftpl`）として置き、`datadog_dashboard_json` で読み込むのが実務で最もメンテナンス性の高い手法です。

```bash
mkdir -p iac_work/dashboards
cp 05_playground/terraform_starter/dashboards/zenith_status.json.tftpl iac_work/dashboards/

cat << 'EOF' > iac_work/dashboards_zenith.tf
resource "datadog_dashboard_json" "zenith_portal_status" {
  dashboard = templatefile("${path.module}/dashboards/zenith_status.json.tftpl", {
    default_env = var.env
  })
}

output "canyon_webhook_handle" {
  description = "Monitor message 内でメンションする Webhook ハンドル名"
  value       = "@webhook-${datadog_webhook.terra_canyon.name}"
}
EOF
```

---

## Step 3. セキュリティ＆スキーマ検査と `stg` への適用を行う！

```bash
set -a && source .env && set +a

python3 05_playground/scripts/inspect_hcl_and_security.py   --mode webhook-dashboard   --dir iac_work
```

`✅ PASS`（トークン直書きゼロ・`Canyon` ヘッダ整合・`api_type: "datadog_webhook"` 整合・`Zenith` テンプレート整合）を確認したら、`stg` 環境へ反映します。
* **Terraform CLI の方**：`terraform -chdir=iac_work apply -auto-approve -var-file=envs/stg.tfvars -state=tmp_out/stg.tfstate`
* **オフラインシミュレータの方**：`python3 05_playground/scripts/simulate_drift_and_plan.py --dir iac_work --tfvars envs/stg.tfvars --action apply`

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add iac_work/webhooks_canyon.tf         iac_work/dashboards_zenith.tf         iac_work/dashboards/zenith_status.json.tftpl
git commit -m "Course 2 Vol.2 第3コマ：Canyon 署名付き Webhook と Zenith Dashboard の Terraform 管理を実装"
git push -u origin feature/c2vol2-webhook-and-dashboard
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
