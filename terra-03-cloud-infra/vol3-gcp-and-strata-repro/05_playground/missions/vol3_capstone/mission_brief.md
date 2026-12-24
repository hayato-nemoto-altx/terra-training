# Course 3 / Vol.3 総仕上げ演習：次世代基盤 Strata Dev/Prd 環境差分コード一式とインフラ静的監査

## ミッション背景
第4コマでモジュール化した GCP Public API 受付基盤（`modules/public_api`）と第5コマで再現した開発環境（`envs/strata_dev`）をベースに、いよいよ **次世代基盤 `Strata` の本番環境（`gcp_work/envs/strata_prd/`）** の Terraform コードを完成させます。

`str-dev`（コスト効率重視のシングル構成）と `str-prd`（マルチゾーン高可用性・削除保護・コールドスタート防止構成）の環境差分を正確にコード表現し、全ディレクトリ横断の静的セキュリティ監査＆サーバーレス実動テストを通過させて Pull Request を完結させてください。

---

## 作成・提出する成果物一覧

1. **GCP 基礎インフラ ＆ GKE ワークロード定義（第1・2コマ成果物）**
   - `gcp_work/base_infra/`（カスタム VPC・IAP 限定 SSH・専用 SA 付き内部 GCE・非公開強制 GCS・環境連動 Cloud SQL・プライベートノード GKE Autopilot）
   - `gcp_work/k8s_manifests/strata_workloads.yaml`（ワーカー Deployment ＆ `secretKeyRef`・`resources`・必須5ラベル付き Datadog Agent DaemonSet）
2. **Cloud Functions レシーバ ＆ Public API 汎用モジュール（第3・4コマ成果物）**
   - `functions_work/public_api_receiver.py`（許可 `User-Agent` ＆ `X-Terra-Signature` 検証、`api_type: "cloud_public_api"` 正規化、Pub/Sub 属性付与）
   - `gcp_work/modules/public_api/`（API Gateway ＋ Cloud Functions Gen2 ＋ Pub/Sub ＋ Dead Letter Topic、`allUsers` 非公開・API GW 専用 SA 呼び出し）
3. **`Strata` 開発環境（`str-dev`）＆ 本番環境（`str-prd`）の再現コード（第5コマ＋第6コマ新規作成）**
   - `gcp_work/envs/strata_dev/main.tf`：`project_id = "terra-strata-dev"`, `env = "dev"`, `module "strata_public_api"` 呼び出し（`min_function_instances = 0`）、シングル Cloud SQL（`availability_type = "ZONAL"`, `deletion_protection = false`）。
   - `gcp_work/envs/strata_prd/main.tf`（★今回新規作成）：
     - `project_id = "terra-strata-prd"`, `env = "prd"`, 非重複サブネット（例：`10.62.10.0/24`）
     - `module "strata_public_api"` 呼び出し（本番コールドスタート防止のため **`min_function_instances = 2` 以上**、`max_function_instances = 20` 以上）
     - 本番 GKE Autopilot クラスタ `str-prd-gke01`（`enable_autopilot = true`, `enable_private_nodes = true`, `deletion_protection = true`）
     - 本番マルチゾーンHA Cloud SQL `str-prd-sql01`（**`availability_type = "REGIONAL"`**, **`deletion_protection = true`**, **`ipv4_enabled = false`**, **`point_in_time_recovery_enabled = true`**）
4. **環境再現・差分設計レポート：`reports/vol3_capstone_report.md`**
   - `report_template.md` をコピーし、`str-dev` と `str-prd` の設計差分表およびすべての `TODO:` を自分の言葉で記入すること。
