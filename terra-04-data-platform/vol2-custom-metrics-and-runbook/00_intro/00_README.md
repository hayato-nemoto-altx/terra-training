# Vol.2 の目的と DWH カスタムメトリクス連携フロー

データマート基盤 **`Orca`（`orc`）** の鮮度遅延や在庫欠品異常を24時間体制で自動検知し、統合監視基盤 **`Mesa`（`msa`）** やポータル **`Zenith`（`znt`）** に集約するためには、「Snowflake 上の SQL 実行結果」を「時系列メトリクス」へ安全に変換する橋渡しが必要です。

---

## Vol.2 修了時の到達ゴール

1. **コスト爆発とタグ爆発を起こさない Datadog `custom_queries` の設計**
   - SQL の `SELECT` 列順と YAML の `columns` 配列を1対1で位置マッピングでき、`sku_id` や `order_id` のような高カーディナリティ列のタグ化を回避できる。
   - `min_collection_interval: 900`（15分間隔）と `XSMALL` ウェアハウス（`AUTO_SUSPEND = 60`）・RSA キーペア認証（`SNOWFLAKE_JWT`）を組み合わせ、ウェアハウスが常時起動にならない省コスト監視を構成できる。
2. **DWH 収集間隔に適合した Terraform Monitor 実装**
   - 15分間隔メトリクスに対して短すぎる評価ウィンドウ（`last_5m`）を指定してデータ欠損を起こす罠を回避し、`last_30m` ＋ `require_full_window = false` ＋ Multi Alert で `Canyon` / `Mesa` Webhook へ正確に連携できる。
3. **データパイプライン波及障害（Cascade Failure）の真因特定**
   - 下流（Snowflake 鮮度アラート）から中流（`Otter` S3 出力）・上流（Airflow Scheduler ログ）へと時間を遡り、複数アラートの裏にある単一の最上流真因を切り分けられる。
4. **本番変更管理手順書（Release Runbook）の執筆**
   - 事前確認・作業手順・正常性確認に加え、**「何が起きたら即座に切り戻すか（定量的な切り戻し判断基準）」と具体的なロールバックコマンド** を備えた実務水準の Runbook を作成できる。

---

## 演習の全体データフロー

```text
[Snowflake: ORC_PRD_DWH] (MARTS.FACT_ORDERS / DIM_INVENTORY / STAGING...)
   ▲
   │ ① 15分間隔 (min_collection_interval: 900) & RSA鍵認証 (SNOWFLAKE_JWT)
   │    ※クエリ実行は2秒で完了 ➔ 60秒後に ORC_PRD_MON_WH (XSMALL) は自動スリープ！
[Datadog Agent (snowflake.d/conf.yaml: custom_queries)]
   │ ② SQL結果行を (tags + gauge メトリクス) に変換して Datadog SaaS へ送信
   ▼
[Datadog Monitor (Terraform 管理: last_30m / Multi Alert)]
   │ ③ 鮮度遅延 (>= 60分) や倉庫別欠品 (>= 5 SKU) 検知時に Webhook 発報
   ▼
[境界検問: Canyon (cny)] ──▶ [中核監視基盤: Mesa (msa)] ──▶ [自動通知: Raven (rvn)]
```

---

## 作業ディレクトリの注意

コマンドを実行する際は、必ずターミナルで **`cd vol2-custom-metrics-and-runbook`** に移動した状態で作業してください（Vol.1 からの移動時は `cd ../vol2-custom-metrics-and-runbook`）。
