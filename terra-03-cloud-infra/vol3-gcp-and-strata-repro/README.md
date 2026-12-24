# 【Course 3 / Vol.3】GCPサーバー/サーバーレス構築 ＆ 次世代基盤 Strata 再現（全6コマ）

ようこそ！このフォルダ（`vol3-gcp-and-strata-repro/`）は、`terra-03-cloud-infra`（Course 3：AWS / GCP 基盤構築・DB無停止保守編）の最終巻となる **第3巻（Vol.3）** です。

Vol.1・Vol.2 では AWS 上の中核監視基盤 `Mesa` / `Caldera` / `Gale` / `Falcon` を構築・保守しました。本巻では舞台を **Google Cloud（GCP）** に広げ、全体構成図のカラム③下部にある次世代コンテナ＆サーバーレス基盤 **`Strata`（`str`）** を Terraform でコード構築します。

GCE Ubuntu・Cloud Storage（GCS）・Cloud SQL MySQL（シングル構成 vs マルチゾーンHA構成）・GKE Autopilot（ワーカーPod＋Datadog監視Pod）・サーバーレス（API Gateway ➔ Cloud Functions ➔ Pub/Sub）を一通りコード化したうえで、実務で非常にニーズの高い **「既存で稼働している GCP Public API 受付環境を Terraform モジュール化し、次世代基盤 `Strata` の開発環境（`str-dev`）および本番環境（`str-prd`）へ寸分違わず再現する」** プロジェクトを完遂します。

> [!TIP]
> **Google Cloud の実アカウントやクレジットカード登録は一切不要です！**
> すべてのコマに Python 3 標準ライブラリのみで動作する **GCP Terraform / Kubernetes マニフェスト静的セキュリティ監査リンター（`inspect_gcp_strata_hcl.py`）** と、**API Gateway ➔ Cloud Functions ➔ Pub/Sub（＋DLQ）ローカル実動エミュレータ（`simulate_gcp_public_api.py`）** を同梱しているため、課金リスクゼロで最後まで完走できます。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[クラウド（AWS / GCP）・VPC・サーバーレス・DB冗長化 の超入門ガイド](../docs/01_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.3のゴールと次世代基盤 Strata アーキテクチャ）](./00_intro/00_README.md)**
2. **座学編（AWS 経験者が最速で Google Cloud と環境再現設計を掴む3講義）**
   - [2-1. Google Cloud 上の次世代基盤 Strata（dev / stg / prd）全体アーキテクチャ](./01_lecture/01_gcp_strata_architecture.md)
   - [2-2. GCE・GKE Autopilot・Cloud SQL（シングル vs HA）・GCS の設計ポイント](./01_lecture/02_gke_autopilot_and_cloud_sql_ha.md)
   - [2-3. API Gateway / Cloud Functions / Pub/Sub と Terraform モジュールによる環境再現](./01_lecture/03_gcp_serverless_and_module_reuse.md)
3. **[環境準備編（作業ディレクトリの切り替えとサービスアカウント鍵事故防止）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 30〜45分 × 全6コマ）**
   - [第1コマ：GCP サーバー＆DB構築の Terraform 化（GCE Ubuntu / Cloud Storage GCS / Cloud SQL MySQL）（約35分）](./03_hands-on/01_gcp_gce_ubuntu_gcs_and_sql.md)
   - [第2コマ：GKE クラスタおよびワーカーPod＋Datadog監視Pod構成のコード定義（約35分）](./03_hands-on/02_gcp_gke_and_datadog_pod.md)
   - [第3コマ：GCP サーバーレス構築（API Gateway ➔ Cloud Functions ➔ Pub/Sub のローカル実動とHCL実装）（約40分）](./03_hands-on/03_gcp_serverless_apigw_cf_pubsub.md)
   - [第4コマ：Terraform による GCP Public API 受付環境のモジュール化・コード化（約35分）](./03_hands-on/04_codify_gcp_public_api.md)
   - [第5コマ：GCP Public API の環境を次世代基盤 Strata Dev（str-dev）に再現するコード実装（約40分）](./03_hands-on/05_reproduce_public_api_in_strata_dev.md)
   - [第6コマ：Vol.3 総仕上げ演習（Strata Dev/Prd 環境差分コード一式とインフラ静的監査PR完結）（約45分）](./03_hands-on/06_vol3_capstone_mission.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
