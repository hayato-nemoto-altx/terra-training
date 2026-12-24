# 第3コマ：上流 Airflow スケジューラ停止から下流 Snowflake 鮮度遅延までの波及切り分け（約40分）

第2コマでリリースした `Orca` 鮮度モニターが、翌朝 `07:15` に早速本番アラートを鳴らしました！
しかも鳴ったのは1通ではなく、**`FACT_ORDERS`・`FACT_PAYMENTS`・`DIM_INVENTORY` の全3マートテーブルすべてで一斉に鮮度遅延 Critical が発報し、続いてステージングキュー滞留も発報する「波及障害（Cascade Failure）」** です。

第3コマでは、下流（Snowflake）➔ 中流（`Otter` S3 出力）➔ 上流（Airflow Host `orc-prd-afw01`）の3層スナップショットログを横断調査し、「見かけの症状」に惑わされず **最上流の真因（Root Cause）** を特定して切り分けレポートを作成します！

---

## Step 1. 作業ブランチを切り、3層パイプラインの障害タイムラインを横断スキャンする

```bash
git checkout main
git pull origin main
git checkout -b feature/c4vol2-cascade-triage
```

同梱の波及障害調査ツール `analyze_pipeline_cascade.py` を使って、`05_playground/incident_cascade/` に採取された今朝の3層エビデンス（① Snowflake 状態、② `Otter` クレンジング出力ログ、③ Airflow Scheduler ＆ OS ログ）を時系列で並べてみましょう！

```bash
python3 05_playground/scripts/analyze_pipeline_cascade.py   --dump-dir 05_playground/incident_cascade
```

さらに自分の目でも生の Airflow システムログ末尾を確認します。
```bash
tail -n 15 05_playground/incident_cascade/airflow_scheduler_host.log
```

---

## Step 2. 3層の事実（エビデンス）から「何が無実で、何が真因か」を切り分ける

出力されたタイムラインを冷静に突き合わせましょう！

1. **下流（Snowflake `ORC_PRD_DWH`）の確認**：
   - `FACT_ORDERS`、`FACT_PAYMENTS`、`DIM_INVENTORY` の全3テーブルとも、最終 `loaded_at` が **`06:00:12Z` で綺麗にピタリと止まっている**。
   - `INFORMATION_SCHEMA.COPY_HISTORY` を見ても、`06:00` 以降のロードエラーは **`0件`**（そもそも `06:00` 以降、Snowflake に `COPY INTO` クエリ自体が1本も飛んできていない！＝ **Snowflake は無実**）。
2. **中流（`Otter`［`otr`］ログクレンジング基盤）の確認**：
   - `Otter` は `07:00` も `07:15` も正常に稼働し、S3 バケットへ綺麗な Parquet ファイルを出力し続けている（＝ **`Otter` も無実**）。
3. **上流（Airflow オーケストレータ `orc-prd-afw01`）の確認**：
   - `airflow_scheduler_host.log` を見ると、**`06:04:51Z` に `/var/log/airflow/scheduler` パーティションが未ローテートのデバッグログにより `100% Full (ENOSPC: No space left on device)` に達し、Airflow Scheduler プロセスがハング停止（Heartbeat 途絶）** していた！
   - その結果、`07:00` 定時の `orca_daily_mart_etl` DagRun がスケジュールされず、下流の全マートの鮮度が `60分` を超えた `07:15` に一斉発報した——という因果関係が完全に繋がりました！

---

## Step 3. 波及障害の切り分け結論 JSON を作成して自動検証＆PRマージする

特定した因果関係と暫定復旧・恒久対策を `triage_work/cascade_root_cause.json` に構造化記録し、検証を通します。

```bash
mkdir -p triage_work
cat << 'EOF' > triage_work/cascade_root_cause.json
{
  "incident_summary": "Airflow Scheduler 停止から波及した Orca 全3マート一斉鮮度遅延",
  "symptom_layer": {
    "system": "orca",
    "sys_code": "orc",
    "affected_tables": ["FACT_ORDERS", "FACT_PAYMENTS", "DIM_INVENTORY"],
    "last_successful_load_utc": "2026-12-24T06:00:12Z",
    "snowflake_copy_errors_since_0600": 0
  },
  "root_cause_layer": {
    "host": "orc-prd-afw01",
    "component": "airflow-scheduler",
    "stopped_at_utc": "2026-12-24T06:04:51Z",
    "error_code": "ENOSPC",
    "detail": "/var/log/airflow/scheduler disk 100% full due to unrotated scheduler debug logs"
  },
  "recovery_actions": {
    "immediate": "truncate unrotated scheduler log on orc-prd-afw01, restart airflow-scheduler, and backfill 07:00 DagRun",
    "permanent": "enable logrotate for /var/log/airflow/* and add disk usage >= 80% + scheduler heartbeat alert"
  }
}
EOF

python3 05_playground/scripts/analyze_pipeline_cascade.py   --dump-dir 05_playground/incident_cascade   --verify-triage triage_work/cascade_root_cause.json
```

`✅ PASS: 波及障害の最上流真因（orc-prd-afw01 ENOSPC による Scheduler 停止）と復旧手順が正確に特定されました！` と出たら、コミット＆PRセルフマージを行います。

```bash
git status
git add triage_work/cascade_root_cause.json
git commit -m "Course 4 Vol.2 第3コマ：Airflow Scheduler ENOSPC停止からSnowflake鮮度遅延への波及切り分け完了"
git push -u origin feature/c4vol2-cascade-triage
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
