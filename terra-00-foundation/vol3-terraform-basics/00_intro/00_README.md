# Vol.3 の目的と後続コースへの繋がり

インフラや監視設定を Web ブラウザの画面（GUI）から手作業でポチポチ作っていると、「検証環境（`stg`）と本番環境（`prd`）で設定が微妙に違う」「誰がいつ閾値を変えたのか履歴が残らない」「同じ構成を次世代基盤へ再現するのに丸2日かかる」といった問題が必ず発生します。

これらを解決するのが、インフラ構成をコード（HCL：HashiCorp Configuration Language）で宣言し、GitHub の Pull Request でレビュー・履歴管理する **Infrastructure as Code（IaC）** と **Terraform** です。

---

## Vol.3 修了時の到達ゴール

1. **Terraform の基本ライフサイクルと冪等性（Idempotency）の体得**
   - `init` ➔ `fmt` ➔ `validate` ➔ `plan` ➔ `apply` ➔ `destroy` の一連の流れを迷わず実行でき、手動で壊されたリソースが `.tfstate` との比較で自動復旧する仕組みを説明できる。
2. **Terra 命名規約（`{sys_code}-{env}-{role}{seq}`）と環境分離の実装**
   - `variable`（入力バリデーション付き）・`locals`・`.tfvars` を組み合わせ、1つのコードベースから `dev` / `stg` / `prd` の構成と5つの必須共通タグ（`tenant`, `system`, `sys_code`, `env`, `managed_by`）を安全に出し分けられる。
3. **`terraform plan` 差分の読み解きによる本番破壊事故の防止**
   - `apply` を押す前に必ず `plan` 出力を読み、無停止で済む **インプレース更新（`~`）** と、DBデータ消失や瞬断を招く **削除＆再作成（`-/+` / `# forces replacement`）** を見分けられる。
4. **機密保護・`outputs` 設計・進捗確認表によるセルフマネジメント**
   - `.tfstate` や `.terraform/`、シークレット値を絶対に Git へ混入させない運用（`.gitignore` と `TF_VAR_` 環境変数）を徹底し、進捗確認表と PR セルフレビューで着実にスキルを積み上げられる。

---

## 本巻から専門コース（Course 2・3・4）へのステップアップ図

```text
[Course 0 / Vol.3（本巻）]
 クラウド登録不要のローカル環境で Terraform の「型」を完全習得！
 (init/plan/apply/destroy, tfstate, variable/tfvars, ~/vs/-/+ 見極め, 機密保護)
        │
        ├──▶ [Course 2] Terraform × Datadog Provider v4
        │     Monitor / Log Pipeline / Canyon向けWebhook / Dashboard のコード管理とドリフト解消
        │
        ├──▶ [Course 3] Terraform × AWS (LocalStack) & GCP (Strata)
        │     VPC / EC2 / Caldera(RDS) / Gale(SQS) / Falcon(Lambda) 構築と GCP Public API 再現
        │
        └──▶ [Course 4] Terraform × データ基盤 Orca (Snowflake)
              カスタムメトリクス監視のコード化と本番変更手順書（Runbook）運用
```

---

## 作業ディレクトリの注意

この巻のコマンドを実行する際は、必ずターミナルで **`cd vol3-terraform-basics`** に移動した状態で作業してください（Vol.2 からの移動時は `cd ../vol3-terraform-basics`）。
