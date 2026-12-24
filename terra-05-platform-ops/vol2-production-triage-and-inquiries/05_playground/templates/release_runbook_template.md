# 本番変更リリース作業手順書（Runbook）：TerraPay 専用リレーノード新設 ＆ Raven 失敗検知モニター導入

- **変更管理番号**：CHG-20261224-FINAL-01
- **対象ホスト / グローバルIP**：`flc-prd-pay01`（`203.0.113.88` / `tenant:terrapay` / `sys_code:flc` / `env:prd`）
- **実施チーム**：基盤技術チーム（`@platform-ops`）

---

## 1. 変更概要とアーキテクチャ範囲

- **変更の目的と構成要素**：
  - TODO: `TerraPay` (`tpy`) 専用リレーサーバ `flc-prd-pay01` (`203.0.113.88`)・専用 SQS キュー `gal-prd-sqs-tpy` (+DLQ) の新設と、今朝の事象を受けた恒久対策である `Raven` (`rvn`) 外部通知失敗モニター導入の概要を記載してください

---

## 2. 作業前の事前確認（Pre-flight Check）

- **機密保護・静観設定・事前差分チェック**：
  - TODO: ① `git status` による `.env` / `.tfstate` 非混入確認、② 構築中の誤報を防ぐ `host:flc-prd-pay01` 限定かつ終了時刻明示の Downtime 設定、③ `terraform plan` での `0 to destroy`（既存破壊ゼロ）確認を記載してください

---

## 3. リリース実施手順（Step-by-Step）

1. **クラウドリソース（Terraform）の本番適用**：
   - TODO: `flc_pay_infra.tf` の `apply` 手順を記載してください
2. **OS構成管理・UFWポート遮断（Ansible Playbook）の適用と冪等性確認**：
   - TODO: `harden_flc_pay.yml` を適用し、2回目の実行で `changed=0` になることを確認する手順を記載してください
3. **`Raven` 失敗検知モニターの有効化と PR 即時マージ**：
   - TODO: モニター反映と、構成ドリフトを防ぐための GitHub PR `main` 即時マージ手順を記載してください

---

## 4. リリース後の正常性確認 ＆ Shodan 公開ポート露出監査

- **Shodan / InternetDB による外部露出ゼロ監査（必須）**：
  - TODO: グローバルIP `203.0.113.88` に対して Shodan 検索クエリ（`ip:203.0.113.88`）および `https://internetdb.shodan.io/203.0.113.88` で外部公開ポートを確認し、`443/tcp` のみ公開・管理ポート（`22` / `3306` / `10050`）の露出が `0件` であることを確認する手順を記載してください
- **E2E 疎通確認**：
  - TODO: テストイベント送信から `Caldera` 2層DB 格納および Downtime 解除までの確認を記載してください

---

## 5. 切り戻し判断基準とロールバック手順（Rollback Plan）

- **定量的な切り戻し判断基準（Abort Triggers）**：
  - TODO: 何件以上の DLQ 滞留、何%以上のエラー率、何件以上の誤発報、または管理ポート露出検知時に即時切り戻すか、具体的な数値を明記してください
- **具体的な切り戻しコマンド手順**：
  - TODO: `git revert HEAD` および `terraform apply` による安全なロールバック手順を記載してください
