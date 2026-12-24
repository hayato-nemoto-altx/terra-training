# 座学①：Ansible とは？エージェントレス構成管理と冪等性（Idempotency）の原則

## 1. Terraform と Ansible の役割分担

`Course 0 / Vol.3` で学んだ **Terraform** と、今回学ぶ **Ansible** はどちらも IaC（Infrastructure as Code）ツールですが、得意分野が明確に分かれています。

* **Terraform（クラウドの「ハコと配線」を作る）**：VPC、サブネット、セキュリティグループ、GCE / EC2 インスタンス、RDS / Cloud SQL などのクラウドリソース自体を作成・破棄します。
* **Ansible（起動した Linux サーバの「中身」を整える）**：立ち上がった Ubuntu サーバの中にパッケージをインストールし、設定ファイル（`datadog.yaml` や `zabbix_agent2.conf`）を配置し、`Robin` の cron ジョブを登録し、サービスを再起動します。

---

## 2. Ansible の最大の特徴：エージェントレス（SSH だけで動く）

Chef や Puppet などの従来型構成管理ツールは、操作対象のサーバ全台に専用常駐ソフトを事前に入れる必要がありました。
一方 **Ansible は「エージェントレス」** です。管理対象サーバ側に通常の **SSH と Python 3** さえ入っていれば、手元のデプロイ拠点（Control Node）から SSH 越しにモジュールを送り込んで実行できます。

```text
[デプロイ拠点 (Control Node)]
  ├── inventories/dev.ini   ("どのサーバ群に対して？")
  └── playbooks/site.yml    ("どんな状態にするか？")
         │
         │ SSH 並列接続 (専用エージェント事前導入不要！)
         ├──▶ [msa-dev-eap01] (Ubuntu)
         ├──▶ [msa-dev-web01] (Ubuntu)
         └──▶ [str-dev-gce01] (Ubuntu GCE)
```

---

## 3. Ansible Playbook 最大の鉄則：「冪等性（Idempotency）」を守る

Ansible のタスク実行結果には、主に3つの色（ステータス）が表示されます。
* **`ok`（緑）**：すでに宣言通りの状態になっていたため、何も変更しなかった。
* **`changed`（黄）**：理想の状態と差分があったため、設定変更やインストールを実行した。
* **`failed`（赤）**：エラーが発生して停止した。

### やってはいけないアンチパターン：`shell:` / `command:` モジュールの乱用
初心者が一番やりがちな失敗が、シェルスクリプト感覚で以下のように書いてしまうことです。
```yaml
# ❌ ダメな例：実行するたびに crontab に同じ行が2行、3行と増殖してしまう！
- name: Add robin cron job (BAD)
  ansible.builtin.shell: 'echo "* * * * * /opt/terra/bin/robin_sync.sh" >> /etc/crontab'
```
これでは10回 Playbook を流すと毎分10回 `Robin` が起動する障害になります。

### 正しい書き方：専用モジュール（`ansible.builtin.cron` 等）で「状態」を宣言する
```yaml
# ✅ 良い例：1回目は changed=1 で登録され、2回目以降は ok (changed=0) になる！
- name: Ensure robin per-minute cron job exists
  ansible.builtin.cron:
    name: "terra-robin-status-sync"
    minute: "*"
    user: "root"
    job: "/opt/terra/bin/robin_sync.sh >/var/log/robin_sync.log 2>&1"
    state: present
```
**「Playbook を2回連続で実行したとき、2回目の結果が必ず `changed=0, failed=0` になること」**——これが現場で Playbook を本番投入する前の必須テスト基準です！
