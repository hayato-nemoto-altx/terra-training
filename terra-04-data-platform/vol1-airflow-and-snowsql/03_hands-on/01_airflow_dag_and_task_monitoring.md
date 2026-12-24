# 第1コマ：ローカル Airflow で体験する Orca 日次バッチの確定失敗監視設計（約35分）

いよいよ Course 4（データ基盤 `Orca` 監視編）の実践スタートです！
第1コマでは、`TerraMart` の売上・在庫データマートを構築する Airflow DAG **`orca_daily_mart_etl`**（5ステップ構成）の動きを確認し、「リトライ途中の誤報」「下流連鎖によるアラート嵐」「スケジューラ停止によるサイレント鮮度停止」の3大事故をすべて防ぐバッチ監視ルールを設計します。

---

## Step 1. 作業ブランチを切り、`orca_daily_mart_etl` DAG の5ステップ依存関係を確認する

`vol1-airflow-and-snowsql` 直下にいることを確認してブランチを作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/c4vol1-airflow-monitoring
```

VS Code で `05_playground/airflow/dags/orca_daily_mart_etl.py` を開いてパイプラインの依存順序を確認しましょう。

```text
[1. extract_cheetah_orders] ──▶ [2. extract_bison_payments] ──▶ [3. cleanse_via_otter]
                                                                        │
      [5. verify_mart_row_count] ◀── [4. load_snowflake_orca_mart] ◀────┘
```
全タスクに `retries=2`（最大2回リトライ＝計3回試行）と DAG 全体の `sla=timedelta(minutes=30)` が設定されています。

---

## Step 2. ダメな初期バッチ監視ルールが起こす「誤報＋アラート嵐＋サイレント見逃し」を体験する

スターターの監視設定を `configs/orca_airflow_alert_rule.json` にコピーし、3日間のバッチ稼働シナリオ（Day 1：一時瞬断リトライ回復、Day 2：決済抽出タスク確定失敗、Day 3：Airflow スケジューラ自体がハング停止）を再現するシミュレータに掛けてみましょう！

```bash
mkdir -p configs
cp 05_playground/airflow/airflow_alert_noisy_starter.json configs/orca_airflow_alert_rule.json

python3 05_playground/scripts/run_airflow_sim.py   --dag 05_playground/airflow/dags/orca_daily_mart_etl.py   --rule configs/orca_airflow_alert_rule.json
```
> *(※Docker が使える方で実物の Airflow Web UI も覗いてみたい場合は、`docker compose -f 05_playground/airflow/docker-compose.yml up -d` でローカル Airflow Standalone を立ち上げることもできます。)*

### シミュレーションで判明した3つの問題
1. **Day 1（誤報 `2件`）**：`extract_cheetah_orders` が1回目・2回目に一時タイムアウト（`up_for_retry`）になったあと3回目で正常完了（`success`）したのに、`up_for_retry` で緊急アラートを鳴らしてしまった。
2. **Day 2（通知嵐 `4通`）**：2番目の `extract_bison_payments` が確定失敗（`failed`）した際、後続の3タスク（`upstream_failed`）まで全部個別発報してしまい、どのタスクが真因か一目で分からなくなった。
3. **Day 3（検知漏れ `1件`）**：Airflow Scheduler が停止して `02:00` を過ぎても DagRun が1件も起動しなかったのに、`enable_sla_and_scheduler_heartbeat_alert: false` だったため **完全沈黙（サイレント障害）** になった！

---

## Step 3. 確定失敗（`failed`）限定 ＋ スケジューラ死活・SLA 監視ルールへ改修する

VS Code で `configs/orca_airflow_alert_rule.json` を開き、座学①の3原則を反映した以下の設計に書き換えて保存します。

```json
{
  "monitor_name": "[CRITICAL][prd] TerraMart Orca Airflow 日次ETL確定失敗・SLA監視",
  "dag_id": "orca_daily_mart_etl",
  "target_env": "prd",
  "alert_on_task_states": [
    "failed"
  ],
  "ignore_task_states": [
    "up_for_retry",
    "upstream_failed"
  ],
  "enable_sla_and_scheduler_heartbeat_alert": true,
  "max_scheduler_heartbeat_gap_seconds": 60,
  "dag_sla_minutes": 30,
  "notify_target": "@webhook-terra-canyon-prd @platform-ops",
  "tags": {
    "tenant": "terramart",
    "system": "orca",
    "sys_code": "orc",
    "env": "prd",
    "managed_by": "airflow_monitor"
  }
}
```

もう一度シミュレータを実行して検証しましょう！

```bash
python3 05_playground/scripts/run_airflow_sim.py   --dag 05_playground/airflow/dags/orca_daily_mart_etl.py   --rule configs/orca_airflow_alert_rule.json
```

* **Day 1（自動リトライ成功）**：発報 `0回`（誤報ゼロ！）
* **Day 2（決済抽出確定失敗）**：真因の `extract_bison_payments` のみピンポイントで **`1回` 発報**（嵐ゼロ！）
* **Day 3（スケジューラ停止）**：ハートビート途絶＆SLA未達により確実に **`1回` 発報**（サイレント見逃しゼロ！）
* 総合判定：**`✅ PASS`**

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add configs/orca_airflow_alert_rule.json
git commit -m "Course 4 Vol.1 第1コマ：Orca Airflow バッチの確定失敗・スケジューラ死活監視ルールを設計"
git push -u origin feature/c4vol1-airflow-monitoring
```
GitHub で PR の `Files changed` を確認してセルフマージし、`git checkout main && git pull origin main` で同期します。
