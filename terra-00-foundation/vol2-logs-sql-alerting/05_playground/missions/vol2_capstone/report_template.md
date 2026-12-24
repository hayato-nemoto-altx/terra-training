# Course 0 / Vol.2 総仕上げ演習 検証・監査サマリーレポート

- **実施日**：2026/MM/DD
- **作業ブランチ**：`feature/vol2-capstone-release`

---

## 1. Otter（otr）ログ監視ルールの設計結果

- **誤報防止のために除外した条件**：
  - TODO: 環境・リトライフラグ・正常スキップエラーコード（EMPTY_INPUT_SKIP）をどのように扱ったか記載してください
- **検知漏れ防止のために配慮した点**：
  - TODO: `include_error_codes` を決め打ちせずブラックリスト除外方式にした理由と `FATAL` を含めた理由を記載してください

---

## 2. Caldera 2層DB 外部通知失敗（notify_state = 'FAILED'）監査結果

- **SQL監査で特定された通知失敗インシデント（2件）**：
  - TODO: `caldera_failed_notify_audit.sql` の実行結果で確認できた2つの `tenant` 名・`api_type`・`occurrence_count` を記載してください
- **想定される確認ポイント**：
  - TODO: `core_db.incidents` まで到達した後に `notify_state = 'FAILED'` になっている場合、`Mesa` 取込APと `Raven` 自動通知ワーカーのどちら側を重点調査すべきか記載してください

---

## 3. PRセルフレビュー確認

- **差分・機密チェック結果**：
  - TODO: JSON構文・SQL実行結果・個人情報や一時ファイル未混入の確認結果を記載してください
