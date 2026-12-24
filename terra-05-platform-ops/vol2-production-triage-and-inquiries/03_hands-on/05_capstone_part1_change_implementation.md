# 第5コマ：【総合演習・前編】本番インフラ変更・監視設定・Ansible/Terraform コード・ポート非公開の一括実装（約45分）

いよいよ第5コマ・第6コマの2コマ連続で、**全6コース（Course 0 〜 Course 5）で培った全スキルを総動員する最終総合演習（Grand Finale Capstone）** に挑みます！

---

## 最終総合演習のミッション背景

1. 自社フィンテック事業 **`TerraPay`（テナント：`terrapay` / 3文字コード：`tpy`）** の取引急増に伴い、専用の高速取込リレーサーバ **`flc-prd-pay01`**（システム：`falcon` / コード：`flc` / グローバルIP：`203.0.113.88` / 内部IP：`10.10.15.21`）を本番環境へ新設します。
2. 同時に、第2コマで発生した「`Raven` の外部起票失敗（`notify_state = 'FAILED'`）への気づき遅れ」の恒久対策として、**`Raven` 通知失敗の自動検知モニター定義** を本番へ同時リリースします。

前編となるこの第5コマでは、まず `05_playground/missions/vol2_capstone/mission_brief.md` を確認し、**① Terraform インフラ定義、② Ansible サーバ構成＆FW遮断 Playbook、③ `Raven` 通知失敗自己監視ルール JSON** のコード3点セットを一括実装します！

---

## Step 1. 作業ブランチを切り、総合演習ディレクトリを準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/c5vol2-grand-finale-release

mkdir -p capstone_work/terraform capstone_work/ansible capstone_work/monitors reports
```

---

## Step 2. コード成果物3点セット（Terraform / Ansible / 自己監視 JSON）を実装する

### ① AWS インフラ定義：`capstone_work/terraform/flc_pay_infra.tf`
* **Security Group（`aws_security_group "flc_pay_sg"`）**：外部着信は信頼済み決済GW CIDR（`["203.0.113.0/24", "198.51.100.0/24"]`）からの **`443/tcp` のみ** とし、`0.0.0.0/0` への管理ポート（`22` / `3306` / `10050`）開放は一切行わない。
* **専用 SQS キュー（`aws_sqs_queue "gale_tenant_tpy"`）＋ DLQ（`aws_sqs_queue "gale_tenant_tpy_dlq"`）**：名前 `gal-prd-sqs-tpy`、`visibility_timeout_seconds = 180`、`redrive_policy`（`maxReceiveCount = 3`）。
* **Terra 必須5共通タグ**：`tenant = "terrapay"`, `system = "falcon"`, `sys_code = "flc"`, `env = "prd"`, `managed_by = "terraform"`。

```bash
cat << 'EOF' > capstone_work/terraform/flc_pay_infra.tf
terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.40"
    }
  }
}

variable "vpc_id" {
  type    = string
  default = "vpc-msa-prd-01"
}

locals {
  tpy_falcon_tags = {
    tenant     = "terrapay"
    system     = "falcon"
    sys_code   = "flc"
    env        = "prd"
    managed_by = "terraform"
  }
}

