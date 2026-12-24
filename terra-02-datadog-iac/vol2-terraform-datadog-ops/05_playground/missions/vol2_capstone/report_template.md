# Course 2 / Vol.2 総仕上げ演習 本番ドリフト監査・完了レポート

- **実施日**：2026-MM-DD
- **作業ブランチ**：`feature/c2vol2-capstone-release`

---

## 1. システム別 `.tf` ファイル分割・`for_each`・`file()` 設計の振り返り

- **`monitors_cht.tf` / `monitors_bsn.tf` / `monitors_bvr.tf` 分割と `for_each` の効果**：
  - TODO: チーム開発における Git コンフリクト予防と、同一構造モニター量産時の保守性メリットを記載してください
- **Grok ルールを `file()` で外部ファイル化した理由**：
  - TODO: Terraform HCL のテンプレートディレクティブ構文と Datadog Grok 構文の記号衝突をどう防いだか記載してください

---

## 2. 本番環境（`prd`）構成ドリフト監査・修復結果

- **`plan` で検出された2件の本番 GUI ドリフトと採用した解消アクション**：
  - TODO: ① `datadog_monitor.cheetah_order_error` の閾値ドリフト内容と、② `datadog_webhook.terra_canyon` の URL ドリフト内容、およびなぜコード取り込みではなくコード正本での上書き修復（Revert GUI Drift）を選んだのかを記載してください

---

## 3. PRセルフレビュー・機密保護確認

- **認証キー・State ファイル未混入チェック**：
  - TODO: `.env` (`DD_API_KEY` / `DD_APP_KEY` / `TF_VAR_canyon_webhook_token`) や `.tfstate` が Git 追跡対象に含まれていないことの確認結果を記載してください
