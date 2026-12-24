# terra-00-foundation【Course 0：共通基本動作・監視入門編】

ようこそ！このリポジトリ（`terra-00-foundation`）は、企業グループ **「Terra（大地）」** の統合監視プラットフォーム＆事業SRE演習エコシステム（全6コース）の入り口となる **全員必修の共通基礎コース（全3巻・計17コマ）** です。

外部クラウドや有料SaaSの無料トライアル登録は **一切不要** です。手元のPC（VS Code・Git・Python 3・Docker・Terraform CLI）だけで、後続すべての専門コース（Course 1〜Course 5）の土台となる基本動作を安全な失敗体験とともに身につけます。

---

## Course 0 全体の構成（全3巻・計17コマ）

| 巻 | フォルダ | テーマと習得スキル | コマ数 |
| :--- | :--- | :--- | :---: |
| **Vol.1** | `vol1-git-linux-docker/` | **Git開発 ＆ Linux・Docker基本動作**<br>ブランチ・PRセルフレビュー、コンフリクト解消とファイル分割、Docker Composeによるミニチュア `Mesa` 起動、Linux障害調査（ポート・ログ肥大化・プロセス）、`Robin` 定期スクリプト（`flock` 多重起動防止＆Slack退避） | 全6コマ |
| **Vol.2** | `vol2-logs-sql-alerting/` | **ログ読解・2層DB SQL・アラート設計の基本動作**<br>`TerraMart`（`Cheetah`/`Bison`/`Beaver`）JSONログ読解、`Caldera` 2層DB（`event_db` / `core_db`）のSQL追跡、誤報削減・検知漏れ防止・段階閾値・初動通知テンプレート設計 | 全6コマ |
| **Vol.3** | `vol3-terraform-basics/` | **Terraform（IaC）の基本動作**<br>クラウド登録不要で学ぶ `init / fmt / validate / plan / apply / destroy`、State理解、3文字コード規約と `tfvars` 環境分離（`dev`/`stg`/`prd`）、`plan` 差分の読み解き、機密保護 | 全5コマ |

---

## はじめに読むドキュメント

手を動かす前に、まず `docs/` 配下のガイドに目を通してください（IT・開発ツールが初めての方は **02** と **99** もあわせてどうぞ！）。

1. **[00. 受講前キックオフガイド（始める前の5つの鉄則）](./docs/00_kickoff_guide.md)**
2. **[01. モノレポでの学習の進め方（ディレクトリ移動・PRセルフレビュー運用）](./docs/01_monorepo_study_guide.md)**
3. **[02. 【超入門】そもそも Git・Linux・Docker・SQL・Terraform って何？（概念マップ）](./docs/02_beginner_primer.md)** *(※経験者はスキップ可)*
4. **[99. IT・インフラ・監視 逆引き用語辞典（VS Code内検索対応）](./docs/99_glossary.md)**

準備ができたら、**`[vol1-git-linux-docker/README.md](./vol1-git-linux-docker/README.md)`** を開いて Vol.1 からスタートしましょう！
