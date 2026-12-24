# Course 3 / Vol.2 総仕上げ演習 Caldera Aurora 8.0 アップグレード事前検証＆再連携レポート

- **実施日**：2026-MM-DD
- **作業ブランチ**：`feature/c3vol2-capstone-aurora-replay`

---

## 1. Caldera (Aurora MySQL 5.7 ➔ 8.0) 事前互換性検証とフェイルオーバー対策

- **パラメータグループと既存 SQL で修正した非互換項目**：
  - TODO: 削除・変更したパラメータ名 (`query_cache_*`, `tx_isolation`)、文字コード (`utf8mb4`)、および SQL 新予約語・`GROUP BY` 構文の修正内容を記載してください
- **Primary ➔ Replica 昇格切り替え時の Split-Brain 防止策**：
  - TODO: Cluster Writer Endpoint・DNS TTL 短縮・旧ノードの Read-Only 強制を組み合わせる理由を記載してください

---

## 2. DBメンテ中の誤報回避・S3 `api_type` 追加改修・無欠損再連携設計

- **S3 保存アラートへの `api_type` 追加と後方互換パースの両輪設計**：
  - TODO: なぜ保存時に HTTP `User-Agent` 等から `api_type` を確定して記録する必要があったか、また旧形式オブジェクト向けに後方互換推論を残した理由を記載してください
- **メンテ明け一括再連携における負荷制御と二重起票防止（冪等性）**：
  - TODO: Lambda の同時実行数制限 (`reserved_concurrent_executions`) と、`Mesa` / `Caldera` 側の `event_id` 重複スキップの役割を記載してください

---

## 3. PRセルフレビュー・機密未混入確認

- **差分チェック結果**：
  - TODO: `.env` や `tmp_out/`、`.tfstate` がコミット対象に含まれていないことの確認結果を記載してください
