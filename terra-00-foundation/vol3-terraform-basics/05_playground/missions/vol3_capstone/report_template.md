# Course 0 / Vol.3 総仕上げ演習 完了レポート ＆ Terraform 進捗確認表

- **実施日**：2026-MM-DD
- **作業ブランチ**：`feature/vol3-capstone-canyon-iac`

---

## 1. Terraform 進捗確認表（最終ステータス）

| 大項目 | 中項目 | コマ | スキル項目 | 進行 | 完了日 | 実施ステータス |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: |
| Terraform | スキル | 環境準備 | ローカル環境で Terraform のセットアップ | ソロ | 2026-12-24 | FALSE |
| Terraform | スキル | 第1コマ | Terraform の基本サイクルと State 理解 | ソロ | 2026-12-24 | FALSE |
| Terraform | スキル | 第2コマ | 3文字コード変数化と `tfvars` 環境分離 | ソロ | 2026-12-24 | FALSE |
| Terraform | スキル | 第3コマ | `plan` 差分の読み解き（`~` と `-/+`） | ソロ | 2026-12-24 | FALSE |
| Terraform | スキル | 第4コマ | `outputs` 設計・機密保護と進捗管理 | ソロ | 2026-12-24 | FALSE |
| Terraform | スキル | 第5コマ | 【総仕上げ】`Canyon` マルチ環境コード化 | ソロ | 2026-12-24 | FALSE |

---

## 2. Canyon（cny）マルチ環境 IaC 設計の振り返り

- **`dev` / `stg` / `prd` の環境差分と State 分離の設計意図**：
  - TODO: なぜ `prd` だけ `ha_replicas = 2`・`waf_mode = "block"` にし、環境ごとに `.tfstate` を分離する必要があるのか記載してください
- **`plan` 確認と機密情報（`canyon_signing_key`）保護の工夫**：
  - TODO: `apply` 前に `plan` で確認すべきポイント（`-/+` 有無など）と、署名キーを Git や出力 JSON に平文露出させないために取った対策を記載してください
