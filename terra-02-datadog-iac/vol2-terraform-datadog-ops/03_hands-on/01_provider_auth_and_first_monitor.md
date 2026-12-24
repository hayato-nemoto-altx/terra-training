# 第1コマ：Application Key 設定と Terraform による初回 Monitor コード化（約30分）

いよいよ Vol.2（Monitoring as Code 実践編）のスタートです！
第1コマでは、**Datadog Provider v4（`DataDog/datadog ~> 4.0`）** の環境変数認証と `default_tags` を構成し、前巻の総仕上げで作った `TerraMart` 注文受付API **`Cheetah`（`cht`）** の Multi Alert モニターを Terraform コード（HCL）として初回デプロイします。

---

## Step 1. 作業ブランチを切り、Terraform スターター一式を作業フォルダ `iac_work/` へ配置する

`vol2-terraform-datadog-ops` 直下にいることを確認してブランチを作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol2-first-dd-monitor

mkdir -p iac_work/envs iac_work/grok_rules
cp 05_playground/terraform_starter/*.tf iac_work/
cp 05_playground/terraform_starter/envs/*.tfvars iac_work/envs/
cp 05_playground/terraform_starter/grok_rules/*.grok iac_work/grok_rules/
```

VS Code でコピーした4つの `.tf` ファイルを確認しましょう。
* **`versions.tf`**：`source = "DataDog/datadog"`, `version = "~> 4.10"` を宣言。
* **`providers.tf`**：`api_key` / `app_key` を書かず（環境変数 `DD_API_KEY` / `DD_APP_KEY` から自動取得）、`api_url = "https://api.${var.dd_site}/"` と `default_tags` を定義。
* **`variables.tf`**：`env`（`dev`/`stg`/`prd` バリデーション付き）、`dd_site`、および `sensitive = true` の `canyon_webhook_token` を定義。
* **`monitors.tf`**：現在は `Cheetah`（`cht`）モニターのタグと閾値ブロックが `TODO` の未完成状態になっています！

---

## Step 2. `iac_work/monitors.tf` を Provider v4 準拠の Multi Alert 定義へ完成させる

VS Code で `iac_work/monitors.tf` を開き、`monitor_thresholds` ブロック（Provider v4 標準）と Terra 必須共通タグを備えた以下のコードに完成させて保存します。
（※実トライアル環境をお使いの方は、`iac_work/envs/stg.tfvars` と `prd.tfvars` の `dd_site` も自分の `.env` の `DD_SITE` と同じリージョン名に合わせておいてください。）

```hcl
resource "datadog_monitor" "cheetah_order_error" {
  name = "[TerraMart][${var.env}][cht] Cheetah 注文受付API確定障害 ({{host.name}} / {{error_code.name}})"
  type = "log alert"

  query = "logs("env:${var.env} sys_code:cht status:(error OR critical) -error_code:(VALIDATION_400 OR COUPON_EXPIRED_422)").index("*").rollup("count").by("host,error_code").last("5m") >= ${var.cht_critical_threshold}"

  message = <<-EOT
    {{#is_alert}}
    🚨 [CRITICAL][${var.env}] TerraMart Cheetah (cht) 注文API確定障害: host={{host.name}} code={{error_code.name}} ({{value}}件)
    1. 直近デプロイまたはDBデッドロック有無を確認してください。
    通知先: @webhook-terra-canyon-${var.env} @platform-ops
    {{/is_alert}}
    {{#is_warning}}
    ⚠️ [WARNING][${var.env}] Cheetah エラー予兆: host={{host.name}} code={{error_code.name}} #alert-terramart-sre
    {{/is_warning}}
    {{#is_recovery}}
    ✅ [RESOLVED][${var.env}] Cheetah エラー復旧: host={{host.name}} code={{error_code.name}} @webhook-terra-canyon-${var.env}
    {{/is_recovery}}
  EOT

  monitor_thresholds {
    critical = var.cht_critical_threshold
    warning  = var.cht_warning_threshold
  }

  include_tags        = true
  notify_no_data      = false
  renotify_interval   = 30
  evaluation_delay    = 60

  tags = [
    "tenant:terramart",
    "system:cheetah",
    "sys_code:cht",
    "env:${var.env}",
    "managed_by:terraform",
  ]
}
```

---

## Step 3. HCL セキュリティ検査を通し、`stg` 環境へ初回 `plan` / `apply` する！

まず同梱の HCL＆セキュリティリンターを実行し、APIキー直書きゼロ・Provider v4 構文・必須5タグを検証します。

```bash
set -a && source .env && set +a

python3 05_playground/scripts/inspect_hcl_and_security.py   --mode starter   --dir iac_work
```

`✅ PASS` が出たら、`stg` 環境用ステート（`tmp_out/stg.tfstate`）を指定して `plan` / `apply` を実行しましょう！

* **🔷 実トライアル ＋ Terraform CLI をお使いの方**：
  ```bash
  terraform -chdir=iac_work init
  terraform -chdir=iac_work fmt
  terraform -chdir=iac_work validate
  terraform -chdir=iac_work plan -var-file=envs/stg.tfvars -state=tmp_out/stg.tfstate
  terraform -chdir=iac_work apply -auto-approve -var-file=envs/stg.tfvars -state=tmp_out/stg.tfstate
  ```
  *(Datadog Web 画面の `Monitors ➔ Manage Monitors` を開くと、`managed_by:terraform` タグ付きの `[TerraMart][stg][cht] Cheetah...` が自動生成されています！)*

* **💻 オフライン環境・制限PCの方**：
  ```bash
  python3 05_playground/scripts/simulate_drift_and_plan.py     --dir iac_work     --tfvars envs/stg.tfvars     --action apply
  ```

---

## Step 4. `.tfstate` と `.env` の非混入を `git status` で確認して PR マージ！

```bash
git status
git add iac_work/*.tf iac_work/envs/*.tfvars iac_work/grok_rules/*.grok
git commit -m "Course 2 Vol.2 第1コマ：Datadog Provider v4 構成と Cheetah 初回 Monitor コード化を実装"
git push -u origin feature/c2vol2-first-dd-monitor
```
GitHub で PR の `Files changed` をセルフレビューしてマージし、`git checkout main && git pull origin main` で同期します。
