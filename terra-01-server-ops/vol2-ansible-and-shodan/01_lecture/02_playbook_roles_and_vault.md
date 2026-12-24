# 座学②：Inventory による環境分離・Playbook / Template / Handler 構文・シークレット保護

## 1. Inventory（インベントリ）によるグループ分けとホスト変数

Ansible では「どのサーバに実行するか」を **Inventory ファイル（INI 形式または YAML 形式）** に記述します。
Terra エコシステムでは、環境ごと（`inventories/dev.ini`, `inventories/prd.ini`）にファイルを分け、役割別グループと **Terra 共通タグ用のホスト変数** を持たせます。

```ini
[mesa_eap]
msa-dev-eap01 ansible_host=10.40.10.11 tenant=platform system=mesa sys_code=msa

[strata_gce]
str-dev-gce01 ansible_host=10.40.20.11 tenant=platform system=strata sys_code=str

[all:vars]
env=dev
zabbix_server_ip=10.40.0.50
```
このように書いておくと、`hosts: all` で全サーバ共通の監視エージェントを入れつつ、`hosts: strata_gce` だけに GCE 専用の連携スクリプトを配る、といった出し分けが自在にできます。

---

## 2. Jinja2 テンプレート（`.j2`）と Handler（変更時のみ再起動）の黄金コンビ

監視エージェント（Datadog Agent の `/etc/datadog-agent/datadog.yaml` や Zabbix Agent2 の `/etc/zabbix/zabbix_agent2.conf`）は、サーバごとに `hostname` や `sys_code` タグが少しずつ異なります。

そこで **`ansible.builtin.template` モジュール** と **`handlers`（ハンドラ）** を組み合わせます。

```yaml
  tasks:
    - name: Render Datadog Agent configuration
      ansible.builtin.template:
        src: ../templates/datadog.yaml.j2
        dest: /etc/datadog-agent/datadog.yaml
        owner: dd-agent
        mode: "0640"
      notify: Restart datadog-agent   # ★設定ファイルに差分(changed)が出たときだけ通知！

  handlers:
    - name: Restart datadog-agent
      ansible.builtin.service:
        name: datadog-agent
        state: restarted
```
ただの `tasks` の末尾に `state: restarted` を書くと、何も設定が変わっていないのに Playbook を流すたび全本番サーバのエージェントが不要に再起動してしまいます。**`notify` ＋ `handlers` を使えば、設定ファイルが書き換わったサーバだけで1回だけ再起動が走る** ため非常に安全です。

---

## 3. Datadog API キー等のシークレット保護（直書き厳禁と Ansible Vault / 環境変数）

Playbook（`.yml`）や Inventory（`.ini`）の中に、生の `DD_API_KEY` や SSH パスワードを直書きして Git コミットするのは厳禁です。現場では以下の2つの方法で保護します。

1. **実行時の環境変数参照（CI/CD やローカル検証で手軽かつ安全）**
   - `.gitignore` で除外された手元の `.env` を読み込み、テンプレートや変数内で `{{ lookup('env', 'DD_API_KEY') }}` として注入します。さらに秘密情報を扱うタスクには **`no_log: true`** を付けることで、実行ログ画面へのキー出力も防げます。
2. **Ansible Vault（暗号化ファイル管理）**
   - `ansible-vault encrypt group_vars/prd/vault.yml` コマンドを使うと、AES256 で暗号化された状態のまま安全に Git 管理でき、実行時に `--ask-vault-pass`（またはパスワードファイル）で復号して適用できます。
