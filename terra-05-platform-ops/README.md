# terra-05-platform-ops【Course 5：監視基盤 Mesa 改修・商用エラー調査・問い合わせ対応編】

ようこそ！このリポジトリ（`terra-05-platform-ops`）は、Terra 統合監視プラットフォーム＆事業SRE演習エコシステム（全6コース）の最終総仕上げとなる **Course 5（全2巻・計12コマ）** です。

`Course 0`〜`Course 4` で構築してきた監視発信元（Datadog / Zabbix / 遠隔メール / Cloud Public API）からの全アラートを一手に引き受ける **基盤技術チーム（`@platform-ops`）の日常開発・保守・商用トラブル調査・問い合わせ対応** を、ローカルで完全動作する模擬商用環境（`Canyon` / `Mesa` / `Caldera` / `Raven` / `Zenith`）を使って実戦形式で体得します。

外部クラウドアカウントやクレジットカード登録は **一切不要** です。Python 3 標準ライブラリ（内蔵 `sqlite3` / `http.server` / `unittest` 等）のみで全コンポーネントが動作します。

---

## Course 5 全体の構成（全2巻・計12コマ）

| 巻 | フォルダ | テーマと習得スキル | コマ数 |
| :--- | :--- | :--- | :---: |
| **Vol.1** | `vol1-mesa-specs-and-customization/` | **Mesa 仕様深掘り・外部連携依頼作業・機能改修**<br>全4種 `api_type` と `Mesa` 機能一覧の動作確認、`Canyon`/`Raven` の IP・`User-Agent`・`X-Twilio-Signature` 検問テスト、【依頼作業】Redmine/Backlog 起票テンプレート追加、`Zenith` コンテンツ障害報パイプライン、判定エンジン機能改修（重要度エスカレーション突破）と回帰テスト | 全6コマ |
| **Vol.2** | `vol2-production-triage-and-inquiries/` | **商用エラー調査・`@platform-ops` 問い合わせ対応・総合演習**<br>監視基盤自身の自己監視（Engine死活・レプリカ遅延・DLQ滞留）、【エラー調査】商用ログ＆`Caldera` 2層DB SQL横断調査と Backlog 報告・確認依頼記載、【問い合わせ対応】`@platform-ops` 宛の質問・調査依頼3件の裏取り回答、本番リリース手順書（Shodan確認・切り戻し基準付き）総合演習 | 全6コマ |

---

## はじめに読むドキュメント

手を動かす前に、まず以下のガイドを確認してください。

1. **[00. Course 5 学習ガイド（模擬商用プラットフォームの構成と実務トレーニング方針）](./docs/00_course_guide.md)**
2. **[01. 【超入門】そもそも 統合監視基盤・電子署名・チケット起票API・Runbook って何？（概念マップ）](./docs/01_beginner_primer.md)** *(※経験者はスキップ可)*
3. **[99. IT・インフラ・監視 逆引き用語辞典（VS Code内検索対応）](./docs/99_glossary.md)**

準備ができたら、**`[vol1-mesa-specs-and-customization/README.md](./vol1-mesa-specs-and-customization/README.md)`** から Vol.1 をスタートしましょう！
