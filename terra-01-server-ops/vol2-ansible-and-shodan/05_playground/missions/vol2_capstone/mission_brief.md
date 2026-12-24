# Course 1 / Vol.2 総仕上げ演習：MSP顧客 MeridianTravel 向け Falcon GCE 構築 Playbook と公開ポートゼロ監査

## ミッション背景
社外MSP契約顧客 **`MeridianTravel`（テナント：`meridiantravel` / 3文字コード：`mrd`）** 向けに、Google Cloud 上の Ubuntu インスタンス **`flc-prd-gce01`**（システム：`falcon` / コード：`flc` / グローバルIP：`198.51.100.80`）を新規構築して本番リリースします。

クラウドVM初期起動直後は SSH（`22/tcp`）等が外部に開いた危険な状態になっています。**Ansible Inventory と冪等な一括構築・FW遮断 Playbook** を作成し、リリース前の **Shodan 公開ポートゼロ監査レポート** とあわせて Pull Request を完結させてください。

---

## 作成する3つの成果物と必須仕様

### 成果物①：本番用 Ansible Inventory
- **ファイルパス**：`ansible_work/inventories/mrd_prd.ini`
- **必須仕様**：
  - グループ `[falcon_gce]` にホスト **`flc-prd-gce01`** を登録すること。
  - ホスト変数または `[all:vars]` の合算で以下が解決されること：
    - `ansible_host=10.50.10.11`
    - `public_ip=198.51.100.80`
    - `tenant=meridiantravel`
    - `system=falcon`
    - `sys_code=flc`
    - `env=prd`
    - `zabbix_server_ip=10.40.0.50`

### 成果物②：一括構築＆ファイアウォール堅牢化 Playbook
- **ファイルパス**：`ansible_work/playbooks/provision_mrd_falcon.yml`
- **必須仕様**：
  1. `hosts: falcon_gce`, `become: true` とし、`shell:` / `command:` モジュールを一切使わず **2回連続実行時に `changed=0`（完全冪等）** になること。
  2. `ansible.builtin.apt` で `zabbix-agent2` と `datadog-agent`（および `curl`）を導入すること。
  3. `ansible.builtin.template` で `../templates/zabbix_agent2.conf.j2` と `../templates/datadog.yaml.j2` を展開し、`DD_API_KEY` は `lookup('env', 'DD_API_KEY')` から取得（平文直書き禁止・タスクに `no_log: true` 付与）、設定変更時のみ `handlers` で両エージェントを再起動させること。
  4. `/opt/terra/bin` ディレクトリを作成し、`../files/robin_sync.sh`（`mode: "0755"`）の配置と `ansible.builtin.cron` による毎分ジョブ登録を行うこと。
  5. `community.general.ufw` で `default: deny`（incoming）を設定し、以下の最小権限ルールを適用して `state: enabled` にすること：
     - `22/tcp`（SSH）：踏み台 `203.0.113.10/32` からのみ `allow`
     - `10050/tcp`（Zabbix Agent）：内部網 `10.40.0.0/16` からのみ `allow`
     - `443/tcp`（HTTPS Webhook受口）：`0.0.0.0/0` から `allow`

### 成果物③：本番構築・外部露出ゼロ監査レポート
- **ファイルパス**：`reports/vol2_capstone_report.md`（`report_template.md` をコピーして記入）
- **必須仕様**：対象IP `198.51.100.80` に対する Shodan 確認クエリ（`ip:198.51.100.80` 等）を明記し、テンプレート内の `TODO:` をすべて自分の言葉で埋めること。
