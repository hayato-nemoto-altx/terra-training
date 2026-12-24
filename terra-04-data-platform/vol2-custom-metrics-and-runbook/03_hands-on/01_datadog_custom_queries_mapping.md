# 第1コマ：Datadog custom_queries マッピング定義とカラム順・高カーディナリティ・コスト検証（約35分）

いよいよ Course 4 / Vol.2 の実践スタートです！
第1コマでは、Vol.1 の最終コマで SnowSQL 試作・検証した「データ鮮度遅延（Freshness）」と「ステージング取込キュー滞留（Backlog）」の2本の SQL を、Datadog Agent の Snowflake インテグレーション設定ファイル（`datadog_work/snowflake_conf.yaml`）の **`custom_queries`** に組み込みます。

初期スターター（`snowflake_custom_queries_starter.yaml`）には、現場でコスト炎上とメトリクス破損を起こす4つの典型ミスが仕込まれています。まずは検証ツールでそれをあぶり出してから完璧な定義へ改修しましょう！

---

## Step 1. 作業ブランチを切り、壊れた初期 YAML を検証ツールにかける

`vol2-custom-metrics-and-runbook` 直下にいることを確認してブランチを作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/c4vol2-custom-queries

mkdir -p datadog_work
cp 05_playground/datadog_conf/snowflake_custom_queries_starter.yaml datadog_work/snowflake_conf.yaml
```

同梱の `validate_custom_queries.py` を実行してみましょう！このツールは YAML の構文・コスト・セキュリティ検査だけでなく、内蔵の擬似 Snowflake エンジンで YAML 内の `query:` を実際に実行し、`columns:` マッピング通りに Datadog メトリクスが生成できるかまで実動テストします。

```bash
python3 05_playground/scripts/validate_custom_queries.py   --conf datadog_work/snowflake_conf.yaml
```

### 検出された4つの致命的ミス
1. **平文パスワード認証＋`LARGE` ウェアハウス指定**：`password:` が直書きされており、しかも `warehouse: ANALYTICS_LARGE_WH` が指定されている（RSAキーペア認証 `authenticator: SNOWFLAKE_JWT` と `ORC_PRD_MON_WH` にすべき！）。
2. **`min_collection_interval: 15`（15秒間隔）**：15秒ごとに SQL を投げているため、ウェアハウスが24時間一度もスリープできずクレジットが枯渇する。
3. **高カーディナリティタグ爆発**：`order_id` を `type: tag` に指定してしまっている。
4. **SQL の列順と `columns` の型不一致**：SQL の1列目が数値で2列目が文字列なのに、`columns` 側が逆になっており `gauge` 変換エラーでクラッシュしている。

---

## Step 2. 省コスト・RSA鍵認証・正確な位置マッピングを備えた `snowflake_conf.yaml` を実装する

VS Code で `datadog_work/snowflake_conf.yaml` を開き、以下の本番仕様に書き換えて保存しましょう！

```yaml
init_config:

instances:
  - account: "${SNOWFLAKE_ACCOUNT}"
    user: "ORCA_DATADOG_MON_USER"
    role: "ORCA_DATADOG_MON_ROLE"
    warehouse: "ORC_PRD_MON_WH"
    database: "ORC_PRD_DWH"
    schema: "MARTS"
    authenticator: "SNOWFLAKE_JWT"
    private_key_path: "/etc/datadog-agent/keys/orca_mon_rsa_key.p8"

    # 15分(900秒)間隔にすることで、60秒AUTO_SUSPENDのXSMALLウェアハウスを14分間しっかりスリープさせる！
    min_collection_interval: 900
    only_custom_queries: true

    tags:
      - "tenant:terramart"
      - "system:orca"
      - "sys_code:orc"
      - "env:prd"
      - "managed_by:datadog_agent"

    custom_queries:
      - metric_prefix: "terra.orca"
        query: |
          SELECT
            'FACT_ORDERS' AS mart_table,
            'cht' AS source_sys_code,
            COALESCE(TIMESTAMPDIFF(MINUTE, MAX(loaded_at), CURRENT_TIMESTAMP()), 9999) AS freshness_delay_minutes,
            COUNT(*) AS total_rows
          FROM ORC_PRD_DWH.MARTS.FACT_ORDERS
          UNION ALL
          SELECT
            'FACT_PAYMENTS' AS mart_table,
            'bsn' AS source_sys_code,
            COALESCE(TIMESTAMPDIFF(MINUTE, MAX(loaded_at), CURRENT_TIMESTAMP()), 9999) AS freshness_delay_minutes,
            COUNT(*) AS total_rows
          FROM ORC_PRD_DWH.MARTS.FACT_PAYMENTS
          UNION ALL
          SELECT
            'DIM_INVENTORY' AS mart_table,
            'bvr' AS source_sys_code,
            COALESCE(TIMESTAMPDIFF(MINUTE, MAX(loaded_at), CURRENT_TIMESTAMP()), 9999) AS freshness_delay_minutes,
            COUNT(*) AS total_rows
          FROM ORC_PRD_DWH.MARTS.DIM_INVENTORY
        columns:
          - name: "mart_table"
            type: "tag"
          - name: "source_sys_code"
            type: "tag"
          - name: "mart.freshness_delay_minutes"
            type: "gauge"
          - name: "mart.total_rows"
            type: "gauge"

      - metric_prefix: "terra.orca"
        query: |
          SELECT
            source_sys_code,
            COUNT(*) AS pending_stage_rows,
            COALESCE(TIMESTAMPDIFF(MINUTE, MIN(enqueued_at), CURRENT_TIMESTAMP()), 0) AS oldest_pending_minutes
          FROM ORC_PRD_DWH.STAGING.RAW_ORDER_INGEST_QUEUE
          WHERE ingest_status = 'PENDING'
          GROUP BY source_sys_code
        columns:
          - name: "source_sys_code"
            type: "tag"
          - name: "staging.pending_rows"
            type: "gauge"
          - name: "staging.oldest_pending_minutes"
            type: "gauge"
```

---

## Step 3. 実クエリ変換プレビューとコスト・カーディナリティ検査を通す！

もう一度 `validate_custom_queries.py` を実行します！

```bash
python3 05_playground/scripts/validate_custom_queries.py   --conf datadog_work/snowflake_conf.yaml
```

ターミナルに変換後のカスタムメトリクス一覧（`terra.orca.mart.freshness_delay_minutes` の `mart_table:FACT_ORDERS` = `195.0` 等）がプレビュー出力され、**`✅ PASS: custom_queries のセキュリティ・省コスト間隔・低カーディナリティ・SQL列型マッピングすべて合格です！`** と表示されます！

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add datadog_work/snowflake_conf.yaml
git commit -m "Course 4 Vol.2 第1コマ：Orca 鮮度・滞留監視の Datadog custom_queries 定義を実装"
git push -u origin feature/c4vol2-custom-queries
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します（第4コマの総合演習でこの YAML に3本目の「倉庫別欠品クエリ」を追加します！）。
