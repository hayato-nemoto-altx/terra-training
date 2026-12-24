# 05_playground（Course 0 / Vol.3 ハンズオン資材一式）

このフォルダには、Course 0 / Vol.3（第1コマ〜第5コマ）で使用する Terraform スターターコード、進捗確認表テンプレート、オフライン Terraform 動作シミュレータ、および HCL 静的セキュリティ検査スクリプトが格納されています。

## 収録資材一覧

- `.env.example`：第4コマ・第5コマで機密変数を `TF_VAR_` 環境変数として注入する際のサンプル定義
- `terraform_step1/`
  - `versions.tf`, `main.tf`：第1コマ用。`hashicorp/local` プロバイダで `Mesa`（`msa`）取込APマニフェストJSONを生成する最小構成
- `terraform_step2/`
  - `versions.tf`, `variables.tf`, `main.tf`, `envs/dev.tfvars`, `envs/prd.tfvars`：第2コマ・第4コマ用。3文字コード規約（`{sys_code}-{env}-{role}01`）と環境分離スターター
- `terraform_step3/`
  - `versions.tf`, `variables.tf`, `main.tf`：第3コマ用。組込 `terraform_data` リソースで `Caldera`（`cld-prd-db01`）の安全な更新（`~`）と危険な再作成（`-/+`）を比較体験する構成
- `templates/`
  - `terraform_progress_tracker.md`：第4コマで作成・更新する「Terraform 進捗確認表」テンプレート
- `scripts/`（すべて Python 3 標準ライブラリのみで動作）
  - `simulate_terraform_local.py`：社内プロキシ等で Terraform CLI が使えない環境向けのオフライン `plan / apply / destroy` シミュレータ
  - `inspect_tf_basics.py`：HCL 括弧整合・必須5共通タグ・3文字コード規約・シークレット直書き防止を検査する静的リンター（第2・4コマ）
  - `inspect_vol3_submission.py`：第5コマ（Vol.3 総仕上げ演習）の全成果物を一括検査するセルフチェッカー
- `missions/vol3_capstone/`
  - `mission_brief.md`, `report_template.md`：第5コマの `Canyon`（`cny`）境界ゲートウェイ IaC 化要件定義書と完了レポート雛形
