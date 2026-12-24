# Course 3 / Vol.3 総仕上げ演習 次世代基盤 Strata 環境再現・差分設計レポート

- **実施日**：2026-MM-DD
- **作業ブランチ**：`feature/c3vol3-capstone-strata-prd`

---

## 1. Terraform モジュール化による Public API 環境再現のメリット

- **ベタ書きコピーではなく `modules/public_api` に切り出した効果**：
  - TODO: API Gateway・Cloud Functions Gen2・Pub/Sub (+DLQ)・最小権限 Service Account を1つのモジュールにまとめたことで、`str-dev` と `str-prd` への再現時にどのような設定漏れや配線ミスを防げたか記載してください
- **Cloud Functions Gen2 の直接公開防止設計**：
  - TODO: `allUsers` を許可せず API Gateway 専用 Service Account にのみ `roles/run.invoker` を付与したセキュリティ上の理由を記載してください

---

## 2. Strata Dev（`str-dev`）と Strata Prd（`str-prd`）の環境差分設計

- **コスト最適化（Dev）と高可用性・データ保護（Prd）の切り替えポイント**：
  - TODO: Cloud SQL の `availability_type` (`ZONAL` vs `REGIONAL`)・`deletion_protection`・PITR、および Cloud Functions の `min_function_instances` を環境ごとにどう変えたか記載してください

---

## 3. GKE Datadog 監視 Pod ＆ GCP 認証鍵事故防止の確認

- **シークレット保護・PR セルフレビュー確認結果**：
  - TODO: Kubernetes YAML での `DD_API_KEY` 参照方法（`secretKeyRef`）と、GCP サービスアカウント JSON キーや `.env`・`.tfstate` が Git に含まれていないことの確認結果を記載してください
