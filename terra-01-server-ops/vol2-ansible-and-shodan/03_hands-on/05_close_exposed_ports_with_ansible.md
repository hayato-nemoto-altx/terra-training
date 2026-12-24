# 第5コマ：管理ポート（22/3306/10050）公開ミスの検知とファイアウォール遮断 Playbook 適用（約40分）

第4コマの Shodan 監査で、`str-stg-gce01`（`22/tcp`, `10050/tcp` 露出）と `cld-stg-db01`（`3306/tcp` 露出）の重大な設定ミスが見つかりました。
ここで慌てて各サーバへ個別 SSH ログインして手でコマンドを打つと、再構築時にまた元に戻ってしまいます。**セキュリティ是正こそ Ansible Playbook でコード化して一括適用する** のが基盤技術チームの流儀です！

第5コマでは、Ubuntu 標準ファイアウォール（UFW）を制御する `community.general.ufw` モジュールで最小権限ルールを実装して適用し、再スキャンで **「インターネット（`0.0.0.0/0`）に露出した管理ポート `0件`」** を達成します！

---

## Step 1. 作業ブランチを切り、事故原因だった甘い FW Playbook を確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c1vol2-close-exposed-ports

mkdir -p ansible_work/playbooks
cp 05_playground/ansible/playbooks/firewall_insecure_starter.yml ansible_work/playbooks/harden_firewall.yml
```

VS Code で `ansible_work/playbooks/harden_firewall.yml` を開いてみてください。
`src: "0.0.0.0/0"` で `22`・`10050`・`3306` を全許可（`rule: allow`）してしまっている危険極まりないタスクが書かれています。試しにリンターにかけると即座にセキュリティ違反としてブロックされます。

```bash
python3 05_playground/scripts/inspect_ansible_playbook.py   --mode firewall   --playbook ansible_work/playbooks/harden_firewall.yml
```

---

## Step 2. 最小権限（Least Privilege）のファイアウォール遮断 Playbook へ書き換える

`ansible_work/playbooks/harden_firewall.yml` を以下の最小権限ポリシーに書き換えて保存しましょう。

* **全ホスト共通（`hosts: all`）**：
  1. デフォルト着信ポリシーを **`deny`（原則すべて遮断）** に設定する。
  2. SSH（`22/tcp`）は踏み台・拠点グローバルIP **`203.0.113.10/32` からのみ許可** する。
  3. Zabbix Agent（`10050/tcp`）は内部監視ネットワーク **`10.40.0.0/16` からのみ許可** する。
  4. UFW を有効化（`state: enabled`）する。
* **Web / GCE フロント群（`hosts: robin_nodes`）**：HTTPS（`443/tcp`）のみ外部（`0.0.0.0/0`）からの着信を許可する。
* **DB クラスタ（`hosts: caldera_db`）**：MySQL（`3306/tcp`）は内部 AP サブネット **`10.40.0.0/16` からのみ許可** する（外部からは一切到達不能にする）。

```yaml
---
- name: "Play 1: Enforce default-deny and restrict management ports (22, 10050) on all hosts"
  hosts: all
  become: true
  tasks:
    - name: Set UFW default incoming policy to deny
      community.general.ufw:
        direction: incoming
        default: deny

    - name: Allow SSH (22/tcp) ONLY from Terra bastion global IP
      community.general.ufw:
        rule: allow
        port: "22"
        proto: tcp
        src: "203.0.113.10/32"

    - name: Allow Zabbix Agent2 (10050/tcp) ONLY from internal monitoring VPC
      community.general.ufw:
        rule: allow
        port: "10050"
        proto: tcp
        src: "10.40.0.0/16"

- name: "Play 2: Allow HTTPS (443/tcp) on public-facing web/gateway nodes"
  hosts: robin_nodes
  become: true
  tasks:
    - name: Allow HTTPS (443/tcp) from internet
      community.general.ufw:
        rule: allow
        port: "443"
        proto: tcp
        src: "0.0.0.0/0"

- name: "Play 3: Restrict MySQL (3306/tcp) strictly to internal VPC on Caldera DB"
  hosts: caldera_db
  become: true
  tasks:
    - name: Allow MySQL (3306/tcp) ONLY from internal application subnets
      community.general.ufw:
        rule: allow
        port: "3306"
        proto: tcp
        src: "10.40.0.0/16"

- name: "Play 4: Enable UFW firewall across all hosts"
  hosts: all
  become: true
  tasks:
    - name: Ensure UFW is enabled
      community.general.ufw:
        state: enabled
```

---

## Step 3. `stg` 環境へ Playbook を適用し、Shodan 再監査で「公開管理ポート 0件」を確認する！

まず静的セキュリティリンターを通し、続けて `stg.ini` に対して Playbook を適用（ファイアウォール状態ファイルを生成）します。

```bash
python3 05_playground/scripts/inspect_ansible_playbook.py   --mode firewall   --playbook ansible_work/playbooks/harden_firewall.yml

python3 05_playground/scripts/simulate_ansible_run.py   --inventory ansible_work/inventories/stg.ini   --playbook ansible_work/playbooks/harden_firewall.yml   --check-idempotency   --export-fw-state tmp_out/stg_fw_applied.json
```

さあ、ファイアウォール適用後の状態で、もう一度 Shodan・外部ポート露出監査ツールを `--post-remediation` モードで走らせてみましょう！

```bash
python3 05_playground/scripts/check_shodan_and_ports.py   --ip-list 05_playground/sample_data/public_ip_inventory.json   --fw-state tmp_out/stg_fw_applied.json   --post-remediation
```

* `str-stg-gce01`（`198.51.100.42`）：`22` と `10050` が外部から完全に消え、`[443]` のみに！
* `cld-stg-db01`（`198.51.100.55`）：`3306` が外部から完全に遮断され、外部公開ポート `[]`（ゼロ）に！
* **`✅ PASS: 全保有グローバルIPにおいてインターネットへ露出した管理ポートは 0件 です！`**

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add ansible_work/playbooks/harden_firewall.yml
git commit -m "Course 1 Vol.2 第5コマ：管理ポート(22/3306/10050)の外部露出を遮断する UFW Playbook を実装"
git push -u origin feature/c1vol2-close-exposed-ports
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
