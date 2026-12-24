# 第2コマ：GKE クラスタおよびワーカーPod＋Datadog監視Pod構成のコード定義（約35分）

全体構成図のカラム③下部にある通り、次世代基盤 **`Strata`（`str`）** の中核コンピュートは **GKE Autopilot クラスタ（`str-*-gke01`）** であり、その上でキュー処理ワーカー Pod と **Datadog Agent 監視 Pod** が稼働しています。

第2コマでは、① プライベートノード構成の **GKE Autopilot クラスタの Terraform 定義（`gke_autopilot.tf`）** と、② その上で動く **ワーカー Deployment ＋ Datadog Agent DaemonSet の Kubernetes マニフェスト（`k8s_manifests/strata_workloads.yaml`）** を実装し、シークレット直書き防止やリソース制限をリンターで検証します！

---

## Step 1. 作業ブランチを切り、GKE Autopilot クラスタ定義を追加する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol3-gke-datadog-pod
```

第1コマで作った `gcp_work/base_infra/` の VPC・サブネット上に、GKE Autopilot クラスタを定義する `gcp_work/base_infra/gke_autopilot.tf` を作成します。

```bash
cat << 'EOF' > gcp_work/base_infra/gke_autopilot.tf
# Strata 次世代コンテナ基盤: GKE Autopilot クラスタ (プライベートノード + Workload Identity)

resource "google_container_cluster" "strata_gke01" {
  name     = "str-${var.env}-gke01"
  location = var.gcp_region

  # ノード管理・OSセキュリティ強化を自動化する Autopilot モードを有効化
  enable_autopilot = true

  network    = google_compute_network.strata_vpc.id
  subnetwork = google_compute_subnetwork.strata_app_subnet.id

  # ワーカーノードに外部グローバルIPを持たせないプライベートクラスタ構成
  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = false
    master_ipv4_cidr_block  = "172.16.0.32/28"
  }

  release_channel {
    channel = var.env == "prd" ? "REGULAR" : "RAPID"
  }

  deletion_protection = var.env == "prd" ? true : false
  resource_labels     = local.strata_labels
}
EOF
```

---

## Step 2. ワーカー Pod ＆ Datadog 監視 Pod の Kubernetes マニフェストを作成する

次に、GKE クラスタへデプロイするマニフェストを準備します。まずコピー元の壊れたスターターを確認してみましょう。

```bash
mkdir -p gcp_work/k8s_manifests
cp 05_playground/sample_k8s/strata_workloads_broken.yaml gcp_work/k8s_manifests/strata_workloads.yaml

python3 05_playground/scripts/inspect_gcp_strata_hcl.py   --mode gke-k8s   --dir gcp_work/base_infra   --k8s-manifest gcp_work/k8s_manifests/strata_workloads.yaml
```

スターターの YAML には3つの重大な問題がありました！
1. **`DD_API_KEY` が平文 `value: "123456..."` でマニフェストに直書きされている**（`secretKeyRef` を使うべき！）。
2. **GKE Autopilot で必須となる `resources`（`requests` / `limits`）が未定義** になっている。
3. **Terra 必須5共通ラベル（`tenant`, `system`, `sys_code`, `env`, `managed_by`）** が Pod ラベルに揃っていない。

VS Code で `gcp_work/k8s_manifests/strata_workloads.yaml` を開き、以下のセキュアな2リソース定義（① `strata-queue-worker` Deployment、② `datadog-agent` DaemonSet）に書き換えて保存しましょう！

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: strata-queue-worker
  namespace: strata-apps
  labels:
    tenant: platform
    system: strata
    sys_code: str
    env: prd
    managed_by: kubernetes
spec:
  replicas: 2
  selector:
    matchLabels:
      app: strata-queue-worker
      sys_code: str
  template:
    metadata:
      labels:
        app: strata-queue-worker
        tenant: platform
        system: strata
        sys_code: str
        env: prd
        managed_by: kubernetes
    spec:
      serviceAccountName: strata-worker-ksa
      containers:
        - name: worker
          image: asia-northeast1-docker.pkg.dev/terra-strata/containers/queue-worker:1.2.0
          env:
            - name: PUBSUB_SUBSCRIPTION
              value: "gal-prd-sub-publicapi"
            - name: DD_AGENT_HOST
              valueFrom:
                fieldRef:
                  fieldPath: status.hostIP
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "500m"
              memory: "1Gi"
---
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: datadog-agent
  namespace: monitoring
  labels:
    tenant: platform
    system: strata
    sys_code: str
    env: prd
    managed_by: kubernetes
spec:
  selector:
    matchLabels:
      app: datadog-agent
  template:
    metadata:
      labels:
        app: datadog-agent
        tenant: platform
        system: strata
        sys_code: str
        env: prd
        managed_by: kubernetes
    spec:
      containers:
        - name: agent
          image: gcr.io/datadoghq/agent:7
          env:
            - name: DD_API_KEY
              valueFrom:
                secretKeyRef:
                  name: datadog-secret
                  key: api-key
            - name: DD_SITE
              value: "ap1.datadoghq.com"
            - name: DD_LOGS_ENABLED
              value: "true"
            - name: DD_TAGS
              value: "tenant:platform system:strata sys_code:str env:prd managed_by:gke_autopilot"
          resources:
            requests:
              cpu: "200m"
              memory: "256Mi"
            limits:
              cpu: "400m"
              memory: "512Mi"
```

---

## Step 3. GKE HCL ＋ Kubernetes マニフェスト検査を通して PR マージ！

```bash
python3 05_playground/scripts/inspect_gcp_strata_hcl.py   --mode gke-k8s   --dir gcp_work/base_infra   --k8s-manifest gcp_work/k8s_manifests/strata_workloads.yaml
```

`✅ PASS` を確認したら、コミット＆プッシュして PR セルフマージを行います。

```bash
git status
git add gcp_work/base_infra/gke_autopilot.tf gcp_work/k8s_manifests/strata_workloads.yaml
git commit -m "Course 3 Vol.3 第2コマ：GKE Autopilot クラスタとワーカーPod・Datadog監視Pod構成を定義"
git push -u origin feature/c3vol3-gke-datadog-pod
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
