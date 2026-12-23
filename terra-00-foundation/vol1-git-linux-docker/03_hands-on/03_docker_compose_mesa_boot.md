# 第3コマ：Docker Composeによるミニチュア Mesa 起動とコンテナ間アラート疎通確認（約35分）

第3コマでは、統合監視プラットフォーム **`Mesa`（`msa`）** と2層データベース **`Caldera`（`cld`）**、および外部通知先（Datadog / Slack 模擬受口）の3コンテナ構成を **Docker Compose** で立ち上げ、`TerraMart` の決済サービス `Bison` から飛んできたアラートJSONがコンテナ間ネットワークを通って2層DBへ格納される動きを体験します！

---

## Step 1. `docker-compose.yml` の3コンテナ構成を読み解く

まずは VS Code で `05_playground/docker-compose.yml` を開いて確認しましょう。

| サービス名（内部DNS名） | 役割（Terra 構成要素） | ホスト公開ポート ➔ 内部ポート |
| :--- | :--- | :--- |
| **`msa-dev-eap01`** | `Mesa` 取込AP（アラート受付・正規化） | `localhost:18081` ➔ `8081` |
| **`cld-dev-db01`** | `Caldera` 2層DB模擬サービス（`event_db` / `core_db`） | `localhost:18082` ➔ `8082` |
| **`mock-external-sink`** | Datadog Custom Events ＆ Slack Webhook 模擬受口 | `localhost:18083` ➔ `8083` |

注目ポイントは、`msa-dev-eap01` の環境変数に **`CALDERA_DB_URL=http://cld-dev-db01:8082`** が設定されている点です。座学③で学んだ通り、コンテナ同士は `localhost` ではなく **サービス名（`cld-dev-db01`）** で通信します。

---

## Step 2. ミニチュア Mesa 基盤を起動する

### 🐳 Docker が使える環境の方
`vol1-git-linux-docker` 直下のターミナルで以下を実行します。

```bash
docker compose -f 05_playground/docker-compose.yml up -d
docker compose -f 05_playground/docker-compose.yml ps
```
3つのコンテナすべてが `Up`（稼働中）になっていれば起動成功です！

### 💻 Docker が使えない環境の方（Python ローカルマルチポート起動モード）
Dockerなしでも同じ3サービスを `localhost:18081〜18083` でバックグラウンド起動できるモードを用意しています。
```bash
python3 05_playground/mini_mesa/mesa_stack_app.py --role local-all --daemon
```

---

## Step 3. ヘルスチェックとアラートJSONの投入テストを行う

まずは自分のターミナルから、取込AP（`18081`）のヘルスチェックAPIを叩いてみましょう。

```bash
curl -s http://localhost:18081/health | python3 -m json.tool
```
`"status": "ok"` とともに、下流の `Caldera`（`cld-dev-db01`）との疎通も `"caldera_reachable": true` になっていることが確認できます。

次に、`TerraMart` の決済サービス **`Bison`（`bsn-prd-api01`）** で障害が発生した想定で、共通規格のアラートJSONを `Mesa` 取込APへPOST送信してみましょう！

```bash
curl -s -X POST http://localhost:18081/ingest   -H "Content-Type: application/json"   -H "User-Agent: Datadog/Webhook-1.0"   -d '{
    "event_id": "evt-20261223-00001",
    "api_type": "datadog_webhook",
    "tenant": "terramart",
    "system": "bison",
    "sys_code": "bsn",
    "env": "prd",
    "host": "bsn-prd-api01",
    "severity": "critical",
    "status": "trigger",
    "title": "[CRITICAL][prd] Bison 決済DB接続タイムアウト急増"
  }' | python3 -m json.tool
```

`"accepted": true` が返ってきたら、実際に隣の `Caldera` コンテナ（`18082`）側の `event_db` と `core_db` にデータが格納されたか確認します！

```bash
curl -s http://localhost:18082/db/summary | python3 -m json.tool
```
`event_db_count: 1`、`core_db_incidents_count: 1` と記録されていれば、**「取込AP（`msa-dev-eap01`）➔ コンテナ内部通信 ➔ 2層DB（`cld-dev-db01`）」** の連携が完璧に動いています！

---

## Step 4. わざと不正な `User-Agent` で送って検問ブロックとログを確認する

今度は `User-Agent` ヘッダを一般ブラウザ風（`Mozilla/5.0`）に変えて送信してみましょう。

```bash
curl -i -X POST http://localhost:18081/ingest   -H "Content-Type: application/json"   -H "User-Agent: Mozilla/5.0"   -d '{"api_type":"datadog_webhook","tenant":"terramart"}'
```
**`HTTP/1.1 403 Forbidden`** で弾かれました！コンテナ側のログにどう記録されたか確認してみましょう。

- **Docker の方**：
  ```bash
  docker compose -f 05_playground/docker-compose.yml logs msa-dev-eap01
  ```
- **ローカルモードの方**：
  ```bash
  cat tmp_out/mini_mesa/mesa_stack.log
  ```

`REJECTED_USER_AGENT` として拒否理由がログに残っているのが確認できます。

---

## Step 5. 疎通確認結果を記録し、コンテナを片付ける

このミニチュア基盤は第5コマでも使うため、いったん綺麗に停止方法だけ体験しておきましょう。

- **Docker の方**：`docker compose -f 05_playground/docker-compose.yml down`
- **ローカルモードの方**：`python3 05_playground/mini_mesa/mesa_stack_app.py --stop-daemon`

---

## 🌟 チャレンジ課題

もし `05_playground/docker-compose.yml` の `CALDERA_DB_URL` を誤って `http://localhost:8082` に書き換えたらどうなるでしょうか？頭の中でシミュレーションしてみてください（`msa-dev-eap01` コンテナが自分自身の `8082` 番ポートを探しに行って `Connection refused` になります！これがコンテナ間通信で一番多い設定ミスです）。
