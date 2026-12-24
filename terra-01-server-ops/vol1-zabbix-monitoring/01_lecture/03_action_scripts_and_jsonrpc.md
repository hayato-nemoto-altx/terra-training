# 座学③：アクションスクリプトによる Mesa 取込API連携と Zabbix API（JSON-RPC）

トリガーが障害（`PROBLEM`）または復旧（`RESOLVED`）を検知したあと、それを統合監視基盤 **`Mesa`（`msa`）** へ届けるのが **アクションスクリプト** であり、日々のホスト確認やメンテナンス登録を自動化するのが **Zabbix API** です。

---

## 1. Zabbix カスタムアクションスクリプトと `Canyon` 検問の突破

Zabbix Server コンテナの `/usr/lib/zabbix/alertscripts/` に実行可能なシェルスクリプト（例：`send_to_mesa.sh`）を配置し、Zabbix の「メディアタイプ（Script）」に登録すると、発報・復旧の瞬間に Zabbix マクロ（`{EVENT.ID}`, `{EVENT.STATUS}`, `{HOST.HOST}`, `{TRIGGER.SEVERITY}`, `{TRIGGER.NAME}` 等）を引数としてスクリプトが自動実行されます。

### アクションスクリプト実装の4つの急所

1. **Zabbix の深刻度・ステータスを `Mesa` 標準スキーマへ変換する**
   - `{EVENT.STATUS}` が `PROBLEM` なら `"status": "trigger"`、`RESOLVED`（または `OK`）なら `"status": "resolve"` にマッピングします。これを忘れると、障害が直ったのに `Mesa` 側で新規発報扱いになってしまいます！
   - `{TRIGGER.SEVERITY}` が `Disaster` / `High` なら `"critical"`、`Average` / `Warning` なら `"warning"`、それ以外は `"info"` に正規化します。
2. **シェルの文字列結合で JSON を作らない（エスケープ破壊防止）**
   - トリガー名や障害メッセージの中にダブルクォート `"` や改行が含まれていると、`echo "{"title": "$TITLE"}"` のような素朴な Bash 文字列展開は **不正な JSON（400 Bad Request）になって通知が欠損** します。Python ワンライナー（`json.dumps`）または `jq` で安全にシリアライズするのが鉄則です。
3. **`Canyon` 境界検問ヘッダ（User-Agent ＆ HMAC-SHA256 署名）を付与する**
   - `terra-training-hub` の共通仕様通り、`Mesa` の前段にある境界検問 `Canyon` は以下のヘッダを検証します。
     - `User-Agent: Terra-Zabbix-Sender/1.0`（デフォルトの `curl/8.x` は `403 Forbidden` で遮断される！）
     - `X-Terra-Signature: <HMAC-SHA256の16進ダイジェスト>`（環境変数 `ZABBIX_WEBHOOK_SECRET` を使ってリクエストボディから算出）
4. **`--max-time` と `--fail` を必ず指定する**
   - Zabbix Server のアラート送出プロセス（alerter）をハングさせないよう、`curl -sS --fail --max-time 5` でタイムアウトを明示します。

---

## 2. Zabbix API（JSON-RPC 2.0）による運用自動化と v7.0 認証の注意点

Web 画面から毎回手作業で計画メンテナンス時間を登録していると、日付の入力ミスや設定忘れによる深夜誤報が起きます。Zabbix はすべての操作を **`http://<zabbix-web>/api_jsonrpc.php` に対する JSON-RPC 2.0（HTTP POST）** で自動化できます。

### Zabbix 7.0 での重要な仕様変更：HTTP `Bearer` ヘッダ認証への統一
古い Zabbix（5.x 以前）のネット記事を見ると、JSON ボディの中に `"auth": "<トークン>"` を書いている例が多くありますが、**Zabbix 6.4 で非推奨となり、Zabbix 7.0 で `"auth"` パラメータは完全廃止（エラー）** になりました！

現在の正しい認証手順は以下の通りです。
1. `user.login` メソッドで認証トークンを取得する（または GUI で発行した API トークンを環境変数 `ZABBIX_API_TOKEN` から読み込む）。
2. 以降の `host.get` や `maintenance.create` では、JSON ボディに `auth` を書かず、**HTTP ヘッダに `Authorization: Bearer <トークン>` を付与** して呼び出す。

第5コマでこの最新仕様に沿った自動化 CLI を実装します！
