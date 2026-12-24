# 第1コマ：デプロイ拠点から複数 Ubuntu ホストへの接続確認と Inventory 作成（約30分）

いよいよ Course 1 / Vol.2 の実践スタートです！
第1コマでは、デプロイ拠点から複数の Ubuntu サーバ（`Mesa` 取込AP・管理Web・`Caldera` DB・次世代基盤 `Strata` の GCE インスタンス）を一括管理するための台帳である **Ansible Inventory（`dev.ini` と `stg.ini`）** を Terra 命名マスター規約に沿って整備し、アドホック接続確認（`ping` モジュール）を実行します。

---

## Step 1. 作業ブランチを切り、不完全なスターター Inventory を確認する

`vol2-ansible-and-shodan` 直下にいることを確認してブランチを作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/c1vol2-ansible-inventory

mkdir -p ansible_work/inventories
cp 05_playground/ansible/inventories/dev.ini ansible_work/inventories/dev.ini
```

まずはコピーした直後の `dev.ini` に対して検査スクリプトを実行してみましょう！

```bash
python3 05_playground/scripts/inspect_ansible_playbook.py   --mode inventory   --inventory ansible_work/inventories/dev.ini
```

指摘が出ました！初期の `dev.ini` には `msa-dev-eap01` の1台しか書かれておらず、役割グループも Terra 必須変数（`tenant`, `system`, `sys_code`, `env`）も不足しています。

---

## Step 2. 役割別グループと Terra 共通タグ変数を備えた `dev.ini` と `stg.ini` を作成する

VS Code で `ansible_work/inventories/dev.ini` を開き、以下の4グループ・4ホスト構成に書き換えて保存しましょう。

```ini
; Terra 開発環境 (dev) Ansible Inventory
[mesa_eap]
msa-dev-eap01 ansible_host=10.40.10.11 tenant=platform system=mesa sys_code=msa

[mesa_web]
msa-dev-web01 ansible_host=10.40.10.21 tenant=platform system=mesa sys_code=msa

[caldera_db]
cld-dev-db01 ansible_host=10.40.11.11 tenant=platform system=caldera sys_code=cld

[strata_gce]
str-dev-gce01 ansible_host=10.40.20.11 tenant=platform system=strata sys_code=str

[robin_nodes:children]
mesa_web
strata_gce

[all:vars]
env=dev
ansible_user=ubuntu
zabbix_server_ip=10.40.0.50
```

### ここでの設計ポイント
* **`[robin_nodes:children]`（子グループ束ね機能）**：全体構成図の通り、毎分連携スクリプト `Robin` は **`Mesa` 管理Web（`mesa_web`）と `Strata` GCE（`strata_gce`）の両方** で稼働します。`:children` で束ねておくことで、第2コマで「`hosts: robin_nodes` だけに `Robin` を配る」という指定が一発で書けます！
* **`[all:vars]`**：環境共通の `env=dev` や内部 Zabbix Server のプライベートIP（`10.40.0.50`）を一元定義しています。

続けて、第4・5コマのセキュリティ監査でも対象になる検証環境用の **`ansible_work/inventories/stg.ini`** も作成しましょう！

```bash
cat << 'EOF' > ansible_work/inventories/stg.ini
; Terra 検証環境 (stg) Ansible Inventory
[mesa_eap]
msa-stg-eap01 ansible_host=10.40.110.11 tenant=platform system=mesa sys_code=msa

[mesa_web]
msa-stg-web01 ansible_host=10.40.110.21 tenant=platform system=mesa sys_code=msa

[caldera_db]
cld-stg-db01 ansible_host=10.40.111.11 public_ip=198.51.100.55 tenant=platform system=caldera sys_code=cld

[strata_gce]
str-stg-gce01 ansible_host=10.40.120.11 public_ip=198.51.100.42 tenant=platform system=strata sys_code=str

[robin_nodes:children]
mesa_web
strata_gce

[all:vars]
env=stg
ansible_user=ubuntu
zabbix_server_ip=10.40.0.50
EOF
```

---

## Step 3. 全ホストへのアドホック `ping` 疎通確認と Inventory 検査を実行する！

作成した2つの Inventory に対して、全ホストの変数解決と `ping` モジュール応答（`"ping": "pong"`）を確認します。

```bash
# アドホック ping 接続＆グループ展開シミュレーション
python3 05_playground/scripts/simulate_ansible_run.py   --inventory ansible_work/inventories/dev.ini   --adhoc ping   --target all

# (--target robin_nodes を指定すると web01 と gce01 の2台だけに絞られることも確認！)
python3 05_playground/scripts/simulate_ansible_run.py   --inventory ansible_work/inventories/dev.ini   --adhoc ping   --target robin_nodes
```
> *(※Docker 環境で実コンテナを起動して本物の `ansible` CLI を試したい方は、`docker compose -f 05_playground/docker-compose.yml up -d` 後にコンテナ内から `ansible all -i ... -m ping` を実行することもできます。)*

最後に両方の Inventory を自動検査スクリプトにかけます。

```bash
python3 05_playground/scripts/inspect_ansible_playbook.py   --mode inventory   --inventory ansible_work/inventories/dev.ini

python3 05_playground/scripts/inspect_ansible_playbook.py   --mode inventory   --inventory ansible_work/inventories/stg.ini
```

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add ansible_work/inventories/dev.ini ansible_work/inventories/stg.ini
git commit -m "Course 1 Vol.2 第1コマ：dev/stg 環境の役割別 Ansible Inventory を作成"
git push -u origin feature/c1vol2-ansible-inventory
```
GitHub で PR の `Files changed` を確認してセルフマージし、`git checkout main && git pull origin main` で同期します。
