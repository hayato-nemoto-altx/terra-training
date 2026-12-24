# 座学②：GCE・GKE Autopilot・Cloud SQL（シングル vs HA）・GCS の設計ポイント

次世代基盤 `Strata`（`str`）では、ステートフルなデータ保管に **Cloud SQL / Cloud Storage（GCS）**、コンテナ実行基盤に **GKE Autopilot**、外形監視やバッチ補助に **GCE Ubuntu** を組み合わせています。それぞれのセキュリティと可用性の急所を整理します。

---

## 1. Cloud SQL（MySQL 8.0）：`dev` シングル構成と `prd` マルチゾーンHA構成の切り替え

開発環境（`str-dev`）まで本番と同じ冗長DBにするとクラウド費用が2倍かかってしまいます。Terraform の三項演算子を使って、1つのコードパターンで可用性レベルを切り替えます。

* **`availability_type`**：
  - `dev` / `stg`：**`"ZONAL"`**（シングルゾーン構成・低コスト）
  - `prd`：**`"REGIONAL"`**（プライマリゾーンとスタンバイゾーンに同期レプリカを自動配置し、ゾーン障害時に自動フェイルオーバーする高可用性構成）
* **ネットワーク非公開の徹底**：
  `ip_configuration` ブロックで **`ipv4_enabled = false`**（パブリックIP自体を持たせないプライベートIP専用構成）とし、VPC 内部からのみ接続させます。また本番（`prd`）では誤操作による `terraform destroy` 事故を防ぐため **`deletion_protection = true`** と **`point_in_time_recovery_enabled = true`（バイナリログ有効化）** を必須にします。

---

## 2. Cloud Storage（GCS）と GCE Ubuntu の鉄則

* **Cloud Storage（GCS）の2大セキュリティ設定**：
  1. **`uniform_bucket_level_access = true`**：オブジェクト単位の古い複雑な ACL を無効化し、IAM ポリシーに権限管理を一本化します。
  2. **`public_access_prevention = "enforced"`**：誰かが誤って `allUsers` 権限を付けようとしてもクラウド側で強制ブロックします（AWS S3 の Public Access Block と同じ役割です）。
* **GCE Ubuntu インスタンスの鉄則**：
  - OS イメージは LTS（`ubuntu-os-cloud/ubuntu-2204-lts` 等）を指定し、パブリックIP（`access_config` ブロック）を極力持たせず Cloud NAT ＋ Identity-Aware Proxy（IAP：`35.235.240.0/20` からの限定 SSH）で管理します。
  - デフォルト SA ではなく専用 `google_service_account` を割り当てます。

---

## 3. GKE Autopilot と Datadog 監視 Pod 設計

従来の GKE Standard モードではワーカーノード（VM）の台数やOSパッチを人間が管理する必要がありましたが、**GKE Autopilot（`enable_autopilot = true`）** では Google がノード管理・セキュリティ強化をすべて自動で行い、私たちは **Pod（コンテナ）のマニフェスト定義とリソース要求（`requests` / `limits`）** だけに集中できます。

### GKE 上の監視設計
1. **`private_cluster_config`**：ワーカーノードがインターネットから直接アクセスされないよう `enable_private_nodes = true` を有効化します。
2. **Datadog Agent の配備と Secret 分離**：
   - GKE 上の Pod メトリクス・コンテナログを収集するため、Datadog Agent（または Datadog Operator）を配備します。
   - このとき Kubernetes マニフェスト（YAML）の中に `DD_API_KEY` を平文の `value:` で直書きするのは厳禁です！必ず **`secretKeyRef`（Kubernetes Secret からの参照）** を使い、すべての Pod に CPU/Memory の `requests` と `limits` を明記します（Autopilot ではリソース指定に基づき適切なコンピュート枠が自動割り当てされます）。
