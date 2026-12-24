# Vol.1 の環境準備（Docker Compose またはローカル模擬デーモンの準備）

このページでは、Course 1 / Vol.1 の作業ディレクトリ移動と環境変数ファイル（`.env`）の準備を行います。

---

## Step 1. 作業ディレクトリを `vol1-zabbix-monitoring` へ移動する

リポジトリ（例：`my-terra-01-server-ops`）のルートから、Vol.1 のフォルダへ移動します。

```bash
cd vol1-zabbix-monitoring
pwd
```
末尾が `/vol1-zabbix-monitoring` になっていればOKです！

---

## Step 2. Webhook 署名シークレット用の `.env` ファイルを準備する

第4コマ以降で Zabbix アクションスクリプトから `Mesa` 取込APIへアラートを送る際、境界検問 `Canyon` 用の共有シークレットと API トークンを `.env` から読み込みます。

```bash
cp 05_playground/.env.example .env
git status
```

**重要確認**：`git status` を実行したとき、コピーした **`.env` が追跡対象（Untracked files）に表示されないこと** を確認してください（`.gitignore` によって自動的に保護されています）。

---

## Step 3. 実行モードの確認（Docker モード ／ ローカル Python モード）

ご自身のPC環境に合わせて、第1コマで以下のどちらかを使って進めます（どちらを選んでも全6コマの提出ファイルと自動採点スクリプトは完全に共通です！）。

* **🐳 パターンA：Docker が使える方**
  ```bash
  docker --version
  docker compose version
  ```
  `05_playground/docker-compose.yml` を使い、公式の Zabbix 7.0 LTS コンテナ一式（Server / Web / MySQL / Agent2 × 3台）と `mock-mesa-receiver` コンテナを立ち上げます。

* **💻 パターンB：社内PC制限等で Docker が使えない方**
  ```bash
  python3 --version
  ```
  Python 3（3.9以上）があれば準備完了です！同梱の `05_playground/scripts/mock_mesa_receiver.py --with-mock-zabbix-api --daemon` が、Zabbix 7.0 互換 JSON-RPC API（`localhost:18080`）と `Mesa` 取込API（`localhost:18081`）をローカルで完全エミュレートします。

準備ができたら、`[03_hands-on/01_zabbix_server_setup.md](../03_hands-on/01_zabbix_server_setup.md)` を開いて第1コマへ進みましょう！
