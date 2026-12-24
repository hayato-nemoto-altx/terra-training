# 05_playground（Course 3 / Vol.3 ハンズオン資材一式）

このフォルダには、Course 3 / Vol.3（第1コマ〜第6コマ）で使用する Google Cloud（`hashicorp/google` / `google-beta`）Terraform スターター、Kubernetes マニフェスト雛形、Cloud Functions Gen2 レシーバ雛形、再利用可能な Public API モジュール骨格、および Python 3 標準ライブラリのみで動作する GCP アーキテクチャ監査リンター＆サーバーレスエミュレータが格納されています。

## 収録資材一覧

- `.env.example`：`.env` にコピーして使用するローカル検証用環境変数（サービスアカウント JSON キーを発行せず安全に検証するためのダミーシークレット定義）
- `terraform_gcp/`
  - `versions.tf`, `variables.tf`：`hashicorp/google` および `hashicorp/google-beta`（`~> 5.20`）のプロバイダ要件と共通変数定義
  - `compute_storage_sql_starter.tf`：第1コマ改修用（`0.0.0.0/0` SSH・GCE 外部IP付与・過剰権限デフォルトSA・公開可能 GCS・公開 Cloud SQL・パスワード直書きを含む脆弱スターター）
  - `modules/public_api/`：第4コマで完成させる GCP Public API 受付環境（API Gateway ＋ Cloud Functions Gen2 ＋ Pub/Sub ＋ Dead Letter Topic）汎用モジュール雛形（`variables.tf`, `main.tf`, `openapi_spec.yaml.tftpl`）
  - `envs/strata_dev/main.tf`：第5コマで `modules/public_api` を呼び出して次世代基盤 `Strata` Dev 環境（`str-dev`）へ再現するためのスターター
- `sample_k8s/`
  - `strata_workloads_broken.yaml`：第2コマ改修用（`DD_API_KEY` 平文直書き・リソース制限欠落・必須5共通ラベル欠落の GKE マニフェスト）
- `functions_src/`
  - `public_api_receiver.py`：第3コマで改修する Cloud Functions Gen2 レシーバ雛形（署名・UA検問と `api_type: "cloud_public_api"` 正規化が未実装の状態）
- `scripts/`（すべて Python 3 標準ライブラリのみで動作・外部 `pip install` 不要）
  - `inspect_gcp_strata_hcl.py`：全6コマ対応の GCP Terraform（GCE/GCS/Cloud SQL/GKE/Public API モジュール/`str-dev`・`str-prd` 環境差分）＆ Kubernetes YAML 静的セキュリティ監査リンター
  - `simulate_gcp_public_api.py`：GCP アカウント不要で `API Gateway ➔ Cloud Functions ➔ Cloud Pub/Sub (+ Dead Letter Topic)` をローカル実動テストできるエミュレータ（第3・5・6コマ）
  - `inspect_c3vol3_submission.py`：第6コマ（Vol.3 総仕上げ演習）の全成果物・環境差分・E2E サーバーレス動作を一括検査するセルフチェッカー
- `missions/vol3_capstone/`
  - `mission_brief.md`, `report_template.md`：第6コマの `Strata` Dev/Prd 環境再現・差分実装要件定義書とレポート雛形
