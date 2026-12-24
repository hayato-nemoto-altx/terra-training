# 05_playground（Course 2 / Vol.2 ハンズオン資材一式）

このフォルダには、Course 2 / Vol.2（第1コマ〜第8コマ）で使用する Datadog Provider v4 スターターコード、外部切り出し Grok ルール、`Zenith` ダッシュボードテンプレート、Provider v3 レガシー移行サンプル、GUI ドリフト模擬リモートステート、および Python 3 標準ライブラリのみで動作する静的検査・ドリフトシミュレータ一式が格納されています。

## 収録資材一覧

- `.env.example`：`.env` にコピーして `DD_SITE`・`DD_API_KEY`・`DD_APP_KEY`・`TF_VAR_canyon_webhook_token` を設定するテンプレート
- `terraform_starter/`
  - `versions.tf`, `providers.tf`, `variables.tf`, `monitors.tf`：第1コマから段階的に育てる Provider v4 スターター構成
  - `grok_rules/bison_pgw.grok`：第2コマで `file()` 経由で読み込む `Bison`（`bsn`）レガシー決済GW用 Grok ルール
  - `dashboards/zenith_status.json.tftpl`：第3コマで `templatefile()` ＋ `datadog_dashboard_json` から読み込む `Zenith`（`znt`）統合ダッシュボード
  - `envs/stg.tfvars`, `envs/prd.tfvars`：`stg` / `prd` 環境別パラメータファイル
- `legacy_v3_sample/`
  - `legacy_monitors.tf`：第7コマ前半で Provider v4 構文へアップグレードする廃止属性（`thresholds = {...}` マップ・`locked = true`）入りの旧コード
- `mock_remote_state/`
  - `drifted_stg_state.json`：第5コマ用。GUI 上で閾値変更と Webhook 削除が行われた検証環境リモート状態スナップショット
  - `drifted_prd_capstone_state.json`：第8コマ総仕上げ用。本番環境で発生している2件の危険な GUI ドリフトを含むリモート状態スナップショット
- `scripts/`（すべて Python 3 標準ライブラリのみで動作・外部 `pip install` 不要）
  - `check_dd_app_key.py`：`DD_API_KEY` と `DD_APP_KEY` のダブル認証疎通チェッカー（`--offline` 対応）
  - `inspect_hcl_and_security.py`：全コマ対応の HCL 構文・Provider v4 規約・Grok `file()` エスケープ回避・`Canyon` 署名保護・`for_each`・廃止属性検査リンター
  - `simulate_drift_and_plan.py`：オフライン環境でも `.tf` ＋ `.tfvars` とリモートステートを比較して `plan`（`+` / `~` ドリフト差分）と `apply`・差分ゼロ検証（`--assert-no-drift`）を実行できるシミュレータ
  - `inspect_c2vol2_submission.py`：第8コマ（Vol.2 総仕上げ演習）の全成果物・分割構成・本番ドリフト解消を一括検査するセルフチェッカー
- `missions/vol2_capstone/`
  - `mission_brief.md`, `report_template.md`：第8コマの総仕上げ要件定義書と完了レポート雛形
