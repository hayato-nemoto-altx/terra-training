# Course 5 / Vol.2 最終総合演習（第5コマ・第6コマ連続）：TerraPay 本番リレー構築・自己監視強化・Shodan監査付きリリース完遂

## ミッション概要
全6コース（Course 0〜Course 5）の総決算として、新規本番インフラの Terraform 定義・Ansible エージェント配備＆UFW管理ポート遮断・`Raven` 通知失敗を5分以内に捉える自己監視モニター・そして Shodan 外部露出確認と定量的切り戻し基準を備えた本番リリース手順書（Runbook）を一括で作成し、Pull Request をセルフマージして全カリキュラムを完走してください。

---

## 提出成果物一覧（第5コマ＋第6コマ）

1. **`capstone_work/terraform/flc_pay_infra.tf`**
   - `aws_security_group "flc_pay_sg"`：外部（信頼済み CIDR）着信は `443/tcp` のみ。`0.0.0.0/0` への管理ポート（`22`/`3306`/`10050`）開放ゼロ。
   - `aws_sqs_queue "gale_tenant_tpy_dlq"` ＆ `"gale_tenant_tpy"`：`visibility_timeout_seconds = 180`、`redrive_policy` 付き。
   - Terra 必須5共通タグ（`tenant = "terrapay"`, `system = "falcon"`, `sys_code = "flc"`, `env = "prd"`, `managed_by = "terraform"`）。
2. **`capstone_work/ansible/harden_flc_pay.yml`**
   - `shell:` / `command:` 不使用の冪等 Playbook。`zabbix-agent2` / `datadog-agent` 導入、`lookup('env', 'DD_API_KEY')` ＋ `no_log: true`、`handlers` 定義。
   - `community.general.ufw` で `default: deny`、`22/tcp` は `203.0.113.10/32` 限定、`10050/tcp` は `10.10.0.0/16` 限定、`443/tcp` のみ `0.0.0.0/0` 許可、`state: enabled`。
3. **`capstone_work/monitors/raven_failed_notify_monitor.json`**
   - `terra.raven.failed_notifications` を `by {tenant}` で監視し、`>= 1` で `#monitoring-alert` / `@platform-ops` へ直接発報する定義（Terra 必須5共通タグ付き）。
4. **`reports/final_capstone_release_runbook.md`**
   - `release_runbook_template.md` の全5章を完成させ、`203.0.113.88` に対する **Shodan / InternetDB 公開ポート露出ゼロ確認**・**`0 to destroy` 事前確認**・**定量数値入りの切り戻し基準と `git revert` 手順** を明記すること。
