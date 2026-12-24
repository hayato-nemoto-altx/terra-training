# 座学①：Datadog custom_queries による SQL 結果からカスタムメトリクス（gauge / tag）への変換設計

Datadog Agent には公式の Snowflake インテグレーション（`snowflake.d/conf.yaml`）が組み込まれており、任意の SQL を定期実行してその結果セットを Datadog のカスタムメトリクスへ自動変換する **`custom_queries`** 機能があります。非常に強力ですが、設定を1箇所誤ると **「メトリクス破損」「Datadog 課金爆発」「Snowflake クレジット枯渇」** のいずれかを引き起こします。

---

## 1. 鉄則①：SQL の `SELECT` カラム順序と `columns` 定義は「順番（位置）」で1対1対応する！

`custom_queries` は SQL のカラム名（`AS xxx`）ではなく、**左から何番目のカラムか（Positional Mapping）** で `columns:` リストと突き合わせます。

```yaml
custom_queries:
  - metric_prefix: terra.orca
    query: |
      SELECT
        mart_table,               -- ① 1列目 (文字列)
        source_sys_code,          -- ② 2列目 (文字列)
        freshness_delay_minutes   -- ③ 3列目 (数値)
      FROM ...
    columns:
      - name: mart_table          # ① 1列目をタグ `mart_table:<値>` にする
        type: tag
      - name: source_sys_code     # ② 2列目をタグ `source_sys_code:<値>` にする
        type: tag
      - name: mart.freshness_delay_minutes  # ③ 3列目をメトリクス `terra.orca.mart.freshness_delay_minutes` (gauge) にする
        type: gauge
```

* もし SQL が3列返しているのに `columns:` に2つしか書かなかったり、タグ列と数値列の順番を取り違えたりすると、文字列を `float` に変換できずにパースエラーとなり **メトリクスが1件も送信されなくなります**。
* そのため、必ず `Course 4 / Vol.1` で行ったように **先に SnowSQL で出力カラム順と型（`NULL` が返らないよう `COALESCE` 済みか）を確かめてから YAML に転記** します。

---

## 2. 鉄則②：高カーディナリティ列（`order_id` / `sku_id` / `user_id`）を絶対に `type: tag` にしない！

Datadog のカスタムメトリクス課金枠は、メトリクス名だけでなく **「タグ値の組み合わせ総数（ユニークな時系列数＝カーディナリティ）」** でカウントされます。

* **❌ 大事故の例**：商品マスタ（`sku_id`：50,000種類）をそのまま `SELECT sku_id, stock_qty FROM DIM_INVENTORY` として `sku_id` を `type: tag` に指定 ➔ たった1つの監視クエリで **50,000 カスタムメトリクス** が発生し、契約枠を一瞬で超過！
* **✅ 正しい設計**：SQL の側で **`GROUP BY warehouse_code, category`** に集約して「倉庫（3拠点）× カテゴリ（5種）＝ **最大15組み合わせ**」の欠品件数 `COUNT(*)` にしてから `type: tag` にマッピングします。タグのユニーク組み合わせ数は多くても数十〜数百以内に収めるのが鉄則です。

---

## 3. 鉄則③：`min_collection_interval: 900` でウェアハウスをしっかり眠らせる

Datadog Agent の標準チェック間隔は **15秒** です。もし Snowflake インテグレーションで `min_collection_interval` を省略（または60秒未満に）すると、せっかく Vol.1 で `AUTO_SUSPEND = 60`（60秒無通信でスリープ）に設定した `ORC_PRD_MON_WH` が **スリープする前に次のクエリで叩き起こされ続け、24時間365日稼働しっぱなし** になります。

* DWH のバッチ鮮度や在庫集計は秒単位で変わるものではありません。
* **`min_collection_interval: 900`（15分＝900秒間隔、最低でも `300` 秒以上）** を明示することで、「15分に1回だけ起動 ➔ 2秒でSQL完了 ➔ 60秒後に自動サスペンド ➔ 残り14分間はクレジット消費ゼロ！」という理想的な省コスト運用が実現します。
