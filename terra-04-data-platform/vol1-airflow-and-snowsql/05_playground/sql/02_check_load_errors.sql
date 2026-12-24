-- ⚠️ 第3コマ改修用スターター：直近発生したロード失敗を見逃す2つの欠陥があります！
--   1. 最大45分〜3時間の反映遅延がある SNOWFLAKE.ACCOUNT_USAGE.COPY_HISTORY を見ているため直近の失敗が 0件 になる
--   2. データベース名がハードコードされており、SnowSQL の `-D env_db=...` / `-D lookback_hours=...` 変数置換に対応していない

SELECT
    table_name,
    file_name,
    status,
    error_count,
    first_error_message,
    last_load_time
FROM SNOWFLAKE.ACCOUNT_USAGE.COPY_HISTORY
WHERE table_catalog_name = 'ORC_PRD_DWH'
  AND table_name = 'FACT_ORDERS'
  AND status = 'LOAD_FAILED';
