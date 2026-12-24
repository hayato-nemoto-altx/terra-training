# 本番変更リリース作業手順書（Runbook）：TerraMart Orca 倉庫別欠品カスタムメトリクス監視導入

- **変更管理番号**：CHG-20261224-ORCA-04
- **対象システム**：`TerraMart` データマート基盤 `Orca`（`sys_code: orc` / `env: prd`）
- **担当チーム**：`@platform-ops` / `terramart-data-sre`

---

## 1. 変更概要と影響範囲

- **変更の目的**：
  - TODO: `ORC_PRD_DWH.MARTS.DIM_INVENTORY` から倉庫×カテゴリ別の欠品 SKU 数を15分間隔で計測し、統合監視基盤 `Mesa` へ自動発報する目的を記載してください
- **既存サービス・DWH への影響**：
  - TODO: 監視専用 `ORC_PRD_MON_WH` (`XSMALL`, `AUTO_SUSPEND=60`) を使用するため本番バッチウェアハウスへの負荷干渉がない旨を記載してください

---

## 2. 作業前の事前確認（Pre-flight Check）

- **権限・鍵・コスト設定の事前確認項目**：
  - TODO: RSA 秘密鍵パーミッション (`600`)、`ORC_PRD_MON_WH` の Resource Monitor 設定、および `stg` 環境での先行検証完了確認について記載してください

---

## 3. リリース実施手順（Step-by-Step）

1. **Datadog Agent `snowflake.d/conf.yaml` の配備と構文チェック**：
   - TODO: Ansible または構成管理による `snowflake_conf.yaml` 反映と `datadog-agent configcheck` / 再起動手順を記載してください
2. **Terraform Monitor の差分確認と本番適用**：
   - TODO: `terraform plan` で `0 to destroy` を確認してから `prd` ステートへ `terraform apply` し、直後に GitHub PR を `main` へマージする手順を記載してください

---

## 4. リリース後の正常性確認（Post-release Verification）

- **確認項目（リリース後15〜30分以内）**：
  - TODO: ① `terra.orca.inventory.stockout_sku_count` メトリクスの到着確認、② Snowflake クエリ実行時間（5秒以内）と60秒後のウェアハウス自動サスペンド確認、③ 不要な誤報が出ていないことの確認方法を記載してください

---

## 5. 切り戻し判断基準とロールバック手順（Rollback Plan）

- **定量的な切り戻し判断基準（Abort / Rollback Triggers）**：
  - TODO: 何秒以上のクエリ遅延、何分以上のウェアハウス未サスペンド、または何件以上の意図しない誤発報が発生したら即時切り戻すか、数値基準を明記してください
- **具体的な切り戻し手順**：
  - TODO: Git の `git revert HEAD` と `terraform apply` による Monitor 切り戻し、および Agent 設定のロールバック手順を記載してください
