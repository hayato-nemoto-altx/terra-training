# terra-02-datadog-iac【Course 2：Datadog実践 ＆ Terraformチーム運用編】

ようこそ！このリポジトリ（`terra-02-datadog-iac`）は、Terra 統合監視プラットフォーム＆事業SRE演習エコシステムの **Course 2（全2巻・計16コマ）** です。

本コースでは、**Datadog 14日間無料トライアル（クレジットカード不要・自動課金なし）** を集中的に活用し、自社主力EC **`TerraMart`（`tmr`）** のアプリログ構造化・Multi Alert 監視、次世代基盤 **`Strata`（`str`）** Ubuntu ホストの Agent 監視、定期連携 **`Robin`（`rbn`）** からの Custom Events 送信による **`Zenith`（`znt`）** 統合ダッシュボード構築、そして **Terraform（Datadog Provider v4）による監視・パイプライン・`Canyon` 向け署名付き Webhook のコード化とチーム運用（ドリフト解消・ファイル分割・切り戻し）** までを実践します。

> [!TIP]
> **無料トライアル期間外や社内プロキシ制限PCでも100%完走できます！**
> すべてのコマに Python 3 標準ライブラリのみで動作する **オフライン Grok / Reference Table エミュレータ・Downtime / Multi Alert 検査器・Terraform ドリフトシミュレータ** を同梱しているため、実API送信とローカル検証のどちらでも同じ手順で完走できます。

---

## Course 2 全体の構成（全2巻・計16コマ）

| 巻 | フォルダ | テーマと習得スキル | コマ数 |
| :--- | :--- | :--- | :---: |
| **Vol.1** | `vol1-datadog-observability/` | **Datadog Agent・ログパイプライン・統合ダッシュボード構築**<br>トライアル開設＆`.env` APIキー分離、GCE想定 Ubuntu への `datadog-agent` 導入、Grok Parser / Remapper、Reference Tables 自動情報付与、Multi Alert ＆条件分岐通知、スコープ限定 Downtime、`Robin` Custom Events 送信と `Zenith` 埋め込み用 Dashboard 構築、Monitor エクスポート匿名化 | 全8コマ |
| **Vol.2** | `vol2-terraform-datadog-ops/` | **Terraform × Datadog チーム運用 ＆ Webhook自動通知コード化**<br>Provider v4 認証（API Key + App Key）、Monitor / Log Pipeline（`file()` エスケープ回避）/ `Canyon` 向け署名付き Webhook / Dashboard のコード化、`stg`➔`prd` PR運用、GUI手動変更（ドリフト）検知と解消、`.tf` コンフリクト解消と `for_each` 分割、v3➔v4移行と `git revert` 切り戻し | 全8コマ |

---

## はじめに読むドキュメント

手を動かす前に、まず以下のガイドを確認してください。

1. **[00. Datadog 14日間無料トライアルの開始手順とオフライン検証ツールの使い方](./docs/00_course_and_trial_guide.md)**
2. **[01. 【超入門】そもそも SaaS型監視 Datadog・ログ構造化・Webhook・ドリフトって何？（概念マップ）](./docs/01_beginner_primer.md)** *(※経験者はスキップ可)*
3. **[99. IT・インフラ・監視 逆引き用語辞典（VS Code内検索対応）](./docs/99_glossary.md)**

準備ができたら、**`[vol1-datadog-observability/README.md](./vol1-datadog-observability/README.md)`** から Vol.1 をスタートしましょう！
