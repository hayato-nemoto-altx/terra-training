# 05_playground（Course 2 / Vol.1 ハンズオン資材一式）

このフォルダには、Course 2 / Vol.1（第1コマ〜第8コマ）で使用する Datadog Agent Sandbox 定義、レガシーログサンプル、Reference Table 用エラーカタログ CSV、スターター設定、および **実 Datadog API 通信と完全オフライン検証（`--offline`）の両方に対応した Python 3 標準ライブラリスクリプト一式** が格納されています。

## 収録資材一覧

- `.env.example`：`.env` にコピーして `DD_SITE` と `DD_API_KEY` を設定する環境変数テンプレート（`.env` は Git 除外済み）
- `docker-compose.agent-sandbox.yml`：第2コマで GCE Ubuntu 想定の `str-dev-gce01` として本物の `datadog/agent:7` コンテナを起動できる定義ファイル
- `sample_data/`
  - `datadog_agent_broken.yaml` ＆ `strata_log_conf_broken.yaml`：第2コマ改修用（APIキー直書き・`logs_enabled: false`・タグ欠落を含む初期設定）
  - `legacy_gateway_samples.txt`：第3コマ・第4コマで送信・構造化する `Bison`（`bsn`）外部決済GWアダプタの平文テキストログ
  - `error_catalog.csv`：第4コマで Datadog Reference Table（`terra_error_catalog`）として結合するエラーカタログ表
  - `monitor_simple_broken.json`：第5コマ改修用（Simple Alert・環境未分離の初期 Monitor JSON）
  - `downtime_dangerous_starter.json` ＆ `explorer_incident_trace.jsonl`：第6コマ改修・切り分け用（`env:prd` 全域を無期限ミュートしてしまう危険な Downtime 初期定義と障害トレースログ）
- `scripts/`（すべて Python 3 標準ライブラリのみで動作・外部 `pip install` 不要）
  - `check_dd_connection.py`：`/api/v1/validate` による API キー＆`DD_SITE` 疎通診断（`--offline` 対応）とサイトプロファイル検査（第1コマ）
  - `inspect_agent_sandbox.py`：`datadog.yaml` / `conf.yaml` のセキュリティ・必須5タグ検査と模擬 `agent status` 出力（第2コマ）
  - `send_datadog_logs.py`：Datadog HTTP Log Intake API v2（`http-intake.logs.<DD_SITE>`）へのログ送信ツール（`--offline` 対応・第3コマ）
  - `simulate_grok_and_enrichment.py`：Grok Parser・3種 Remapper・Reference Table CSV Lookup をローカルで忠実に実行・検証するエミュレータ（第3・4コマ）
  - `sanitize_and_validate_monitor.py`：GUI エクスポート Monitor JSON からの個人情報・組織固有ID自動除去（サニタイズ）と Multi Alert / 条件分岐バリデータ（第5・8コマ）
  - `simulate_downtime_and_triage.py`：Log Explorer 集計切り分けと Downtime 爆風半径（巻き添え黙殺）シミュレータ（第6コマ）
  - `send_robin_custom_events.py`：`Robin`（`rbn`）からの Custom Events（`/api/v1/events`）＆ Custom Metrics（`/api/v2/series`）送信ツール（`--offline` 対応・第7コマ）
  - `inspect_zenith_dashboard.py`：`Zenith`（`znt`）埋め込み用 Dashboard JSON のテンプレート変数・イベント重ね合わせ設計リンター（第7コマ）
  - `inspect_c2vol1_submission.py`：第8コマ（Vol.1 総仕上げ演習）の全3成果物を一括検査するセルフチェッカー
- `missions/vol1_capstone/`
  - `mission_brief.md`、`report_template.md`、`raw_exported_cheetah_monitor.json`：第8コマの総仕上げ要件・レポート雛形・匿名化対象の GUI 生エクスポート JSON
