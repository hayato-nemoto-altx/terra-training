# 【Course 5 / Vol.1】Mesa 仕様深掘り・外部連携依頼作業・機能改修（全6コマ）

ようこそ！このフォルダ（`vol1-mesa-specs-and-customization/`）は、`terra-05-platform-ops`（Course 5）の **第1巻（Vol.1）** です。

本巻では、基盤技術チーム（`@platform-ops`）に着任したエンジニアが最初に任される **「中核監視基盤 `Mesa` の全API種別・判定仕様の把握」「`Canyon` / `Raven` 境界セキュリティ検問の実装・検証」「MSP契約顧客向けの Redmine / Backlog 起票テンプレート追加依頼対応」「`Zenith` コンテンツ障害報メール取込パイプラインの改修」「`Mesa` 判定エンジンの機能改修と自動回帰テスト実装」** を、すべて実動する Python コードとテストハーネスで体験します。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[統合監視基盤・電子署名・チケット起票API・Runbook の超入門ガイド](../docs/01_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.1のゴールと Mesa 内部パイプライン構造）](./00_intro/00_README.md)**
2. **座学編（仕様理解と安全な基盤改修のための3講義）**
   - [2-1. Mesa の全 API 種別仕様と機能一覧（取込・重複抑止・静観・通知振り分け）](./01_lecture/01_mesa_api_types_and_feature_catalog.md)
   - [2-2. Canyon 境界検問（IP/署名ヘッダ/UA）と Raven テナント別起票テンプレートの仕組み](./01_lecture/02_canyon_auth_and_raven_templates.md)
   - [2-3. 統合監視基盤の機能改修における影響範囲分析と後方互換・回帰テスト](./01_lecture/03_safe_platform_code_modification.md)
3. **[環境準備編（作業ディレクトリの確認と模擬プラットフォーム初期テスト）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 35〜45分 × 全6コマ）**
   - [第1コマ：Mesa の API 種別（Datadog / Zabbix / Public / 遠隔メール）と機能一覧の動作確認（約35分）](./03_hands-on/01_explore_mesa_api_types_and_features.md)
   - [第2コマ：Canyon / Raven の IP 制限・X-Twilio-Signature 署名ヘッダ・User-Agent 検問テスト（約35分）](./03_hands-on/02_canyon_signature_and_ua_verification.md)
   - [第3コマ：【依頼作業】AtlasCargo 向け Redmine テンプレ ＆ MeridianTravel 向け Backlog テンプレ追加対応（約40分）](./03_hands-on/03_redmine_and_backlog_template_requests.md)
   - [第4コマ：コンテンツ障害報メール受信から Zenith DB 登録・Slack 通知までの連携検証（約40分）](./03_hands-on/04_zenith_incident_report_pipeline.md)
   - [第5コマ：【機能改修】Mesa 判定エンジンの機能改修（重要度エスカレーション突破）と自動回帰テスト実装（約40分）](./03_hands-on/05_modify_mesa_engine_feature.md)
   - [第6コマ：Vol.1 総仕上げ演習（新規テナント TerraStay 通知ルール追加＆Mesa 改修コードのPR完結）（約45分）](./03_hands-on/06_vol1_capstone_mission.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
