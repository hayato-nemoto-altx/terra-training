# Terraform 進捗確認表（Course 0 / Vol.3 基本動作習得トラッカー）

各コマのハンズオンと PR セルフレビューが完了したら、`完了日` を記入し、`実施ステータス` を `FALSE` から `TRUE` に更新してください。

| 大項目 | 中項目 | コマ | スキル項目 | 備考（確認した動作） | 参考資料パス | 進行 | 完了日 | 実施ステータス |
| :--- | :--- | :---: | :--- | :--- | :--- | :---: | :---: | :---: |
| Terraform | スキル | 環境準備 | ローカル環境で Terraform のセットアップ | CLI導入（またはシミュレータ確認）・VS Code拡張設定 | `02_setup/01_environment.md` | ソロ | - | FALSE |
| Terraform | スキル | 第1コマ | Terraform の基本サイクルと State 理解 | `init`⇒`fmt`⇒`validate`⇒`plan`⇒`apply`⇒`destroy`・手動削除からの自動復旧 | `03_hands-on/01_terraform_hello_world.md` | ソロ | - | FALSE |
| Terraform | スキル | 第2コマ | 3文字コード変数化と `tfvars` 環境分離 | `{sys_code}-{env}-{role}01`・必須5タグ・`dev`/`stg`/`prd` State分離 | `03_hands-on/02_vars_and_env_separation.md` | ソロ | - | FALSE |
| Terraform | スキル | 第3コマ | `plan` 差分の読み解き（`~` と `-/+`） | インプレース更新(`~`)と危険な再作成(`-/+` / `0 to destroy`)の見極め | `03_hands-on/03_plan_diff_update_vs_replace.md` | ソロ | - | FALSE |
| Terraform | スキル | 第4コマ | `outputs` 設計・機密保護と進捗管理 | `TF_VAR_` 環境変数注入・`sensitive = true` マスク・`.gitignore` 確認 | `03_hands-on/04_outputs_and_progress_tracking.md` | ソロ | - | FALSE |
| Terraform | スキル | 第5コマ | 【総仕上げ】`Canyon` マルチ環境コード化 | `cny-dev/stg/prd-apigw01` 実装・静的セキュリティ検査・PRセルフマージ | `03_hands-on/05_vol3_capstone_mission.md` | ソロ | - | FALSE |
