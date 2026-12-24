# Terra Training Ecosystem（統合監視プラットフォーム＆事業SRE 実践演習群）

このフォルダは、架空の総合IT企業グループ **「Terra（テラ：大地）」** の事業サービス群および統合監視・自動通知プラットフォームを題材にした、全6コース＋設計ポータル（ハブ＆スポーク構成）のハンズオン教材群です。

すべてのコースは **①クレジットカード不要・完全無料環境（オフラインシミュレータ同梱）**、**②1コマ30〜45分のスモールステップ**、**③同梱のPython自動検査スクリプトとGitHub Pull Request（PR）によるセルフレビュー＆セルフマージ完結** で統一されています。

---

## リポジトリ一覧と制作ステータス

| 区分 | リポジトリフォルダ | テーマ・対象スキル | 構成 | 推奨トライアル枠 |
| :--- | :--- | :--- | :---: | :--- |
| **Portal** | `terra-training-hub/` | 全体構成図・命名マスター台帳・共通アラートJSON規格・受講プレイリスト | 設計台帳 | 不要 |
| **Course 0** | `terra-00-foundation/` | **共通基本動作・監視入門編**<br>`Git` `Linux` `Docker` `SQL` `監視設計` `Terraform基礎` | 全3巻（17コマ） | 不要（全員最初に受講） |
| **Course 1** | `terra-01-server-ops/` | **Zabbix・Ansible・公開ポート監査編**<br>`Zabbix` `Zabbix API` `Ansible` `Shodan` | 全2巻（12コマ） | 不要（ローカルDocker＋無料API） |
| **Course 2** | `terra-02-datadog-iac/` | **Datadog実践 ＆ Terraformチーム運用編**<br>`Datadog Agent/Logs/Events` `Terraform Provider v4` | 全2巻（16コマ） | ★Datadog 14日間無料トライアル |
| **Course 3** | `terra-03-cloud-infra/` | **AWS / GCP 基盤構築・DB無停止保守編**<br>`AWS` `LocalStack` `Aurora保守/再連携` `GCP` `GKE` | 全3巻（18コマ） | 不要（LocalStack＋静的監査） |
| **Course 4** | `terra-04-data-platform/` | **データ基盤 Orca 監視編**<br>`Airflow` `Snowflake` `SnowSQL` `Datadogカスタムクエリ` | 全2巻（8コマ） | ★Snowflake 30日間無料トライアル |
| **Course 5** | `terra-05-platform-ops/` | **監視基盤 Mesa 改修・商用エラー調査・問い合わせ対応編**<br>`API仕様/署名検問` `テンプレ依頼` `機能改修` `商用調査` | 全2巻（12コマ） | 不要（ローカル模擬商用環境） |

---

## はじめに開く場所

1. まず **`terra-training-hub/README.md`** を開き、Terra エコシステムの全体像・20システムの3文字コード規約・ロール別の受講ルート（および未経験者向けの **[IT・インフラ逆引き用語辞典](./terra-training-hub/docs/04_it_infra_glossary.md)**）を確認してください。
2. 実践ハンズオンは **`terra-00-foundation/README.md`**（Course 0：共通基本動作編）からスタートします（各コースの `docs/` にも「そもそも〇〇って何？」を解説する超入門ガイドとローカル検索用の用語辞典を収録しています）。
