# 第2コマ：Playbook の作成①（パッケージ管理・設定配布・Robin 定期ジョブ配備）（約35分）

Inventory が整ったので、いよいよ **Ansible Playbook（YAML）** を書きます！
第2コマでは、`Course 0 / Vol.1` で作成した毎分連携スクリプト **`Robin`（`rbn`：`flock` 多重起動防止＋Slack退避付きスクリプト）** と共通基本パッケージを、対象サーバ群へ安全に一括配布します。

初期スターターに書かれた「実行するたびに行が増殖する非冪等な `shell:` Playbook」を、宣言型モジュール（`apt` / `file` / `copy` / `cron`）を使った美しい Playbook へ改修しましょう！

---

## Step 1. 作業ブランチを切り、ダメな初期 Playbook の非冪等バグを確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c1vol2-playbook-robin

mkdir -p ansible_work/playbooks ansible_work/files
cp 05_playground/ansible/files/robin_sync.sh ansible_work/files/robin_sync.sh
cp 05_playground/ansible/playbooks/site_starter.yml ansible_work/playbooks/base_and_robin.yml
```

まずはコピーした直後の `base_and_robin.yml` を検査ツールと2回連続実行シミュレータにかけてみましょう！

```bash
python3 05_playground/scripts/simulate_ansible_run.py   --inventory ansible_work/inventories/dev.ini   --playbook ansible_work/playbooks/base_and_robin.yml   --check-idempotency
```

**`❌ FAIL [非冪等エラー]: 2回目の実行でも changed が発生しています！`** と怒られました！
`site_starter.yml` を見ると、`ansible.builtin.shell` で `apt-get install` や `echo "* * * * * ..." >> /etc/crontab` を直接叩いているため、何回流しても毎回 `changed` になり `/etc/crontab` が重複行だらけになってしまいます。

---

## Step 2. 宣言型モジュールで「全ホスト共通セットアップ ＋ `robin_nodes` 限定配備」Playbook を書く

VS Code で `ansible_work/playbooks/base_and_robin.yml` を開き、以下の **2つの Play（① `hosts: all` の共通基盤整備、② `hosts: robin_nodes` への `Robin` スクリプト＆cron配備）** で構成された冪等な Playbook に書き換えて保存しましょう！

```yaml
---
- name: "Play 1: Base packages and Terra standard directory setup on all hosts"
  hosts: all
  become: true
  tasks:
    - name: Install required operational packages via apt
      ansible.builtin.apt:
        name:
          - curl
          - jq
          - ca-certificates
          - util-linux
        state: present
        update_cache: true

    - name: Create Terra standard script directory
      ansible.builtin.file:
        path: "/opt/terra/bin"
        state: directory
        owner: root
        group: root
        mode: "0755"

- name: "Play 2: Deploy Robin per-minute sync script and cron job to robin_nodes"
  hosts: robin_nodes
  become: true
  tasks:
    - name: Copy hardened Robin sync script with executable permission
      ansible.builtin.copy:
        src: "../files/robin_sync.sh"
        dest: "/opt/terra/bin/robin_sync.sh"
        owner: root
        group: root
        mode: "0755"

    - name: Ensure Robin per-minute cron job is registered idempotently
      ansible.builtin.cron:
        name: "terra-robin-per-minute-sync"
        minute: "*"
        user: root
        job: "/opt/terra/bin/robin_sync.sh >> /var/log/robin_sync.log 2>&1"
        state: present
```

---

## Step 3. 2回連続実行（冪等性チェック）と静的リンター検査を通す！

もう一度 `--check-idempotency` 付きで実行してみましょう！

```bash
python3 05_playground/scripts/simulate_ansible_run.py   --inventory ansible_work/inventories/dev.ini   --playbook ansible_work/playbooks/base_and_robin.yml   --check-idempotency

python3 05_playground/scripts/inspect_ansible_playbook.py   --mode base-playbook   --playbook ansible_work/playbooks/base_and_robin.yml
```

* **1回目の実行（初回構築）**：全4ホストにパッケージとディレクトリが作られ、`robin_nodes`（`msa-dev-web01` と `str-dev-gce01` の2台だけ！）に `robin_sync.sh`（`0755`）と cron が登録されて `changed` が記録される。
* **2回目の実行（再適用確認）**：全ホスト **`changed=0, failed=0`（完全な冪等性！）** と判定され `✅ PASS`！

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add ansible_work/files/robin_sync.sh ansible_work/playbooks/base_and_robin.yml
git commit -m "Course 1 Vol.2 第2コマ：基本パッケージ整備と Robin 定期ジョブ配備の冪等 Playbook を作成"
git push -u origin feature/c1vol2-playbook-robin
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
