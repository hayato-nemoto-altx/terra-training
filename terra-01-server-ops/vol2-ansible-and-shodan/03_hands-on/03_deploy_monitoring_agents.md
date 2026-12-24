# 第3コマ：Playbook の作成②（Ubuntu ホスト群への Zabbix Agent ＆ Datadog Agent 一括導入）（約40分）

第3コマでは、GCE（`str-dev-gce01`）や EC2（`msa-dev-eap01` 等）想定の複数 Ubuntu ホストへ、**`zabbix-agent2`** と **`datadog-agent`（Sandbox 監視連携用）** の2大監視エージェントを一括インストールして設定ファイルを動的生成する Playbook を作成します！

ここでの実務ポイントは3つです。
1. **Jinja2 テンプレート（`.j2`）** を使い、Inventory に定義した各ホスト固有の変数（`inventory_hostname`, `tenant`, `system`, `sys_code`, `env`）をエージェント設定ファイルへ自動埋め込みする。
2. **`DD_API_KEY` を YAML に1文字も直書きせず**、`lookup('env', 'DD_API_KEY')` と `no_log: true` で安全に注入する。
3. **`notify` ＋ `handlers`** を使い、設定ファイルに変更があったときだけエージェントサービスを再起動させる。

---

## Step 1. 作業ブランチを切り、Jinja2 設定テンプレートを確認・配置する

```bash
git checkout main
git pull origin main
git checkout -b feature/c1vol2-deploy-agents

mkdir -p ansible_work/templates ansible_work/playbooks
cp 05_playground/ansible/templates/*.j2 ansible_work/templates/
```

コピーした2つのテンプレートを VS Code で開いて中身を確認しましょう。
* **`ansible_work/templates/zabbix_agent2.conf.j2`**：
  - `Server={{ zabbix_server_ip }}` により、**内部の Zabbix Server（`10.40.0.50`）以外からのパッシブ接続を拒否** しています。
  - `Hostname={{ inventory_hostname }}` により、`msa-dev-eap01` や `str-dev-gce01` のホスト名が自動設定されます。
* **`ansible_work/templates/datadog.yaml.j2`**：
  - `api_key: "{{ dd_api_key }}"` と `site: "{{ dd_site }}"` に加え、Terra 共通5タグ（`tenant:{{ tenant }}`, `system:{{ system }}`, `sys_code:{{ sys_code }}`, `env:{{ env }}`, `managed_by:ansible`）がすべてのホストメトリクス・ログに自動付与される設計になっています！（Course 2 で本物の Datadog Sandbox に繋ぐときもこの構成がそのまま活きます。）

---

## Step 2. 両監視エージェントを一括導入する `deploy_agents.yml` を作成する

`ansible_work/playbooks/deploy_agents.yml` を新規作成し、以下の内容を記述して保存します。

```yaml
---
- name: "Deploy and configure Zabbix Agent2 and Datadog Agent across Ubuntu hosts"
  hosts: all
  become: true
  vars:
    dd_api_key: "{{ lookup('env', 'DD_API_KEY') }}"
    dd_site: "{{ lookup('env', 'DD_SITE') | default('datadoghq.com', true) }}"

  tasks:
    - name: Install zabbix-agent2 and datadog-agent packages
      ansible.builtin.apt:
        name:
          - zabbix-agent2
          - datadog-agent
        state: present
        update_cache: true

    - name: Deploy Zabbix Agent2 configuration from Jinja2 template
      ansible.builtin.template:
        src: "../templates/zabbix_agent2.conf.j2"
        dest: "/etc/zabbix/zabbix_agent2.conf"
        owner: root
        group: zabbix
        mode: "0640"
      notify: Restart zabbix-agent2

    - name: Deploy Datadog Agent configuration with Terra 5 tags (secret protected)
      ansible.builtin.template:
        src: "../templates/datadog.yaml.j2"
        dest: "/etc/datadog-agent/datadog.yaml"
        owner: dd-agent
        group: dd-agent
        mode: "0640"
      no_log: true
      notify: Restart datadog-agent

    - name: Ensure Zabbix Agent2 service is enabled and running
      ansible.builtin.service:
        name: zabbix-agent2
        state: started
        enabled: true

    - name: Ensure Datadog Agent service is enabled and running
      ansible.builtin.service:
        name: datadog-agent
        state: started
        enabled: true

  handlers:
    - name: Restart zabbix-agent2
      ansible.builtin.service:
        name: zabbix-agent2
        state: restarted

    - name: Restart datadog-agent
      ansible.builtin.service:
        name: datadog-agent
        state: restarted
```

---

## Step 3. `.env` から環境変数を読み込んでテンプレート展開・Handler 発火・冪等性を検証する！

`.env` をロードした状態で Playbook シミュレータを実行し、GCE 想定ホスト（`str-dev-gce01`）を含む全4台にどんな設定ファイルが生成されるか、そして2回目に Handler（不要な再起動）が発火しないかを確認します！

```bash
set -a && source .env && set +a

python3 05_playground/scripts/simulate_ansible_run.py   --inventory ansible_work/inventories/dev.ini   --playbook ansible_work/playbooks/deploy_agents.yml   --check-idempotency

# GCE想定ホスト str-dev-gce01 用にレンダリングされた設定を確認（tmp_out/ 配下に出力されます）
cat tmp_out/ansible_sim/str-dev-gce01/etc/zabbix/zabbix_agent2.conf
```
（※`datadog.yaml` 側は `no_log: true` 指定が効いて実行ログ上に API キーが露出せず、タグ `sys_code:str` 等が正確に展開されています！）

続けて静的セキュリティリンターを実行します。
```bash
python3 05_playground/scripts/inspect_ansible_playbook.py   --mode agents   --playbook ansible_work/playbooks/deploy_agents.yml
```

---

## Step 4. コミット＆プッシュして PR セルフマージする

`git status` で `.env` や `tmp_out/` が追跡対象に含まれていないことを確認してからコミットします。

```bash
git status
git add ansible_work/templates/*.j2 ansible_work/playbooks/deploy_agents.yml
git commit -m "Course 1 Vol.2 第3コマ：Zabbix Agent2 と Datadog Agent 一括導入 Playbook を実装"
git push -u origin feature/c1vol2-deploy-agents
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
