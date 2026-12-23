# 03. ロール別受講プレイリスト ＆ 無料トライアル計画ガイド

全6コース（計83コマ）は、最初から最後まで順番にすべて受けることも、配属チームや担当ミッションに合わせて必要なコースだけを組み合わせて受講することもできるようモジュール化されています。

---

## 1. ロール・目的別のおすすめ受講ルート

### ルートA：基盤技術チーム（`@platform-ops`）フルスタックコース【本命】
統合監視基盤 `Mesa`・クラウドインフラ・構成管理・商用トラブル調査を一通り担うエンジニア向けの標準ルートです。
1. **`Course 0`（`terra-00-foundation`）**：Git / Linux / Docker / `Caldera` 2層DB SQL / Terraform基礎を固める
2. **`Course 1`（`terra-01-server-ops`）**：Zabbix構築・`Mesa` アクション連携・Ansible一括構成管理・Shodan公開ポート監査
3. **`Course 3`（`terra-03-cloud-infra`）**：AWS（VPC/EC2/RDS/SQS/Lambda）構築、`Caldera` バージョンアップ＆再連携、GCP `Strata` 構築
4. **`Course 2`（`terra-02-datadog-iac`）**：Datadog Agent/Pipeline/`Zenith` 用Dashboard・Terraform Provider v4運用 *(★ここでDatadog無料トライアル開始)*
5. **`Course 5`（`terra-05-platform-ops`）**：`Mesa` 機能改修・Redmine/Backlog依頼対応・商用エラー調査・`@platform-ops` 問い合わせ対応

### ルートB：事業サービスSRE・アプリケーション監視コース
`TerraMart` などの事業サービス側でログ・メトリクス監視やIaC運用を担うエンジニア向けのルートです。
1. **`Course 0`（`terra-00-foundation`）**：全3巻で監視設計とGit・Terraformの基礎を習得
2. **`Course 2`（`terra-02-datadog-iac`）**：Datadogによるログ構造化・Multi Alert・Terraformチーム運用を習得
3. **`Course 5` の Vol.2（つまみ食い受講）**：発報したアラートが裏側の `Mesa` でどう処理・調査されるかを体験

### ルートC：データ基盤（DWH / バッチパイプライン）SREコース
AirflowやSnowflake（`Orca` 基盤）の運用・データ鮮度監視を担うエンジニア向けのルートです。
1. **`Course 0`（`terra-00-foundation`）**：Git・SQL・監視設計・Terraform基礎を習得
2. **`Course 2`（`terra-02-datadog-iac`）**：Terraform × Datadog モニター実装の基礎を習得
3. **`Course 4`（`terra-04-data-platform`）**：Airflow DAG/Task監視・Snowflake最小権限＆SnowSQL・Datadog `custom_queries` 実装 *(★ここでSnowflake無料トライアル開始)*

---

## 2. 無料トライアルを1日も無駄にしないための鉄則

本カリキュラムはクレジットカード登録不要で最後まで完走できますが、外部SaaSの無料トライアルには有効日数があります。**Course 0 を始める初日に外部アカウントを作らないでください！**

| 外部サービス | 無料枠の期間 | クレジットカード | 登録するタイミング | 期限切れ・制限環境での代替手段 |
| :--- | :---: | :---: | :--- | :--- |
| **Datadog** | **14日間** | 不要（自動課金なし） | **`Course 2` Vol.1 第1コマ** に入った日 | 同梱のパイプラインシミュレータ・HCL静的リンター・ドリフト模擬ツールで完全オフライン完走可 |
| **Snowflake** | **30日間** | 不要（自動課金なし） | **`Course 4` Vol.1 第2コマ** に入った日 | 同梱の内蔵SQLite擬似Snowflakeエンジン＆`custom_queries` 変換検証ツールで完全オフライン完走可 |
| **Shodan** | 期限なし | 不要 | `Course 1` Vol.2 第4コマ（登録不要の公式無料 InternetDB API を使用） | ローカルポート露出検査シミュレータ同梱 |
| **AWS / GCP** | 期限なし | **登録不要** | アカウント作成不要（`Course 3` は LocalStack ＆ エミュレータ＋Terraform静的監査リンターで実行） | 追加費用・課金事故リスクゼロ |
