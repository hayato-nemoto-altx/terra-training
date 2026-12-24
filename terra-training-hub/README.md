# terra-training-hub（Terra 演習ポータル＆設計マスター台帳）

ようこそ！このリポジトリ（`terra-training-hub`）は、企業グループ **「Terra（大地）」** の全演習コース（Course 0 〜 Course 5）を1つの巨大なサービス群として繋ぐ **設計マスター台帳＆案内ポータル** です。

※このリポジトリ自体にはコード演習（ブランチ作成やPR課題）はありません。各コースでホスト名・タグ・アラートJSON仕様に迷った際にいつでも立ち返れる「全社共通リファレンス」として活用してください。

---

## 全体システム構成図

![Terra 統合監視プラットフォーム＆事業エコシステム 全体構成図](./assets/terra_overall_architecture.png)

---

## ポータル収録ドキュメント目次

1. **[00. Terra 統合監視プラットフォーム＆事業エコシステム 全体構成](./docs/00_architecture_overview.md)**
   - 4つのレイヤー（発信元テナント ➔ 境界検問・非同期中継 ➔ 中核監視基盤・次世代基盤 ➔ 可視化・自動通知）の役割とデータフロー
2. **[01. 命名マスター台帳（全20システム・テナント＆3文字コード規約）](./docs/01_naming_master_catalog.md)**
   - 「企業 `Terra` × インフラ（地形・天候）× アプリ（空・陸・水の動物）」の命名マスター、ホスト名・リソース識別子 `{sys_code}-{env}-{role}{seq}`、共通タグ規約
3. **[02. 共通アラートJSONスキーマ ＆ `api_type` インターフェース仕様](./docs/02_alert_payload_spec.md)**
   - 全コース共通の4つの `api_type`、境界検問 `Canyon` の署名ヘッダ仕様、2層DB `Caldera`（`event_db` / `core_db`）のテーブル構造
4. **[03. ロール別受講プレイリスト ＆ 無料トライアル計画ガイド](./docs/03_learning_playlists.md)**
   - 配属先・伸ばしたいスキル別の受講ルートと、Datadog（14日間）・Snowflake（30日間）無料トライアルを無駄なく使い切るスケジュール設計
5. **[04. IT・インフラ・監視 超入門＆逆引き用語辞典（全7領域）](./docs/04_it_infra_glossary.md)**
   - 「Gitって何？」「AWS/GCPって何？」「ポート番号・冪等性・Webhookって何？」を日常のたとえ＋現場で使う理由＋演習登場シーンの3行で引ける全コース横断辞典

---

## 全6コース（各GitHubリポジトリ）への入り口

| コース | リポジトリ名 | 主な担当領域（構成図との対応） | コマ数 |
| :--- | :--- | :--- | :---: |
| **Course 0** | `terra-00-foundation` | 全領域共通の基本動作（Git / Linux / Docker / `Caldera` SQL / 監視設計 / Terraform基礎） | 全3巻・17コマ |
| **Course 1** | `terra-01-server-ops` | Zabbix監視 ➔ `Mesa` 連携、Ansible一括構成管理、Shodan公開ポート露出監査 | 全2巻・12コマ |
| **Course 2** | `terra-02-datadog-iac` | `TerraMart` のDatadog監視、`Robin` ➔ `Zenith` 可視化、Terraform × Datadogチーム運用 | 全2巻・16コマ |
| **Course 3** | `terra-03-cloud-infra` | AWSネットワーク＆`Gale`/`Falcon` 遠隔監視、`Caldera` DB保守・再連携、GCP `Strata` 構築 | 全3巻・18コマ |
| **Course 4** | `terra-04-data-platform` | データ基盤 `Orca`（Airflow × Snowflake）監視、SnowSQL、Datadogカスタムメトリクス | 全2巻・8コマ |
| **Course 5** | `terra-05-platform-ops` | `Mesa`/`Canyon`/`Raven` 仕様・テンプレ依頼対応・機能改修・商用エラー調査・`@platform-ops` 対応 | 全2巻・12コマ |
