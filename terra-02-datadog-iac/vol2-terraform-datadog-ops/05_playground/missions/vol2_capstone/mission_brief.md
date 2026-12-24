# Course 2 / Vol.2 総仕上げ演習：システム別分割 Terraform 監視の完成と本番 GUI ドリフト監査修復

## ミッション背景
`TerraMart` の Datadog 監視コードベース（`iac_work/`）において、注文受付API `Cheetah`（`cht`）と在庫ワーカー `Beaver`（`bvr`）に続き、決済処理サービス **`Bison`（`bsn`）の Multi Alert モニター** を分割ファイル `monitors_bsn.tf` として追加実装します。
同時に、本番環境（`prd`）の定期ドリフト監査において、誰かが GUI 上で手動変更した危険な設定乖離が疑われています。`plan` でドリフトを特定してコード正本で修復し、完全収束（`No changes.`）を証明して Pull Request を完結させてください。

---

## 作成・提出する成果物と必須仕様

### 成果物①：`iac_work/` の分割 Terraform コード一式
1. **システムコード別モニター分割（単一の `monitors.tf` を残さないこと）**：
   - `monitors_cht.tf`：`Cheetah`（`cht`）Multi Alert ログモニター
   - `monitors_bsn.tf`：`Bison`（`bsn`）Multi Alert ログモニター（`.by("host,error_code")`、条件分岐3ブロック、Reference Table 変数 `owner_team` / `runbook_id`、`@webhook-terra-canyon-${var.env}`、必須5共通タグ）
   - `monitors_bvr.tf`：`Beaver`（`bvr`）の `for_each` メトリクスモニター（3種一括量産）
2. **パイプライン・Webhook・ダッシュボードのコード管理**：
   - `pipelines_bsn.tf` ＋ `grok_rules/bison_pgw.grok`（`file()` 読み込みで `%{...}` 衝突回避）
   - `webhooks_canyon.tf`（`User-Agent` ＆ `X-Terra-Signature = var.canyon_webhook_token` 付き、`api_type = "datadog_webhook"`）
   - `dashboards_zenith.tf` ＋ `dashboards/zenith_status.json.tftpl`
3. **機密保護**：`DD_API_KEY`・`DD_APP_KEY`・`canyon_webhook_token` の生文字列を `.tf` / `.tfvars` に一切直書きしないこと。

### 成果物②：本番ドリフト解消検証（`tmp_out/capstone_prd_state.json` ※Gitコミット対象外・ローカル検証用）
- `drifted_prd_capstone_state.json` をコピーした `tmp_out/capstone_prd_state.json` に対して `plan` で2件の GUI ドリフト（`Cheetah` 閾値 `50` への緩めすぎ ＆ `Canyon` Webhook URL 改変）を特定し、`apply` 後に `--assert-no-drift` が `No changes.` でパスする状態にすること。

### 成果物③：本番ドリフト監査・完了レポート
- **ファイルパス**：`reports/vol2_capstone_report.md`（`report_template.md` をコピーして記入）
- **必須仕様**：検出した2件の本番 GUI ドリフトの具体内容と解消判断を含む全セクションを記入し、`TODO:` をすべて解消すること。
