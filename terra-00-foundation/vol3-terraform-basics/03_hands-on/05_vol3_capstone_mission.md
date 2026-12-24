# 第5コマ：Vol.3 総仕上げ演習（Canyon 境界ゲートウェイ マルチ環境テンプレートのコード化と静的検査）（約45分）

いよいよ **Course 0（`terra-00-foundation`：全3巻・17コマ）全体のフィナーレ** となる総仕上げミッションです！

全体構成図のカラム②で全アラート通信の最前線を守る境界検問基盤 **`Canyon`（3文字コード：`cny`）** を題材に、`dev` / `stg` / `prd` の3環境に対応したゲートウェイ設定生成 Terraform コード一式をゼロから組み上げ、静的セキュリティ検査と進捗確認表のコンプリートまで自力で完遂しましょう！

---

## ミッション要件の確認

VS Code で以下の2ファイルを開いて詳細仕様を確認してください。
1. **総仕上げ演習 要件定義書**：`05_playground/missions/vol3_capstone/mission_brief.md`
2. **完了レポート（兼 Terraform 進捗確認表 最終版）雛形**：`05_playground/missions/vol3_capstone/report_template.md`

---

## Step 1. 作業ブランチを切り、作業フォルダとレポート雛形を準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/vol3-capstone-canyon-iac

mkdir -p tf_work/capstone_gateway/envs reports
cp 05_playground/missions/vol3_capstone/report_template.md reports/vol3_capstone_report.md
```

---

## Step 2. `Canyon` マルチ環境 Terraform コード一式（7ファイル）を実装する

`mission_brief.md` の要件に沿って、`tf_work/capstone_gateway/` 配下に以下のファイルを作成します。

1. **`versions.tf`**：`required_version = ">= 1.4.0"` および `hashicorp/local` プロバイダ（`~> 2.5`）を定義。
2. **`variables.tf`**：
   - `tenant`（デフォルト `"platform"`）、`system`（デフォルト `"canyon"`）、`sys_code`（`^[a-z]{3}$` の `validation` 付き）、`env`（`["dev", "stg", "prd"]` の `validation` 付き）
   - `ha_replicas`（`number`）、`waf_mode`（`"count"` または `"block"`）、`allowed_source_cidrs`（`list(string)`）
   - `canyon_signing_key`（`type = string`, **`sensitive = true`、デフォルト値なし！**）
3. **`main.tf`**：
   - `locals` で `gateway_id = "${var.sys_code}-${var.env}-apigw01"` と必須5共通タグ（`tenant`, `system`, `sys_code`, `env`, `managed_by = "terraform"`）を組み立てる。
   - `resource "local_file" "canyon_gateway_config"` で `${path.module}/tmp_out/${local.gateway_id}.json` に設定JSON（`gateway_id`, `ha_replicas`, `waf_mode`, `allowed_source_cidrs`, `signature_header = "X-Terra-Signature"`, `tags = local.common_tags` ※生の署名キー自体はJSONに書き出さずダイジェストのみにする）を出力する。
4. **`outputs.tf`**：
   - `gateway_id`、`config_path`、`common_tags`、および `signing_key_fingerprint`（`sensitive = true`）の4つを出力する。
5. **`envs/dev.tfvars` / `envs/stg.tfvars` / `envs/prd.tfvars`**：
   - `dev`：`env = "dev"`, `ha_replicas = 1`, `waf_mode = "count"`, `allowed_source_cidrs = ["203.0.113.0/24"]`
   - `stg`：`env = "stg"`, `ha_replicas = 1`, `waf_mode = "block"`, `allowed_source_cidrs = ["203.0.113.0/24", "198.51.100.0/24"]`
   - `prd`：`env = "prd"`, `ha_replicas = 2`（マルチAZ冗長）, `waf_mode = "block"`, `allowed_source_cidrs = ["203.0.113.10/32", "198.51.100.0/24"]`

作成したら、`TF_VAR_canyon_signing_key="dummy-capstone-hmac-key"` を環境変数にセットしたうえで、`dev` / `stg` / `prd` の3環境すべてで `plan` ＆ `apply`（またはオフラインシミュレータ `simulate_terraform_local.py`）を実行して JSON 生成を確認しましょう！

---

## Step 3. レポートと Terraform 進捗確認表を完成させ、総合セルフチェッカーを実行する！

`reports/vol3_capstone_report.md` を開き、全5項目の **Terraform 進捗確認表** をすべて `TRUE` に更新し、`TODO:` 欄を自分の言葉で記入します。

準備ができたら、総仕上げ自動検査スクリプトを実行します！

```bash
python3 05_playground/scripts/inspect_vol3_submission.py   --tf-dir tf_work/capstone_gateway   --report reports/vol3_capstone_report.md
```

**`🎉 Course 0 / Vol.3 総仕上げ演習（および Course 0 全17コマ）の全検査項目をクリアしました！`** と表示されれば完全合格です！

---

## Step 4. PR セルフレビュー＆セルフマージで Course 0 を完走する！

```bash
git status
git add tf_work/capstone_gateway/*.tf         tf_work/capstone_gateway/envs/*.tfvars         reports/vol3_capstone_report.md
git commit -m "Course 0 Vol.3 総仕上げ：Canyon 境界GWマルチ環境Terraform定義と進捗確認表を完成"
git push -u origin feature/vol3-capstone-canyon-iac
```

1. GitHub で Pull Request を作成し、**`Files changed`** タブを開いて `.tfstate`・`.terraform/`・`tmp_out/`・平文シークレットが一切混入していないことを最後の指差しセルフレビューで確認します。
2. 自分で **`Merge pull request`** を押して `main` へマージし、手元で `git checkout main && git pull origin main` を実行します。

---

## 🎓 Course 0（`terra-00-foundation` 全3巻・17コマ）完走おめでとうございます！

これで **Git / Linux / Docker / 構造化ログ読解 / `Caldera` 2層DB SQL / 監視設計原則 / Terraform IaC 基本動作** のすべての土台が揃いました！
ここからは、あなたの担当ミッションや伸ばしたい領域に合わせて専門コースへ進んでください。

* **サーバ監視・構成管理・外部露出監査へ進むなら** ➔ **`Course 1`（`terra-01-server-ops`：Zabbix・Ansible・Shodan）**
* **クラウドネットワーク・サーバーレス・DB無停止保守へ進むなら** ➔ **`Course 3`（`terra-03-cloud-infra`：AWS / GCP `Strata`）**
* **Datadog 本格監視＆Terraform チーム運用へ進むなら** ➔ **`Course 2`（`terra-02-datadog-iac`：★ここから Datadog 14日間無料トライアル開始）**
