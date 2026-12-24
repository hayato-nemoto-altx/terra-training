# 第3コマ：SnowSQL CLI 実践操作（-f ファイル実行・-D 変数置換）とロード失敗履歴のメタデータ調査（約40分）

今朝、`Orca` データマートの運用チャンネルに「`FACT_ORDERS`（注文マート）の一部データが取り込まれておらず、`COPY INTO` でロードエラーが出た模様！」という連絡が入りました。
第3コマでは、**SnowSQL CLI のファイル実行（`-f`）と変数置換（`-D`）** を駆使してリアルタイムの **`INFORMATION_SCHEMA.COPY_HISTORY`** を調査し、上流の `Otter`（`otr`）が出力したどの S3 Parquet ファイルが・何のエラーで失敗したのかを特定します！

---

## Step 1. 作業ブランチを切り、スターター調査 SQL の罠を確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c4vol1-snowsql-load-history

mkdir -p sql_work configs
cp 05_playground/sql/02_check_load_errors.sql sql_work/02_check_load_errors.sql
```

まずはコピー直後の `sql_work/02_check_load_errors.sql` をそのまま SnowSQL 互換シミュレータで実行してみましょう！

```bash
python3 05_playground/scripts/run_local_snowsql_sim.py   -D env_db=ORC_PRD_DWH   -D lookback_hours=24   -f sql_work/02_check_load_errors.sql
```

### なぜ結果が `0 rows`（検知漏れ！）になったのか？
スターター SQL を見ると、`FROM SNOWFLAKE.ACCOUNT_USAGE.COPY_HISTORY` を参照しています！
座学②で学んだ通り、**`ACCOUNT_USAGE` には最大45分〜3時間の反映遅延がある** ため、15分前に起きたばかりの最新ロード失敗がまだ反映されておらず **`0 rows`（異常なしと誤認！）** になってしまったのです。さらにデータベース名もハードコードされており `-D env_db=...` が効いていません。

---

## Step 2. リアルタイムの `INFORMATION_SCHEMA.COPY_HISTORY` と `&変数置換` を使った調査 SQL へ改修する

VS Code で `sql_work/02_check_load_errors.sql` を開き、リアルタイム参照可能な `&env_db.INFORMATION_SCHEMA.COPY_HISTORY` テーブル関数を使い、失敗または部分失敗（`LOAD_FAILED` / `PARTIALLY_LOADED`）だけを新しい順に抽出する以下の SQL に書き換えて保存しましょう。

```sql
-- =============================================================================
-- Orca (orc) リアルタイム COPY ロード失敗履歴調査クエリ (SnowSQL -f / -D 対応)
-- 実行例: snowsql ... -o variable_substitution=true -D env_db=ORC_PRD_DWH -D lookback_hours=24 -f sql_work/02_check_load_errors.sql
-- =============================================================================

SELECT
    table_name,
    file_name,
    status,
    row_count,
    row_parsed,
    error_count,
    first_error_message,
    last_load_time
FROM TABLE(&env_db.INFORMATION_SCHEMA.COPY_HISTORY(
    TABLE_NAME => '&env_db.MARTS.FACT_ORDERS',
    START_TIME => DATEADD(HOUR, -&lookback_hours, CURRENT_TIMESTAMP())
))
WHERE status IN ('LOAD_FAILED', 'PARTIALLY_LOADED')
   OR error_count > 0
ORDER BY last_load_time DESC;
```

---

## Step 3. SnowSQL CLI（`-f` / `-D`）で再実行し、破損ファイルとエラー真因を特定する！

```bash
python3 05_playground/scripts/run_local_snowsql_sim.py   -D env_db=ORC_PRD_DWH   -D lookback_hours=24   -f sql_work/02_check_load_errors.sql
```
> *(※実 Snowflake トライアル＋本物の `snowsql` CLI をお使いの方も、`snowsql -a "$SNOWFLAKE_ACCOUNT" -u ORCA_DATADOG_MON_USER --private-key-path .keys/orca_mon_rsa_key.p8 -o variable_substitution=true -D env_db=ORC_PRD_DWH -D lookback_hours=24 -f sql_work/02_check_load_errors.sql` と全く同じオプション体系で実行できます！)*

### 実行結果から特定された真因！
リアルタイムの `INFORMATION_SCHEMA` を見に行ったことで、隠れていた2件のロード異常が即座に表示されました！
1. **`s3://tmr-prd-otter-clean/orders/2026-12-24/part_03_corrupt.parquet`**：`status = 'LOAD_FAILED'`（`error_count = 142`、エラー内容：`Numeric value 'N/A' is not recognized in column TOTAL_AMOUNT`）
2. **`s3://tmr-prd-otter-clean/orders/2026-12-24/part_04_partial.parquet`**：`status = 'PARTIALLY_LOADED'`（`error_count = 3`）

特定した調査エビデンスを `configs/load_error_finding.json` に記録し、検査スクリプトで裏取りしましょう。

```bash
cat << 'EOF' > configs/load_error_finding.json
{
  "metadata_source_used": "INFORMATION_SCHEMA.COPY_HISTORY",
  "why_not_account_usage": "ACCOUNT_USAGE has up to 45m-3h latency and misses recent load failures",
  "failed_target_table": "FACT_ORDERS",
  "primary_corrupt_file": "s3://tmr-prd-otter-clean/orders/2026-12-24/part_03_corrupt.parquet",
  "failed_error_count": 142
}
EOF

python3 05_playground/scripts/inspect_c4vol1_submission.py   --mode load-history   --load-sql sql_work/02_check_load_errors.sql   --finding configs/load_error_finding.json
```

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add sql_work/02_check_load_errors.sql configs/load_error_finding.json
git commit -m "Course 4 Vol.1 第3コマ：SnowSQL 変数置換と INFORMATION_SCHEMA.COPY_HISTORY によるロード失敗特定"
git push -u origin feature/c4vol1-snowsql-load-history
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
