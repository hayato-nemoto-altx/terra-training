# 00. Snowflake 30日間無料トライアル計画とオフライン模擬DWHエンジンの使い方

Course 4（Vol.1 全4コマ ＋ Vol.2 全4コマ ＝ 計8コマ）は、データ基盤 SRE や統合監視エンジニアが必ず押さえるべき **バッチオーケストレーション（Airflow）とクラウドDWH（Snowflake）の監視実務** を凝縮したコースです。

---

## 1. Terra 全体構成図におけるデータ基盤 `Orca`（`orc`）の位置づけ

```text
[TerraMart コア業務システム群]
  ├─ Cheetah (cht: 注文API) ──┐
  ├─ Bison   (bsn: 決済API) ──┼─▶ [Otter (otr): ログ整形・Parquet出力 (S3)]
  └─ Beaver  (bvr: 在庫引当) ─┘          │
                                         ▼ ① Apache Airflow (orc-prd-afw01) が定期起動
                              ┌─── [Orca (orc): データマートDWH基盤] ───┐
                              │  ・DAG: orca_daily_mart_etl              │
                              │  ・Snowflake DB: ORC_PRD_DWH             │
                              │    (FACT_ORDERS / FACT_PAYMENTS /        │
                              │     DIM_INVENTORY / RAW_ORDER_QUEUE)     │
                              └──────────────────┬──────────────────────┘
                                                 │ ② RSA鍵ペア + XSMALL WH (ORC_PRD_MON_WH)
                                                 │    SnowSQL 検証 ➔ Datadog custom_queries (15分間隔)
                                                 ▼
                                      ☁️ [Datadog Monitor (Terraform管理)]
                                                 │ ③ 鮮度遅延・欠品・確定失敗時に Webhook 発報
                                                 ▼
                                      [境界検問: Canyon (cny)] ──▶ [中核監視基盤: Mesa (msa)]
```

---

## 2. Snowflake 30日間無料トライアルを安全に使い切る3つの鉄則

1. **クレジットカード登録は不要（$400 相当の無料クレジット付き）**
   - [Snowflake 無料トライアルページ](https://signup.snowflake.com/) からメールアドレスだけで登録でき、30日間または無料クレジット枠の範囲で全機能を試せます（勝手に有料課金へ移行することはありません）。
   - エディションは **`Standard` または `Enterprise`**、クラウドプロバイダは **`AWS`（`Asia Pacific (Tokyo)`：`ap-northeast-1`）** を選ぶと Terra 構成図とリージョンが揃って分かりやすくなります。
2. **クレジット浪費事故を防ぐ「監視専用 `XSMALL` ＋ `AUTO_SUSPEND = 60`」の徹底**
   - Snowflake は「仮想ウェアハウス（計算クラスタ）が起動している秒数 × サイズ」でクレジットを消費します。
   - 分析用の巨大な `LARGE` ウェアハウスを監視ツール（Datadog Agent 等）から毎分叩くと、ウェアハウスが24時間スリープできず数日でクレジットが枯渇します！
   - 監視用には必ず **`WAREHOUSE_SIZE = 'XSMALL'`・`AUTO_SUSPEND = 60`（60秒無通信で即停止）・`AUTO_RESUME = TRUE`** の専用ウェアハウス（`ORC_PRD_MON_WH`）を分離し、さらに **`RESOURCE MONITOR`**（月次クレジット上限アラート／強制サスペンド）をセットで設定します。
3. **サービスアカウントはパスワードではなく「RSA キーペア認証」を使う**
   - Snowflake ではセキュリティ強化のため、バッチや監視エージェント等の非対話型サービスユーザーに対する単一要素パスワード認証の廃止（RSAキーペア認証または OAuth への移行）が標準となっています。
   - Vol.1 第2コマでは、`openssl` で秘密鍵（`.p8`）と公開鍵（`.pub`）を生成し、秘密鍵を `.gitignore` で厳重に保護しながら公開鍵のみを Snowflake ユーザーへ登録する本番さながらの手順を体験します。

---

## 3. オフライン模擬 Snowflake エンジン（`run_local_snowsql_sim.py`）の活用

社内PCのネットワーク制限で Snowflake SaaS や SnowSQL インストーラへ接続できない場合でも、同梱の **`05_playground/scripts/run_local_snowsql_sim.py`** を使えば **SnowSQL と同じコマンドオプション（`-f file.sql -D key=value`）** でローカル検証用 DWH に対して SQL を実行し、全コマの課題と自動採点をクリアできます。実トライアル環境をお持ちの方も、まずローカルシミュレータで SQL の構文と結果を確認してから本番トライアル環境へ流すとクレジットを一切無駄にしません。
