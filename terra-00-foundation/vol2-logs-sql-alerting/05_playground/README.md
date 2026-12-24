# 05_playground（Course 0 / Vol.2 ハンズオン資材一式）

このフォルダには、Course 0 / Vol.2（第1コマ〜第6コマ）で使用する構造化JSONログ、`Caldera` 2層DB初期データSQL、監視ルールスターターJSON、およびPython 3標準ライブラリのみで動作する評価シミュレータ一式が格納されています。

## 収録資材一覧

- `sample_logs/`
  - `terramart_cloud_mixed.jsonl`：第1コマで解剖する `TerraMart`（`Cheetah` / `Bison` / `Beaver`）のマルチ環境混合ログ
  - `bison_payment_events.jsonl`：第3コマの誤報削減シミュレーション用 `Bison`（`bsn`）決済イベントログ
  - `cheetah_order_events.jsonl`：第4コマの検知漏れ防止シミュレーション用 `Cheetah`（`cht`）注文APIログ
  - `beaver_worker_metrics.jsonl`：第5コマの5分間平均・段階閾値シミュレーション用 `Beaver`（`bvr`）CPU時系列データ
- `sample_configs/`
  - `bison_monitor_noisy.json`：第3コマ改修用（環境未分離・リトライ途中発報で誤報が多発するルール）
  - `cheetah_monitor_narrow.json`：第4コマ改修用（エラーコード決め打ちでサイレント障害を起こすルール）
  - `beaver_metric_spiky.json`：第5コマ前半改修用（1分瞬間値でスパイク誤報を起こすメトリクスルール）
  - `notification_bad_template.json`：第5コマ後半改修用（情報不足の悪い通知テンプレート例）
- `sql/`
  - `init_caldera_mock.sql`：`Caldera` 2層DB（`event_db.raw_events` ＆ `core_db.incidents`）のスキーマと検証用データ定義
- `scripts/`（すべて Python 3 標準ライブラリのみで動作）
  - `inspect_logs.py`：JSONLログの環境・システム・レベル集計とフィルタ抽出ツール（第1・6コマ）
  - `run_caldera_sql_sim.py`：内蔵SQLite上で `event_db` と `core_db` の2層DBを構築し `-q` / `-f` でSQLを実行するツール（第2・4・6コマ）
  - `evaluate_log_monitor.py`：ログ監視ルールJSONの誤報（False Positive）・検知漏れ（Missed Incident）を自動採点するシミュレータ（第3・4・6コマ）
  - `evaluate_metric_rule.py`：時系列メトリクスに対するウィンドウ平均・Warning/Critical/Recovery遷移シミュレータ（第5コマ）
  - `render_alert_preview.py`：通知テンプレートの変数展開プレビューと必須情報検査ツール（第5コマ）
  - `inspect_vol2_submission.py`：第6コマ（Vol.2 総仕上げ演習）の全3成果物を一括検査するセルフチェッカー
- `missions/vol2_capstone/`
  - `mission_brief.md`、`report_template.md`、`otter_batch_logs.jsonl`：第6コマの要件定義書・レポート雛形・`Otter`（`otr`）バッチログ
