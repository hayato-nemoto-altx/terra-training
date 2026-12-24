# 【Course 2 / Vol.2】Terraform × Datadog チーム運用 ＆ Webhook自動通知コード化（全8コマ）

ようこそ！このフォルダ（`vol2-terraform-datadog-ops/`）は、`terra-02-datadog-iac`（Course 2）の後半巻となる **第2巻（Vol.2）** です。

Vol.1 では Datadog の画面や API を使って Log Pipeline・Multi Alert・`Zenith` 用統合ダッシュボードを構築しました。しかし実務のチーム運用で数十〜数百個のモニターを GUI 手作業のまま管理していると、**「誰かが夜間に画面から閾値を緩めて戻し忘れた（構成ドリフト）」「検証環境（`stg`）で試した設定を本番（`prd`）へ転記するときに条件を間違えた」「複数メンバーの同時変更で設定が先祖返りした」** という事故が必ず起きます。

本巻では、**Terraform（Datadog Provider v4）** を使い、Monitor・Log Pipeline・境界検問 **`Canyon`（`cny`）** 経由で中核監視基盤 **`Mesa`（`msa`）** へ連携する署名付き Webhook・**`Zenith`（`znt`）** Dashboard のすべてをコード化し、**`stg ➔ prd` の PR デプロイ・ドリフト検知と解消・`.tf` コンフリクト解消と `for_each` 分割・Provider バージョン移行と `git revert` 切り戻し** まで、現場のチーム運用フローを丸ごと体得します。

> [!TIP]
> **無料トライアル期間外やプロキシ制限PCでも100%完走できます！**
> 本物の Terraform CLI ＋ Datadog 無料トライアル環境で実リソースを作成する手順に加え、Python 3 標準ライブラリのみで `.tf` / `.tfvars` と模擬リモートステートを比較して GUI ドリフト検知や `plan` 差分を体験できるシミュレータ（`simulate_drift_and_plan.py`）と HCL セキュリティリンター（`inspect_hcl_and_security.py`）を同梱しています。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[Datadog・ログ構造化・Webhook・ドリフト の超入門ガイド](../docs/01_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.2のゴールと Monitoring as Code 全体像）](./00_intro/00_README.md)**
2. **座学編（手を動かす前に押さえる Datadog IaC チーム運用の急所）**
   - [2-1. Datadog Provider v4 の環境変数認証と default_tags 設計](./01_lecture/01_datadog_provider_v4_and_auth.md)
   - [2-2. stg ➔ prd のPRデプロイフローと GUI 手動変更（ドリフト）への対処](./01_lecture/02_pr_deploy_and_drift_reconcile.md)
   - [2-3. Canyon 向け署名付き Webhook のコード化・Grok エスケープ回避・安全なバージョン移行](./01_lecture/03_webhook_iac_and_upgrade_safety.md)
3. **[環境準備編（Application Key の発行と .env 設定）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 30〜45分 × 全8コマ）**
   - [第1コマ：Application Key 設定と Terraform による初回 Monitor コード化（約30分）](./03_hands-on/01_provider_auth_and_first_monitor.md)
   - [第2コマ：Log Pipeline のコード化と file() 外部読み込みによる Grok 記号衝突回避（約35分）](./03_hands-on/02_pipeline_as_code_and_escape.md)
   - [第3コマ：Canyon 経由で Mesa へ通知する Webhook 統合と Dashboard の Terraform 実装（約40分）](./03_hands-on/03_webhook_to_canyon_and_dashboard_iac.md)
   - [第4コマ：ステート分離による stg 先行検証から prd 適用・即 main マージ運用（約35分）](./03_hands-on/04_stg_to_prod_pr_workflow.md)
   - [第5コマ：GUI 手動変更（ドリフト）の plan 検知とコード整合対応（約40分）](./03_hands-on/05_detect_and_reconcile_drift.md)
   - [第6コマ：.tf コンフリクト解消とサービス別ファイル分割・for_each 一括量産（約40分）](./03_hands-on/06_hcl_conflict_and_for_each_split.md)
   - [第7コマ：Provider v3➔v4 廃止属性修正と git revert による安全な切り戻し（約35分）](./03_hands-on/07_provider_upgrade_and_rollback.md)
   - [第8コマ：Vol.2 総仕上げ演習（Bison / Beaver 監視の分割実装と本番ドリフト監査PR完結）（約45分）](./03_hands-on/08_vol2_capstone_mission.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
