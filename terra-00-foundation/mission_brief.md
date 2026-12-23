# Course 0 / Vol.1 総仕上げ演習：TerraPay 閾値分割と Mesa 死活監視スクリプト実装

## ミッション背景
自社グループの決済事業 **`TerraPay`（テナントコード：`tpy`）** が監視対象に加わりました。また、中核監視基盤 **`Mesa`（`msa`）** の取込APプロセス自身がダウンした際に即座に運用Slack（`#monitoring-alert`）へ知らせる毎分ヘルスチェックスクリプトを配備することになりました。

以下の3つの成果物を作成し、同梱の自動検査スクリプトと GitHub Pull Request セルフレビューで `main` ブランチへマージしてください。

---

## 作成する3つの成果物と仕様

### 成果物①：新規テナントシステム別の閾値定義 JSON
- **ファイルパス**：`configs/systems/tpy_bsn.json`
- **必須フィールド**：
  - `"tenant"`: `"terrapay"`
  - `"tenant_code"`: `"tpy"`
  - `"system"`: `"bison"`
  - `"sys_code"`: `"bsn"`
  - `"env"`: `"prd"`
  - `"cpu_warning_percent"`: `60`
  - `"cpu_critical_percent"`: `75`（`cpu_warning_percent` より大きい数値であること）
  - `"notify_channel"`: `"#alert-terrapay-sre"`

### 成果物②：`Mesa` 取込AP 死活監視シェルスクリプト
- **ファイルパス**：`scripts_work/mesa_healthcheck.sh`（実行権限 `chmod +x` を付与）
- **必須仕様**：
  1. `#!/usr/bin/env bash` および `set -euo pipefail` を先頭に記述すること（改行コードは `LF`）。
  2. 環境変数 `MESA_HEALTH_URL`（未指定時デフォルト `http://localhost:18081/health`）、`SLACK_WEBHOOK_URL`（デフォルト `http://localhost:18083/slack/monitoring-alert`）、`HC_LOCK_FILE`（デフォルト `/tmp/mesa_hc.lock`）、および多重起動検証用フック `SIMULATE_HOLD_SEC`（デフォルト `0`）を受け取れること。
  3. `flock -n` により、前回プロセスが実行中の場合はスキップして `exit 0` で抜けること。
  4. `curl -sS --fail --max-time 5 "${MESA_HEALTH_URL}"` で疎通確認を行い、失敗（HTTP 5xx や接続拒否）した際は `SLACK_WEBHOOK_URL` へ `msa`（または `Mesa`）という識別語を含むJSONメッセージをPOST送信し、`exit 1` で終了すること。

### 成果物③：検証サマリーレポート
- **ファイルパス**：`reports/vol1_capstone_report.md`（`report_template.md` をコピーして作成）
- **必須仕様**：テンプレート内の `TODO:` をすべて自分の言葉で埋め、全3セクションを完成させること。
