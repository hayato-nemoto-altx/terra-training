# Vol.2 の目的と Monitoring as Code 全体像

`Course 0 / Vol.3` で学んだ Terraform の基本動作と、前巻 `Course 2 / Vol.1` で学んだ Datadog の監視設計を合流させるのが本巻のテーマ **Monitoring as Code（監視のコード化とチーム運用）** です。

---

## Vol.2 修了時の到達ゴール

1. **Datadog Provider v4 のセキュアな認証と主要4リソースの実装**
   - `DD_API_KEY` ＋ `DD_APP_KEY` の環境変数自動認証と `api_url`（リージョン整合）を構成し、`datadog_monitor`・`datadog_logs_custom_pipeline`・`datadog_webhook`（`Canyon` 署名ヘッダ付き）・`datadog_dashboard_json` をコードで一括管理できる。
   - Terraform のテンプレート構文 `%{...}` と衝突する Grok ルールを `file()` で外部ファイル化し、記号エスケープ事故を構造的に防げる。
2. **`stg ➔ prd` ステート分離デプロイと構成ドリフト（GUI手動変更）の統制**
   - 環境別 `.tfvars` と独立した `.tfstate` を用いて `stg` 先行検証 ➔ `prd` 反映 ➔ 即 `main` マージの正規デプロイフローを回せる。
   - 緊急対応などで誰かが GUI から手動変更した差分（ドリフト）を `terraform plan` で検知し、「コードで上書き戻しする」か「妥当な変更として `.tf` 側へ取り込む」かを判断・解消できる。
3. **複数人開発でのコンフリクト予防・`for_each` 量産・バージョンアップと切り戻し**
   - 3文字システムコード別ファイル分割（`monitors_cht.tf` / `monitors_bsn.tf` / `monitors_bvr.tf`）と `for_each` による標準モニター量産ができる。
   - Provider メジャーアップグレード（v3 ➔ v4）での廃止属性エラーを解消でき、誤った監視変更を本番投入した際に `git revert` ➔ `apply` で安全に切り戻せる。

---

## 演習の舞台：GitHub PR ➔ Terraform ➔ Datadog ➔ Canyon / Mesa / Raven

```text
[GitHub Private Repo (main)]
  ├── monitors_cht.tf / monitors_bsn.tf / monitors_bvr.tf
  ├── pipelines_bsn.tf + grok_rules/bison_pgw.grok
  ├── webhooks_canyon.tf / dashboards_zenith.tf
  └── envs/stg.tfvars  &  envs/prd.tfvars
         │
         │ ① stg 先行 apply ➔ PR セルフレビュー ➔ prd apply & main マージ
         ▼
  ☁️ [Datadog (Provider v4 管理)]
      ├─ Log Pipeline / Zenith Dashboard
      ├─ Multi Alert Monitors (cht / bsn / bvr)
      └─ Webhook (@webhook-terra-canyon-prd)
             │
             │ ② アラート発報時: User-Agent & X-Terra-Signature ヘッダ付与
             ▼
      [境界検問: Canyon (cny)] ──▶ [中核監視基盤: Mesa (msa)] ──▶ [自動通知: Raven (rvn)]
```

---

## 作業ディレクトリの注意

コマンドを実行する際は、必ずターミナルで **`cd vol2-terraform-datadog-ops`** に移動した状態で作業してください（Vol.1 からの移動時は `cd ../vol2-terraform-datadog-ops`）。
