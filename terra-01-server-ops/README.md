# terra-01-server-ops【Course 1：Zabbix・Ansible・公開ポート監査編】

ようこそ！このリポジトリ（`terra-01-server-ops`）は、Terra 統合監視プラットフォーム＆事業SRE演習エコシステムの **Course 1（全2巻・計12コマ）** です。

`Course 0`（`terra-00-foundation`）で身につけた Git/PR 運用・Linux/Docker・監視設計の基本動作を土台に、基盤技術チーム（`@platform-ops`）の必須スキルである **「OSS監視基盤 Zabbix の構築と `Mesa` 取込APIへのアクションスクリプト連携」「Ansible Playbook による複数 Linux サーバの一括構成管理と監視エージェント導入」「Shodan を用いたグローバルIP・管理ポート外部露出監査」** を実践します。

外部クラウドの有料アカウントやクレジットカード登録は **一切不要** です。ローカルの Docker 環境（および Docker 未導入PC向けの Python 3 標準ライブラリ内蔵シミュレータ）と登録不要の無料 API だけで最後まで完走できます。

---

## Course 1 全体の構成（全2巻・計12コマ）

| 巻 | フォルダ | テーマと習得スキル | コマ数 |
| :--- | :--- | :--- | :---: |
| **Vol.1** | `vol1-zabbix-monitoring/` | **Zabbix構築 ＆ Mesa アクション連携**<br>Zabbix Server/Web/DB/Agent2 構築、`Mesa` 開発環境（`msa-dev-eap01` / `eng01` / `cld-dev-db01`）監視、5分平均＆復旧ヒステリシス付きテンプレート設計、`Canyon` 署名検証を通過するカスタムアクションスクリプト（`api_type: zabbix_action`）実装、Zabbix API（JSON-RPC）による計画メンテ自動化 | 全6コマ |
| **Vol.2** | `vol2-ansible-and-shodan/` | **Ansible構成管理 ＆ Shodanセキュリティ監査**<br>インベントリ環境分離、冪等な Playbook による `Robin` 定期スクリプト・Zabbix Agent・Datadog Agent 一括配備、Shodan 検索構文＆InternetDB API による管理ポート（`22`/`3306`/`10050`）露出検知とファイアウォール遮断 | 全6コマ |

---

## はじめに読むドキュメント

1. **[00. Course 1 学習ガイド（全体アーキテクチャとローカル検証環境の進め方）](./docs/00_course_guide.md)**
2. **[01. 【超入門】そもそも ポート番号・Zabbix・Ansible・Shodan って何？（概念マップ）](./docs/01_beginner_primer.md)** *(※経験者はスキップ可)*
3. **[99. IT・インフラ・監視 逆引き用語辞典（VS Code内検索対応）](./docs/99_glossary.md)**

準備ができたら、**`[vol1-zabbix-monitoring/README.md](./vol1-zabbix-monitoring/README.md)`** を開いて Vol.1 からスタートしましょう！