resource "aws_security_group" "flc_pay_sg" {
  name        = "flc-prd-pay01-sg"
  description = "Allow HTTPS 443 only from trusted TerraPay gateway CIDRs; zero public management ports"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS Webhook from trusted TerraPay CIDRs"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["203.0.113.0/24", "198.51.100.0/24"]
  }

  ingress {
    description = "Zabbix Agent passive check from internal monitoring subnet only"
    from_port   = 10050
    to_port     = 10050
    protocol    = "tcp"
    cidr_blocks = ["10.10.0.0/16"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = local.tpy_falcon_tags
}

resource "aws_sqs_queue" "gale_tenant_tpy_dlq" {
  name                      = "gal-prd-sqs-tpy-dlq"
  message_retention_seconds = 1209600
  tags                      = merge(local.tpy_falcon_tags, { system = "gale", sys_code = "gal" })
}

resource "aws_sqs_queue" "gale_tenant_tpy" {
  name                       = "gal-prd-sqs-tpy"
  visibility_timeout_seconds = 180
  message_retention_seconds  = 345600

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.gale_tenant_tpy_dlq.arn
    maxReceiveCount     = 3
  })

  tags = merge(local.tpy_falcon_tags, { system = "gale", sys_code = "gal" })
}
EOF
```

---

### ② OS構成管理＆ポート遮断 Playbook：`capstone_work/ansible/harden_flc_pay.yml`
* `shell:` / `command:` 不使用の完全冪等 Playbook とし、`zabbix-agent2` ＆ `datadog-agent` 導入、`lookup('env', 'DD_API_KEY')` ＋ `no_log: true`、`handlers`、および UFW 最小権限ルール（`default: deny`、SSH `22/tcp` は踏み台 `203.0.113.10/32` 限定、`10050/tcp` は `10.10.0.0/16` 限定、`443/tcp` のみ公開、`state: enabled`）を定義します。

```bash
cat << 'EOF' > capstone_work/ansible/harden_flc_pay.yml
---
- name: "Provision monitoring agents and enforce UFW port lockdown on flc-prd-pay01"
  hosts: flc-prd-pay01
  become: true
  vars:
    dd_api_key: "{{ lookup('env', 'DD_API_KEY') }}"

  tasks:
    - name: Install monitoring agents via apt
      ansible.builtin.apt:
        name:
          - zabbix-agent2
          - datadog-agent
        state: present
        update_cache: true

    - name: Deploy Datadog Agent config with Terra 5 tags
      ansible.builtin.copy:
        dest: "/etc/datadog-agent/datadog.yaml"
        mode: "0640"
        content: |
          api_key: "{{ dd_api_key }}"
          site: "ap1.datadoghq.com"
          hostname: "flc-prd-pay01"
          logs_enabled: true
          tags:
            - "tenant:terrapay"
            - "system:falcon"
            - "sys_code:flc"
            - "env:prd"
            - "managed_by:ansible"
      no_log: true
      notify: Restart datadog-agent

    - name: Enforce UFW default incoming deny
      community.general.ufw:
        direction: incoming
        default: deny

    - name: Restrict SSH 22/tcp strictly to Terra bastion IP
      community.general.ufw:
        rule: allow
        port: "22"
        proto: tcp
        src: "203.0.113.10/32"

    - name: Restrict Zabbix Agent 10050/tcp strictly to internal VPC
      community.general.ufw:
        rule: allow
        port: "10050"
        proto: tcp
        src: "10.10.0.0/16"

    - name: Allow HTTPS 443/tcp for payment alert relay
      community.general.ufw:
        rule: allow
        port: "443"
        proto: tcp
        src: "0.0.0.0/0"

    - name: Enable UFW firewall
      community.general.ufw:
        state: enabled

  handlers:
    - name: Restart datadog-agent
      ansible.builtin.service:
        name: datadog-agent
        state: restarted
EOF
```

---

### ③ `Raven` 通知失敗（恒久対策）自己監視モニター：`capstone_work/monitors/raven_failed_notify_monitor.json`
* 第2コマの恒久対策として、`Raven` の通知失敗メトリクス `terra.raven.failed_notifications` をテナント別に Multi Alert（`by {tenant}`）監視し、1件以上失敗したら `Mesa` をバイパスして直接 `@platform-ops` / `#monitoring-alert` へ緊急通知するルールを定義します。

```bash
cat << 'EOF' > capstone_work/monitors/raven_failed_notify_monitor.json
{
  "name": "[Platform][prd][rvn] Raven 外部通知・チケット起票失敗検知 (tenant:{{tenant.name}})",
  "type": "query alert",
  "query": "max(last_5m):sum:terra.raven.failed_notifications{env:prd,sys_code:rvn} by {tenant} >= 1",
  "message": "{{#is_alert}}
🚨 [CRITICAL][prd][SELF-MONITOR] Raven (rvn) による外部チケット起票または架電API連携で失敗が発生しました！
・対象テナント: {{tenant.name}} (失敗件数: {{value}} 件)

■ 初動対応ステップ
1. raven_notifier.jsonl で相手先 Redmine / Backlog / Twilio の HTTP ステータス (401 APIキー期限切れ / 422 / 503) を確認する
2. Caldera core_db.incidents で notify_state='FAILED' の対象 incident_id を抽出し、認証復旧後に再起票を実施する
通知先: #monitoring-alert @platform-ops
{{/is_alert}}
{{#is_recovery}}
✅ [RESOLVED][prd] Raven 外部通知失敗が解消しました (tenant:{{tenant.name}}) #monitoring-alert
{{/is_recovery}}",
  "tags": [
    "tenant:platform",
    "system:raven",
    "sys_code:rvn",
    "env:prd",
    "managed_by:terraform"
  ],
  "options": {
    "thresholds": {
      "critical": 1
    },
    "notify_no_data": false
  }
}
EOF
```

---

## Step 3. 前編（コード3点セット）の静的セキュリティ＆設計検査を通す！

```bash
python3 05_playground/scripts/inspect_triage_and_inquiry.py   --mode capstone-code   --capstone-dir capstone_work
```

`✅ PASS: 総合演習・前編（Terraform / Ansible / 自己監視モニター）の実装がすべて基準をクリアしました！` と表示されたら、そのまま同じブランチ上で **最終コマ（第6コマ：Shodan 監査＆切り戻し基準付き本番リリース Runbook 作成）** へ進みましょう！
