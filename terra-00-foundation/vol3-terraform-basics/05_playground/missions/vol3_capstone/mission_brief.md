# Course 0 / Vol.3 総仕上げ演習：Canyon 境界ゲートウェイ マルチ環境設定のコード化

## ミッション背景
全監視アラート通信（Datadog Webhook / Zabbix アクション / Cloud Public API）の最前線を守る境界検問基盤 **`Canyon`（システム名：`canyon`、3文字コード：`cny`）** について、`dev`・`stg`・`prd` の3環境分のゲートウェイ設定マニフェストを1つの Terraform コードベースから安全に生成できるよう IaC 化します。

以下の成果物を作成し、同梱の自動検査スクリプトと GitHub PR セルフレビューで `main` ブランチへマージしてください。

---

## 作成する成果物と必須仕様

### 成果物①：`tf_work/capstone_gateway/` 配下の Terraform コード一式（計7ファイル）

1. **`versions.tf`**
   - `required_version = ">= 1.4.0"` および `hashicorp/local` プロバイダ（`~> 2.5`）を宣言すること。
2. **`variables.tf`**
   - `tenant`（`string`, デフォルト `"platform"`）
   - `system`（`string`, デフォルト `"canyon"`）
   - `sys_code`（`string`, `^[a-z]{3}$` の `validation` ブロック付き）
   - `env`（`string`, `contains(["dev", "stg", "prd"], var.env)` の `validation` ブロック付き）
   - `ha_replicas`（`number`：稼働レプリカ数）
   - `waf_mode`（`string`：`"count"` または `"block"`）
   - `allowed_source_cidrs`（`list(string)`：許可送信元グローバルIP CIDRリスト）
   - `canyon_signing_key`（`string`, **`sensitive = true` を必須指定し、`default` 値は絶対に書かないこと！**）
3. **`main.tf`**
   - `locals` ブロックで以下を定義すること：
     - `gateway_id = "${var.sys_code}-${var.env}-apigw01"`
     - `common_tags`：必須5タグ（`tenant`, `system`, `sys_code`, `env`, `managed_by = "terraform"`）すべてを含むマップ
   - `resource "local_file" "canyon_gateway_config"` で `${path.module}/tmp_out/${local.gateway_id}.json` を出力すること。JSON内には生の `var.canyon_signing_key` をそのまま出力せず、`sha256(var.canyon_signing_key)` 等のハッシュダイジェストまたは署名ヘッダ名（`"X-Terra-Signature"`）のみを記録すること。
4. **`outputs.tf`**
   - `gateway_id`、`config_path`、`common_tags` に加え、`sensitive = true` を付与した `signing_key_fingerprint` の計4つ以上の `output` を定義すること。
5. **環境別パラメータファイル（3ファイル）**
   - **`envs/dev.tfvars`**：`sys_code = "cny"`, `env = "dev"`, `ha_replicas = 1`, `waf_mode = "count"`, `allowed_source_cidrs = ["203.0.113.0/24"]`
   - **`envs/stg.tfvars`**：`sys_code = "cny"`, `env = "stg"`, `ha_replicas = 1`, `waf_mode = "block"`, `allowed_source_cidrs = ["203.0.113.0/24", "198.51.100.0/24"]`
   - **`envs/prd.tfvars`**：`sys_code = "cny"`, `env = "prd"`, `ha_replicas = 2`（本番HA冗長）, `waf_mode = "block"`, `allowed_source_cidrs = ["203.0.113.10/32", "198.51.100.0/24"]`
   - ※いずれの `.tfvars` にも `0.0.0.0/0`（フルオープン）や `canyon_signing_key` の直書きを含めないこと！

### 成果物②：完了レポート（兼 Terraform 進捗確認表 最終版）
- **ファイルパス**：`reports/vol3_capstone_report.md`（`report_template.md` をコピーして記入）
- **必須仕様**：表内の全6行の `実施ステータス` を **`TRUE`** に更新し、すべての `TODO:` を自分の言葉で埋めること。
