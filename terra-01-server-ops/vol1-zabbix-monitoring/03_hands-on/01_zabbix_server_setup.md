# 第1コマ：Dockerによる Zabbix Server / Web / DB 構築と初期セットアップ（約30分）

いよいよ Course 1 の実践ハンズオン開始です！
第1コマでは、`05_playground/docker-compose.yml` の Zabbix 7.0 LTS マルチコンテナ構成を読み解き、Zabbix Server / Web / DB と統合監視基盤 **`Mesa` 模擬受口（`mock-mesa-receiver`）** を起動して初期疎通確認を行い、監視クラスタの構成インベントリ定義を GitHub PR で登録します。

---

## Step 1. 作業ブランチを切り、`docker-compose.yml` の全体構成を確認する

`vol1-zabbix-monitoring` 直下にいることを確認してブランチを作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/c1vol1-zabbix-setup
```

VS Code で `05_playground/docker-compose.yml` を開き、定義されているサービスとポートの対応を確認しましょう。

| サービス名 | 役割 | ポート設計（ホスト公開 ➔ 内部） |
| :--- | :--- | :--- |
| **`zabbix-mysql`** | Zabbix 設定・履歴保存用 MySQL 8.0 | 内部専用 `3306`（※外部へは非公開！） |
| **`zabbix-server`** | 監視収集・トリガー判定・アクション実行エンジン | `127.0.0.1:10051` ➔ `10051` |
| **`zabbix-web`** | Web 管理画面 ＆ JSON-RPC API（`/api_jsonrpc.php`） | `127.0.0.1:18080` ➔ `8080` |
| **`mock-mesa-receiver`** | `Canyon` 署名検問付き `Mesa` 取込API受口 | `127.0.0.1:18081` ➔ `8081` |
| **`msa-dev-eap01` / `eng01` / `cld-dev-db01`** | 監視対象の `Mesa`・`Caldera` 開発環境 Agent2 ホスト群 | 内部ネットワーク経由 `10050` |

注目してほしいセキュリティ設計が2つあります。
1. `zabbix-mysql` には `ports:` を一切付けず、コンテナ内部ネットワークからしか到達できないようにしています。
2. 公開ポートも `0.0.0.0:18080` ではなく **`127.0.0.1:18080`（ローカルループバック限定）** にバインドし、外部ネットワークへ管理画面や `10050/tcp` が露出しない設計にしています（次巻の Shodan 監査の伏線です！）。

---

## Step 2. Zabbix ＆ Mesa 検証基盤を起動して API 疎通を確かめる

### 🐳 パターンA：Docker が使える環境の方
```bash
set -a && source .env && set +a
docker compose -f 05_playground/docker-compose.yml up -d
docker compose -f 05_playground/docker-compose.yml ps
```
初回起動時は DB 初期化のため約45〜60秒待ってから次の Step 3 を実行してください（ブラウザで `http://localhost:18080` を開くと Zabbix ログイン画面が表示され、初期アカウント `Admin` / `zabbix` でログインできます）。

### 💻 パターンB：Docker が使えない環境の方（Python ローカル模擬デーモン）
Zabbix 7.0 互換 JSON-RPC API（`18080`）と `Mesa` 取込API（`18081`）を同時にバックグラウンド起動します。
```bash
set -a && source .env && set +a
python3 05_playground/scripts/mock_mesa_receiver.py --with-mock-zabbix-api --daemon
```

---

## Step 3. Zabbix JSON-RPC バージョン確認と `Mesa` 受口ヘルスチェックを実行する

ターミナルから2つのエンドポイントが正常に応答するか確認しましょう！

```bash
# 1. Zabbix JSON-RPC 2.0 API (apiinfo.version) の疎通確認
curl -s -X POST http://localhost:18080/api_jsonrpc.php   -H "Content-Type: application/json-rpc"   -d '{"jsonrpc":"2.0","method":"apiinfo.version","params":{},"id":1}' | python3 -m json.tool

# 2. Mesa 取込API受口 (/health) の疎通確認
curl -s http://localhost:18081/health | python3 -m json.tool
```
Zabbix API から `"result": "7.0..."` が返り、`Mesa` 受口から `"status": "ok"` が返ってくれば監視基盤の立ち上げ成功です！

---

## Step 4. 監視クラスタ構成台帳を作成して自動検査＆PRセルフマージする

確認した Zabbix 監視クラスタのエンドポイント・ポートセキュリティ方針を `configs/zabbix_cluster_inventory.json` として記録します。

```bash
mkdir -p configs
cat << 'EOF' > configs/zabbix_cluster_inventory.json
{
  "cluster_name": "terra-dev-zabbix-core",
  "zabbix_lts_major": "7.0",
  "api_endpoint": "http://localhost:18080/api_jsonrpc.php",
  "mesa_ingest_endpoint": "http://localhost:18081/ingest",
  "ports_policy": {
    "zabbix_server_trapper_tcp": 10051,
    "zabbix_agent_passive_tcp": 10050,
    "expose_db_port_to_host": false,
    "bind_address": "127.0.0.1"
  },
  "tags": {
    "tenant": "platform",
    "system": "mesa",
    "sys_code": "msa",
    "env": "dev",
    "managed_by": "docker_compose"
  }
}
EOF

python3 05_playground/scripts/inspect_zabbix_config.py   --mode cluster   --file configs/zabbix_cluster_inventory.json
```

`✅ PASS` が表示されたら、`git status` で `.env` や `tmp_out/` が混入していないことを確認し、コミット＆PRセルフマージを行います。

```bash
git status
git add configs/zabbix_cluster_inventory.json
git commit -m "Course 1 Vol.1 第1コマ：Zabbix 7.0 監視クラスタ構築と構成インベントリ定義を追加"
git push -u origin feature/c1vol1-zabbix-setup
```
（※GitHub で `Files changed` を確認してマージ後、`git checkout main && git pull origin main` で同期します。起動した環境は第4・5コマでも使うためそのまま、または一旦停止しても構いません。）
