# 第4コマ：SnowSQL で試作するデータ鮮度遅延＆注文取り込みキュー滞留監視クエリ【Vol.1総仕上げ】（約45分）

Course 4 / Vol.1 の総仕上げとなる第4コマです！

次巻（Vol.2）では、Datadog Agent の Snowflake インテグレーション（`custom_queries`）を使って、Snowflake 内部の業務状態メトリクスを定期収集し Terraform モニターで監視します。しかし、いきなり YAML 設定ファイルの中に未検証の SQL を書くと、カラムの型不一致や `NULL` 処理漏れ、高カーディナリティタグ爆発を起こして失敗します。

そこで今回は **SnowSQL で事前に監視用 SQL を試作・検証する実務フロー** として、① **3大マートテーブルのデータ鮮度遅延（`freshness_delay_minutes`）算出 SQL** と、② **ステージング取込キューの未処理滞留（`pending_stage_rows`, `oldest_pending_minutes`）算出 SQL** を完成させ、Vol.1 全体の総仕上げセルフチェッカーを通して Pull Request を完結させます！

---

## Step 1. 作業ブランチを切り、スターター SQL とレポート雛形を準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/c4vol1-freshness-capstone

mkdir -p sql_work reports
cp 05_playground/sql/03_freshness_and_queue_metrics.sql sql_work/03_freshness_and_queue_metrics.sql
cp 05_playground/missions/vol1_capstone/report_template.md reports/vol1_investigation_report.md
```

---

## Step 2. データ鮮度（Freshness）＆ キュー滞留（Backlog）監視クエリを実装する

次巻で Datadog `custom_queries` にそのまま載せるための重要な SQL 設計ルールが3つあります。
1. **`SELECT *` 禁止・カラム名と順序の明確化**：タグにする文字列カラム（`mart_table` や `source_sys_code` などの **低カーディナリティ列** ※注文IDのような何百万種類もある列をタグにするのは厳禁！）と、メトリクス（`gauge`）にする数値カラムだけを明示します。
2. **テーブル空っぽ時や滞留 `0件` 時の `NULL` ガード（`COALESCE`）**：`COUNT(*)` 以外の `MAX()` や `TIMESTAMPDIFF()` は対象行が0件だと `NULL` を返すため、`COALESCE(..., 0)` で必ず数値 `0` が返るように保護します。
3. **SnowSQL 変数（`&env_db`）による環境切り替え対応**：`ORC_DEV_DWH` でも `ORC_PRD_DWH` でも同じ SQL ファイルを `-D env_db=...` で使い回せるようにします。

VS Code で `sql_work/03_freshness_and_queue_metrics.sql` を開き、以下の2クエリを実装して保存しましょう！

```sql
-- =============================================================================
-- Orca (orc) DWH データ鮮度遅延 (Freshness) ＆ ステージング滞留 (Backlog) 監視クエリ
-- 次巻 (Vol.2) の Datadog custom_queries へそのまま組み込む本番監視用 SQL
-- =============================================================================

-- [Query 1] 主要3マートテーブル別の最終ロードからの経過分数 (freshness_delay_minutes)
SELECT
    'FACT_ORDERS' AS mart_table,
    'cht' AS source_sys_code,
    COALESCE(TIMESTAMPDIFF(MINUTE, MAX(loaded_at), CURRENT_TIMESTAMP()), 9999) AS freshness_delay_minutes,
    COUNT(*) AS total_rows
FROM &env_db.MARTS.FACT_ORDERS
UNION ALL
SELECT
    'FACT_PAYMENTS' AS mart_table,
    'bsn' AS source_sys_code,
    COALESCE(TIMESTAMPDIFF(MINUTE, MAX(loaded_at), CURRENT_TIMESTAMP()), 9999) AS freshness_delay_minutes,
    COUNT(*) AS total_rows
FROM &env_db.MARTS.FACT_PAYMENTS
UNION ALL
SELECT
    'DIM_INVENTORY' AS mart_table,
    'bvr' AS source_sys_code,
    COALESCE(TIMESTAMPDIFF(MINUTE, MAX(loaded_at), CURRENT_TIMESTAMP()), 9999) AS freshness_delay_minutes,
    COUNT(*) AS total_rows
