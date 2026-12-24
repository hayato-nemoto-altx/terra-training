# 第8コマ：Vol.2 総仕上げ演習（Bison / Beaver 監視の分割実装と本番ドリフト監査PR完結）（約45分）

いよいよ **Course 2（`terra-02-datadog-iac`：Datadog実践 ＆ Terraformチーム運用編 全16コマ）のフィナーレ** となる総仕上げミッションです！

これまで `iac_work/` に構築してきた `Cheetah`（`cht`）注文API・`Beaver`（`bvr`）`for_each` メトリクス監視・`Bison`（`bsn`）Log Pipeline・`Canyon`（`cny`）Webhook・`Zenith`（`znt`）Dashboard に加え、新たに **`Bison`（`bsn`）決済確定エラーの Multi Alert モニターを分割ファイル `monitors_bsn.tf` として追加実装** し、さらに **本番リモートステート（`drifted_prd_capstone_state.json`）で発生している構成ドリフトを監査・解消して差分ゼロ（`No changes.`）を証明** して Pull Request を完結させましょう！

---

## ミッション要件の確認

VS Code で以下の2ファイルを開いて仕様を確認してください。
1. **総仕上げ演習 要件定義書**：`05_playground/missions/vol2_capstone/mission_brief.md`
2. **本番ドリフト監査・完了レポート雛形**：`05_playground/missions/vol2_capstone/report_template.md`

---

## Step 1. 作業ブランチを切り、レポート雛形と本番模擬ステートを準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol2-capstone-release

