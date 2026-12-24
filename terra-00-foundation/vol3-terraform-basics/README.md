# 【Course 0 / Vol.3】Terraform（IaC）の基本動作（全5コマ）

ようこそ！このフォルダ（`vol3-terraform-basics/`）は、`terra-00-foundation`（Course 0：共通基本動作編）の最終巻となる **第3巻（Vol.3）** です。

今後の専門コース（Course 2 の Datadog コード管理、Course 3 の AWS / GCP マルチクラウド構築、Course 4 のデータ基盤監視）へ進む前に、**クラウドアカウントやクレジットカード登録を一切使わず**、ローカル環境だけで **Terraform の基本ライフサイクル・State（状態管理）・3文字コード変数化と `dev`/`stg`/`prd` 環境分離・`plan` 差分の危険見極め・機密保護と進捗管理** を安全に体得します。

> [!TIP]
> **社内プロキシ制限等で Terraform CLI が導入できない環境でも完走できます！**
> 本巻では本物の Terraform CLI（`hashicorp/local` および組込 `terraform_data`）を使った手順に加え、Python 3 標準ライブラリのみで `.tf` / `.tfvars` を解析して `plan` / `apply` / `destroy` の挙動を再現するオフラインシミュレータ（`simulate_terraform_local.py`）と静的リンター（`inspect_tf_basics.py`）を同梱しています。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[Git・Linux・Docker・SQL・Terraform の超入門ガイド](../docs/02_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.3のゴールと後続コースへの繋がり）](./00_intro/00_README.md)**
2. **座学編（手を動かす前に押さえる IaC の3大原則）**
   - [2-1. Infrastructure as Code の思想と Terraform State（.tfstate）の役割](./01_lecture/01_iac_and_terraform_state.md)
   - [2-2. 変数（variable / tfvars）による dev・stg・prd 分離と plan 差分の読み方](./01_lecture/02_variables_tfvars_and_plan.md)
   - [2-3. IaC運用における機密情報保護と Terraform 進捗管理ルール](./01_lecture/03_secret_protection_and_gitignore.md)
3. **[環境準備編（ローカル環境での Terraform CLI セットアップと動作確認）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 30〜45分 × 全5コマ）**
   - [第1コマ：ローカル環境での Terraform セットアップと基本サイクル（init/plan/apply/destroy）（約30分）](./03_hands-on/01_terraform_hello_world.md)
   - [第2コマ：3文字コード規約（{sys_code}-{env}）に基づく変数化と tfvars 切り替え（約35分）](./03_hands-on/02_vars_and_env_separation.md)
   - [第3コマ：plan 差分の読み解き（安全な更新 `~` と危険な再作成 `-/+` の見極め）（約35分）](./03_hands-on/03_plan_diff_update_vs_replace.md)
   - [第4コマ：outputs 設計・機密変数の安全な注入と Terraform 進捗確認表・PR運用（約35分）](./03_hands-on/04_outputs_and_progress_tracking.md)
   - [第5コマ：Vol.3 総仕上げ演習（Canyon 境界ゲートウェイ マルチ環境テンプレートのコード化と静的検査）（約45分）](./03_hands-on/05_vol3_capstone_mission.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