FROM &env_db.MARTS.DIM_INVENTORY;

-- [Query 2] ステージング取込キューのシステム別未処理滞留件数と最古滞留分数
SELECT
    source_sys_code,
    COUNT(*) AS pending_stage_rows,
    COALESCE(TIMESTAMPDIFF(MINUTE, MIN(enqueued_at), CURRENT_TIMESTAMP()), 0) AS oldest_pending_minutes
FROM &env_db.STAGING.RAW_ORDER_INGEST_QUEUE
WHERE ingest_status = 'PENDING'
GROUP BY source_sys_code
ORDER BY pending_stage_rows DESC;
```

---

## Step 3. SnowSQL シミュレータで鮮度異常テーブルとキュー滞留を実測確認する！

さっそく実行して結果テーブルを読み解きましょう！

```bash
python3 05_playground/scripts/run_local_snowsql_sim.py   -D env_db=ORC_PRD_DWH   -f sql_work/03_freshness_and_queue_metrics.sql
```

### 実行結果から判明する DWH の現在ステータス
* **Query 1（データ鮮度）**：
  - `FACT_PAYMENTS`（`bsn`）：`freshness_delay_minutes = 12` 分（正常：15分SLA以内）
  - `DIM_INVENTORY`（`bvr`）：`freshness_delay_minutes = 14` 分（正常：15分SLA以内）
  - **`FACT_ORDERS`（`cht`）**：第3コマで見つけた Parquet 破損エラーの影響で更新が止まり、**`freshness_delay_minutes = 195` 分（3時間超の重大な鮮度遅延！）** になっていることが数値で鮮明に捉えられました！
* **Query 2（ステージング滞留）**：
  - `cht`（注文キュー）に未処理 `PENDING` レコードが滞留し、`oldest_pending_minutes` が膨らんでいることも一目で確認できます。

---

## Step 4. 調査サマリーレポートを記入し、Vol.1 全4コマ統合セルフチェッカーを通す！

VS Code で `reports/vol1_investigation_report.md` を開き、第1〜4コマの設計判断と調査結果（`TODO:` 箇所すべて）を自分の言葉で記入して保存します。

準備ができたら、Vol.1 全体の総仕上げ一括検査スクリプトを実行しましょう！

```bash
python3 05_playground/scripts/inspect_c4vol1_submission.py   --mode all   --airflow-rule configs/orca_airflow_alert_rule.json   --role-sql sql_work/01_setup_monitoring_role.sql   --load-sql sql_work/02_check_load_errors.sql   --finding configs/load_error_finding.json   --metrics-sql sql_work/03_freshness_and_queue_metrics.sql   --report reports/vol1_investigation_report.md
```

**`🎉 Course 4 / Vol.1 全4コマの検査項目をすべてクリアしました！`** と表示されれば合格です！

---

## Step 5. PR セルフレビュー＆セルフマージで Vol.1 を完走する！

`git status` を実行し、**`.keys/`（RSA秘密鍵 `.p8`）や `.env` が絶対に追跡対象に含まれていないこと** を指差し確認してからコミット＆プッシュします。

```bash
git status
git add configs/orca_airflow_alert_rule.json         configs/load_error_finding.json         sql_work/*.sql         reports/vol1_investigation_report.md
git commit -m "Course 4 Vol.1 総仕上げ：Orca データ鮮度・滞留監視SQL試作とAirflow/Snowflake監視基盤整備を完了"
git push -u origin feature/c4vol1-freshness-capstone
```

GitHub 上で Pull Request を作成し、`Files changed` をセルフレビューして `main` へマージ（その後 `git checkout main && git pull origin main`）してください。

**Course 4 / Vol.1（Airflowバッチ監視 ＆ Snowflake最小権限・SnowSQL調査編）完走おめでとうございます！**
次の **Vol.2（`vol2-custom-metrics-and-runbook`）** では、今回 SnowSQL で試作した SQL を **Datadog `custom_queries` にマッピングして Terraform モニター化（`Canyon` / `Mesa` Webhook 発報連動）** し、倉庫別在庫欠品監視と **本番変更リリース手順書（Runbook）** を仕上げて Course 4 を完結させます！
