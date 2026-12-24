# 座学①：Airflow の DAG / Task 階層と失敗伝播（up_for_retry / upstream_failed / failed）

## 1. Apache Airflow の基本構成要素

データパイプラインでは「①注文・決済ログを抽出する ➔ ②`Otter` でクレンジングする ➔ ③Snowflake `Orca` へ `COPY INTO` でロードする ➔ ④件数整合性をチェックする」といった **順序依存のある複数処理** を実行します。これを Python コードで有向非巡回グラフとして定義・スケジュール実行するツールが **Apache Airflow** です。

* **DAG（Directed Acyclic Graph）**：パイプライン全体の設計図（例：`orca_daily_mart_etl`）。
* **Task**：DAG を構成する1つ1つの処理ステップ（例：`load_snowflake_orca_mart`）。
* **DagRun / TaskInstance**：「2026-12-24 02:00 実行回」のように、特定の日時で実際に動いた個別の実行インスタンス。

---

## 2. バッチ監視で最も重要な「Task 状態遷移」と2つのアンチパターン

Airflow の TaskInstance は、障害時にいきなり異常終了するわけではありません。以下の順序で状態（State）が遷移します。

```text
[queued] ──▶ [running]
                 │ (1回目・2回目の通信瞬断等でエラー発生)
                 ▼
          [up_for_retry]  ◀── ⚠️ アンチパターン①：ここで緊急架電すると誤報だらけになる！
                 │            (5分後の自動リトライで成功すれば業務影響はゼロ)
                 │
                 │ (retries=2 の上限を使い切っても失敗！)
                 ▼
             [failed]     ◀── 🚨 ここが「本当に人間が介入すべき確定失敗（真因タスク）」！
                 │
                 ▼ (後続の全下流タスクへ自動的に伝播)
         [upstream_failed] ◀── ⚠️ アンチパターン②：これも全部個別発報させると、
                               1個の障害で 10通〜20通のアラート嵐（何が真因か不明）になる！
```

### 正しい Airflow バッチ監視の3原則

1. **`up_for_retry`（リトライ待機中）は緊急通知から除外する**
   `Course 0 / Vol.2` で学んだ `is_final_attempt: true` と全く同じ原則です。一時的なネットワーク瞬断や Snowflake ウェアハウス起動待ちは Airflow の `retries=2, retry_delay=timedelta(minutes=3)` に任せ、すべて失敗して **`state == "failed"`** に確定した時点で Critical アラートを発報します。
2. **`upstream_failed`（上流失敗による未実行）を除外し、「最初にこけた真因タスク」だけを通知する**
   5段階のパイプラインの2番目（`extract_bison_payments`）が `failed` になると、3番目・4番目・5番目は自動的に `upstream_failed` になります。監視条件を `state == "failed"`（`upstream_failed` を含めない）に絞ることで、**「`extract_bison_payments` が失敗しました！」というピンポイントの1通だけ** がオンコール担当者に届きます。
3. **「そもそも起動していない（サイレント停止）」を SLA / Heartbeat で防ぐ**
   Airflow の **Scheduler プロセス自体がフリーズ** したり、DAG が誤って `Paused`（一時停止）にされたりすると、`failed` タスクは **0件** のままバッチが1回も動かなくなります。「失敗件数」の監視だけではこのサイレント停止を見逃すため、必ず **① Scheduler ハートビート監視** と **② 下流テーブルのデータ鮮度（Freshness）監視（第4コマで実装！）** を組み合わせます。
