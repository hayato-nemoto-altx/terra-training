# terra-04-data-platform【Course 4：データ基盤 Orca 監視編】

ようこそ！このリポジトリ（`terra-04-data-platform`）は、Terra 統合監視プラットフォーム＆事業SRE演習エコシステムの **Course 4（全2巻・計8コマ）** です。

自社主力EC **`TerraMart`（`tmr`）** の売上・倉庫別在庫データマート基盤 **`Orca`（3文字コード：`orc`｜水生生物ドメイン：Apache Airflow × Snowflake）** を舞台に、**「日次・準リアルタイム ETL バッチの確定失敗監視」「Snowflake 最小権限ロール・`XSMALL` 監視ウェアハウス・RSAキーペア認証設計」「SnowSQL CLI によるロード失敗調査とデータ鮮度・滞留監視クエリ試作」「Datadog `custom_queries` ＆ Terraform による DWH カスタムメトリクス監視（`Mesa` 連携）と本番変更リリース手順書（Runbook）作成」** を一気通貫で習得します。

> [!TIP]
> **Snowflake 無料トライアル（クレカ不要）と完全オフライン模擬DWHの両対応！**
> 本コースでは **Snowflake 30日間無料トライアル（クレジットカード登録不要・自動課金なし）** を活用して実クラウド DWH と SnowSQL CLI を操作できるほか、社内プロキシ制限PCやトライアル期間外でも **Python 3 標準ライブラリ内蔵の擬似 Snowflake エンジン（`run_local_snowsql_sim.py`：Snowflake 固有関数 `TIMESTAMPDIFF` / `COPY_HISTORY` / `&変数置換` 対応）** だけで全8コマを100%完走できます。

---

## Course 4 全体の構成（全2巻・計8コマ）

| 巻 | フォルダ | テーマと習得スキル | コマ数 |
| :--- | :--- | :--- | :---: |
| **Vol.1** | `vol1-airflow-and-snowsql/` | **Airflowバッチ監視 ＆ Snowflake最小権限・SnowSQL調査**<br>Airflow DAG/Task 状態遷移と誤報・嵐を防ぐ確定失敗監視、Snowflake `XSMALL` 監視ウェアハウス・最小権限ロール・RSAキーペア認証 DDL、SnowSQL CLI（`-f` / `-D` 変数置換）によるロード失敗調査、データ鮮度遅延＆キュー滞留監視 SQL 試作 | 全4コマ |
| **Vol.2** | `vol2-custom-metrics-and-runbook/` | **Datadogカスタムクエリ連携 ＆ 本番リリース手順書**<br>Datadog `custom_queries` マッピング設計（カラム順・高カーディナリティ防止・コスト検証）、Terraform による `Orca` カスタムメトリクス監視と `Canyon`/`Mesa` Webhook 発報、Airflow ➔ Snowflake 波及障害切り分け、倉庫別欠品監視＆本番 Runbook 総合演習 | 全4コマ |

---

## はじめに読むドキュメント

手を動かす前に、まず以下のガイドを確認してください。

1. **[00. Snowflake 30日間無料トライアル計画とオフライン模擬DWHエンジンの使い方](./docs/00_course_and_trial_guide.md)**
2. **[01. 【超入門】そもそも データ基盤（DWH）・バッチ（Airflow）・Snowflake って何？（概念マップ）](./docs/01_beginner_primer.md)** *(※経験者はスキップ可)*
3. **[99. IT・インフラ・監視 逆引き用語辞典（VS Code内検索対応）](./docs/99_glossary.md)**

準備ができたら、**`[vol1-airflow-and-snowsql/README.md](./vol1-airflow-and-snowsql/README.md)`** から Vol.1 をスタートしましょう！
