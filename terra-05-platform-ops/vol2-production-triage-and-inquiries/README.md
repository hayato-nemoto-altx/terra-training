# 【Course 5 / Vol.2】商用エラー調査・@platform-ops 問い合わせ対応・総合演習（全6コマ）

ようこそ！このフォルダ（`vol2-production-triage-and-inquiries/`）は、`terra-05-platform-ops`（Course 5）の後半巻であり、**Terra 統合監視プラットフォーム＆事業SRE演習エコシステム（全6コース・全14巻・計83コマ）のグランドフィナーレ** を飾る最終巻です。

Vol.1 では統合監視基盤 `Mesa`・境界検問 `Canyon`・自動通知 `Raven`・ポータル `Zenith` の仕様把握と機能改修を行いました。
本巻では、基盤技術チーム（**`@platform-ops`**）が商用環境を守る最前線の実務として、**「監視基盤自身の自己監視（Dead Man's Switch / レプリカ遅延 / DLQ 滞留）」「商用で発生した外部連携エラーのログ＆2層DB SQL 横断調査と Backlog チケットへの調査報告・確認依頼記載」「`@platform-ops` チャンネルに届く技術問い合わせ3件の裏取り回答」「Terraform・Ansible・自己監視・Shodan 公開ポート監査・切り戻し基準付き Runbook を統合した本番リリース総合演習」** を完遂します。

> [!TIP]
> **完全オフライン・Python 3 標準ライブラリのみで100%実動検証できます！**
> 商用障害ダンプ（JSONL ログ ＋ `Caldera` 2層DB スナップショット SQL）を内蔵 SQLite 上で即座にクエリ調査できる `query_prod_dump.py`、自己監視テストハーネス `test_self_watchdog.py`、および全成果物を一括採点する `inspect_triage_and_inquiry.py` を同梱しています。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[統合監視基盤・電子署名・チケット起票API・Runbook の超入門ガイド](../docs/01_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.2のゴールと @platform-ops 実務の全体像）](./00_intro/00_README.md)**
2. **座学編（商用トラブル調査と技術コミュニケーションの3大原則）**
   - [2-1. 「監視基盤自身が止まったら誰が気づくか？」を防ぐ自己監視・死活監視設計](./01_lecture/01_platform_self_monitoring.md)
   - [2-2. 商用エラー発生時の横断調査フロー（Canyon ログ ➔ Gale SQS ➔ Caldera 2層DB ➔ Raven ログ）](./01_lecture/02_production_error_investigation_flow.md)
   - [2-3. チケットへの調査結果記載フレームワークと @platform-ops 問い合わせ回答の技術ライティング](./01_lecture/03_ticket_reporting_and_inquiry_writing.md)
3. **[環境準備編（作業ディレクトリの切り替えと商用ダンプDBの動作確認）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 35〜45分 × 全6コマ）**
   - [第1コマ：Mesa Engine 停止・Caldera レプリケーション遅延・Gale DLQ 滞留の自己監視実装（約35分）](./03_hands-on/01_self_monitoring_heartbeat_and_dlq.md)
   - [第2コマ：【エラー調査①】商用 Mesa で検知した連携エラーの原因と影響件数をログ＆SQLで特定（約40分）](./03_hands-on/02_investigate_prod_notification_failure.md)
   - [第3コマ：【エラー調査②】Backlog チケットへの調査結果・暫定/恒久対策記載と確認依頼の作成（約35分）](./03_hands-on/03_write_backlog_investigation_ticket.md)
   - [第4コマ：【問い合わせ対応】問い合わせチャンネル（@platform-ops 宛）の質問・調査依頼3件への裏取りと回答文作成（約40分）](./03_hands-on/04_handle_platform_ops_channel_inquiries.md)
   - [第5コマ：【総合演習・前編】本番インフラ変更・監視設定・Ansible/Terraform コード・ポート非公開の一括実装（約45分）](./03_hands-on/05_capstone_part1_change_implementation.md)
   - [第6コマ：【総合演習・後編】本番リリース作業手順書（Shodan確認・切り戻し基準付きRunbook）作成とPRセルフマージ（約45分）](./03_hands-on/06_capstone_part2_runbook_and_release.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