mkdir -p iac_work reports tmp_out
cp 05_playground/missions/vol2_capstone/report_template.md reports/vol2_capstone_report.md
cp 05_playground/mock_remote_state/drifted_prd_capstone_state.json tmp_out/capstone_prd_state.json
```

---

## Step 2. `iac_work/monitors_bsn.tf` を分割実装する

`iac_work/variables.tf` に `bsn_warning_threshold`（デフォルト `2`）と `bsn_critical_threshold`（デフォルト `5`）の変数定義があることを確認（なければ追加）し、決済サービス **`Bison`（`bsn`）** 用の `iac_work/monitors_bsn.tf` を新規作成します。

```bash
cat << 'EOF' > iac_work/monitors_bsn.tf
resource "datadog_monitor" "bison_payment_error" {
  name = "[TerraMart][${var.env}][bsn] Bison 決済GW確定エラー ({{host.name}} / {{error_code.name}})"
  type = "log alert"

  query = "logs("env:${var.env} sys_code:bsn status:(error OR critical) -error_code:(OK_200 OR VALIDATION_400)").index("*").rollup("count").by("host,error_code").last("5m") >= ${var.bsn_critical_threshold}"

  message = <<-EOT
    {{#is_alert}}
    🚨 [CRITICAL][${var.env}] TerraMart Bison (bsn) 決済確定エラー急増: host={{host.name}} code={{error_code.name}} ({{value}}件)
    担当: {{log.attributes.owner_team}} / 手順書: {{log.attributes.runbook_id}}
    1. 外部決済GW応答および決済DB接続プールを確認してください。
    通知先: @webhook-terra-canyon-${var.env} @platform-ops
    {{/is_alert}}
    {{#is_warning}}
    ⚠️ [WARNING][${var.env}] Bison エラー予兆: host={{host.name}} code={{error_code.name}} #alert-terramart-sre
    {{/is_warning}}
    {{#is_recovery}}
    ✅ [RESOLVED][${var.env}] Bison エラー復旧: host={{host.name}} code={{error_code.name}} @webhook-terra-canyon-${var.env}
    {{/is_recovery}}
  EOT

  monitor_thresholds {
    critical = var.bsn_critical_threshold
    warning  = var.bsn_warning_threshold
  }

  include_tags      = true
  notify_no_data    = false
  renotify_interval = 30

  tags = [
    "tenant:terramart",
    "system:bison",
    "sys_code:bsn",
    "env:${var.env}",
    "managed_by:terraform",
  ]
}
EOF
```

---

## Step 3. 本番ステート（`capstone_prd_state.json`）のドリフトを監査・解消する！

ここで、本番リモートステート `tmp_out/capstone_prd_state.json` に対して `plan` を走らせ、現在本番環境で何が起きているかを調査しましょう！

```bash
set -a && source .env && set +a

python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/prd.tfvars   --remote-state tmp_out/capstone_prd_state.json   --action plan
```

### `plan` 出力から読み取れる3つの事実（レポートにも記録します！）
1. **`+ create datadog_monitor.bison_payment_error`**：今回新規追加した `Bison` モニターの作成予定。
2. **`~ update in-place datadog_monitor.cheetah_order_error`**：誰かが GUI から `Cheetah` の本番 `critical` 閾値を `4` ➔ `50`（実質鳴らない危険な緩めすぎ値！）に手動変更したドリフトを発見！
3. **`~ update in-place datadog_webhook.terra_canyon`**：誰かが GUI から `Canyon` Webhook の送信先 URL を誤ってテスト用 URL に書き換えていたドリフトを発見！

どちらも「コード正本（`prd.tfvars` の閾値 `4` と正規本番 URL `https://cny-prd-apigw01.example.com/ingest`）で上書き修復すべき危険なドリフト」です！`--action apply` で一括反映・修復し、`--assert-no-drift` で完全収束を確認しましょう。

```bash
python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/prd.tfvars   --remote-state tmp_out/capstone_prd_state.json   --action apply

python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/prd.tfvars   --remote-state tmp_out/capstone_prd_state.json   --assert-no-drift
```

---

## Step 4. レポートを記入し、総仕上げ一括セルフチェッカーを通す！

`reports/vol2_capstone_report.md` を開いて検出したドリフト内容と解消方針を記入（`TODO:` をすべて解消）したら、総仕上げ自動検査スクリプトを実行します！

```bash
python3 05_playground/scripts/inspect_c2vol2_submission.py   --tf-dir iac_work   --reconciled-state tmp_out/capstone_prd_state.json   --report reports/vol2_capstone_report.md
```

**`🎉 Course 2 / Vol.2 総仕上げ演習（および Course 2 全16コマ）の全検査項目をクリアしました！`** と表示されれば完全合格です！

---

## Step 5. PR セルフレビュー＆セルフマージで Course 2 を完走する！

> *(※実トライアル環境にテスト用モニターやパイプラインを作成した方は、必要に応じて `terraform -chdir=iac_work destroy -var-file=envs/stg.tfvars -state=tmp_out/stg.tfstate` 等で綺麗にクリーンアップできることも体験しておきましょう！)*

`git status` で `.env` や `tmp_out/*.tfstate` が一切ステージングされていないことを確認し、コミット＆プッシュして PR セルフマージを行います。

```bash
git status
git add iac_work/*.tf         iac_work/envs/*.tfvars         iac_work/grok_rules/*.grok         iac_work/dashboards/*.tftpl         reports/vol2_capstone_report.md
git commit -m "Course 2 Vol.2 総仕上げ：cht/bsn/bvr 分割Terraform監視と本番ドリフト監査修復を完了"
git push -u origin feature/c2vol2-capstone-release
```

GitHub 上で Pull Request を作成し、`Files changed` をセルフレビューして `main` へマージ（その後 `git checkout main && git pull origin main`）してください。

---

## 🎓 Course 2（`terra-02-datadog-iac` 全2巻・16コマ）完走おめでとうございます！

これで **Datadog Agent・Grok Pipeline・Reference Tables・Multi Alert・Downtime・`Robin` ➔ `Zenith` 統合可視化** から、**Terraform Provider v4 による全リソースコード化・`Canyon` 署名付き Webhook 連携・ドリフト統制・`for_each` 分割・`git revert` 切り戻し** まで、現場の Monitoring as Code 運用スキルが完全に揃いました！

次はいよいよクラウドインフラ本丸となる **`Course 3`（`terra-03-cloud-infra`：AWS ネットワーク/`Gale`・`Falcon` 遠隔監視パイプライン、`Caldera` Aurora バージョンアップ＆メンテ再連携、Google Cloud 次世代基盤 `Strata` 構築 全3巻・18コマ）** へ進みましょう！
