-- ⚠️ 第4コマ改修用スターター：次巻の Datadog custom_queries に載せると障害になる欠陥があります！
--   1. SELECT * を使っており、数値メトリクス列（freshness_delay_minutes 等）が算出されていない
--   2. 注文ID (order_id) のような超高カーディナリティ列が含まれておりタグ爆発を起こす
--   3. SnowSQL の `&env_db` 変数置換および NULL ガード (`COALESCE`) が使われていない

SELECT *
FROM ORC_PRD_DWH.STAGING.RAW_ORDER_INGEST_QUEUE;
