# 座学②：収集間隔を踏まえた Terraform Monitor 設計と本番変更管理手順書（Runbook）の書き方

## 1. 15分間隔メトリクスに `last_5m` モニターを掛けると何が起きるか？

座学①の通り、Snowflake のカスタムメトリクスを **15分間隔（`min_collection_interval: 900`）** で収集するように設計したとき、Terraform で `datadog_monitor` を書く際に Web API 監視の手癖で以下のように書くと失敗します。

```hcl
# ❌ ダメな例：15分に1回しかデータが来ないのに「直近5分間の平均」を見ている！
query = "avg(last_5m):avg:terra.orca.mart.freshness_delay_minutes{env:prd} by {mart_table} >= 60"
```
15分に1点しかデータポイントが存在しないため、15分のうち10分間は「直近5分間のデータポイント＝0個」になり、評価不能（No Data）になるか状態がバタつきます。

### DWH カスタムメトリクス用 Monitor の3つの定石
1. **評価ウィンドウは収集間隔の2倍以上にする**：15分間隔（`900s`）のメトリクスなら **`last_30m`（または `last_1h`）** を指定します。これならウィンドウ内に常に2点以上のデータポイントが入り、安定した判定ができます。
2. **`require_full_window = false` を指定する**：デプロイ直後や30分ウィンドウの立ち上がり時にも、最初の異常データポイントが届いた時点で速やかに評価を開始させます。
3. **Multi Alert（`by {mart_table,source_sys_code}` や `by {warehouse_code,category}`）＋ `Canyon` Webhook 連携**：どのマートテーブル／どの倉庫で異常が起きたかを個別追跡し、Critical 時に `@webhook-terra-canyon-${var.env}` 経由で中核監視基盤 `Mesa` へ集約します。

---

## 2. 上流〜下流にまたがる「波及障害（Cascade Failure）」の切り分け原則

データパイプラインで障害が起きると、多くの場合 **複数のアラートが時間差で連鎖発報** します。
- `08:15`：`FACT_ORDERS` データ鮮度遅延アラート発報
- `08:20`：`FACT_PAYMENTS` / `DIM_INVENTORY` データ鮮度遅延アラート発報
- `08:25`：ステージングキュー滞留（`pending_stage_rows`）アラート発報

このとき、慌てて下流の Snowflake テーブルやウェアハウスばかり調べても解決しません。
**「複数テーブルの鮮度が同時に同じ時刻から止まっているなら、共通の上流オーケストレータ（Airflow）または中継基盤（`Otter`）を疑う」「特定1テーブルだけ止まっているなら、そのテーブル固有の `COPY_HISTORY` ロードエラーや個別ソースを疑う」** という切り分けツリーを持つことで、5分以内に最上流の真因（Root Cause）へ到達できます（第3コマで実践します！）。

---

## 3. 本番変更リリース手順書（Release Runbook）の必須5セクション

監視設定や DWH クエリの本番投入で「コードは合っていたのに手順ミスで誤報を鳴らした」「問題が出たときに焦って切り戻しを間違えた」という事故を防ぐのが **Runbook（作業手順書）** です。実務でレビュー通過する Runbook には必ず以下の5要素を含めます。

1. **変更概要と影響範囲**：対象システム（`Orca` / `orc`）、変更内容、想定される通知先（`Mesa` / `@platform-ops`）。
2. **事前確認（Pre-flight Check）**：Snowflake `ORC_PRD_MON_WH` の `AUTO_SUSPEND=60` 確認、RSA鍵ファイル配置確認、`stg` 環境での先行検証完了確認、リリース作業中の計画静観（Downtime）要否確認。
3. **リリース実施手順（Step-by-Step）**：コピペで迷わず実行できる正確なコマンド順序（Git タグ／ブランチ確認 ➔ Agent 設定反映 ➔ `terraform plan` での `0 to destroy` 確認 ➔ `terraform apply`）。
4. **正常性確認（Post-release Verification）**：メトリクス到着確認、Snowflake クエリ実行時間（数秒以内）とウェアハウス自動サスペンド確認、誤発報ゼロ確認。
5. **切り戻し判断基準と手順（Rollback Criteria & Steps）**：**「どのような定量条件（例：クエリ実行時間が15秒超、ウェアハウスが3分以上サスペンドしない、意図しない誤報が2件以上発報等）に該当したら作業を中止して切り戻すか」** の明確な基準と、`git revert` ➔ `terraform apply` による具体的な復旧コマンド。
