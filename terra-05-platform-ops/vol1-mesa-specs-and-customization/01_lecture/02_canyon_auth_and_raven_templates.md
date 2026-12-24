# 座学②：Canyon 境界検問（IP/署名ヘッダ/UA）と Raven テナント別起票テンプレートの仕組み

## 1. 境界検問（`Canyon` ＆ `Raven` コールバック受口）の3段防御

インターネットに面した Webhook 受口には、毎日無数のボットスキャンや不正 POST が届きます。もし検問が甘いと **「外部の攻撃者が偽の Critical JSON を送りつけて深夜に担当者の電話を鳴らし、顧客の Redmine に偽チケットを1000件作らせる」** といった攻撃が可能になってしまいます。

そのため `Canyon`（`/ingest`）と `Raven` の架電結果コールバック受口（`/callbacks/twilio`）では、以下の **3段検問** をすべて通過した通信だけを受理します。

1. **第1段：送信元グローバルIP（CIDR）制限**
   - 許可された拠点IP・監視SaaS配信IP・Twilio プロキシIP帯（演習では RFC 5737 の `203.0.113.0/24` および `198.51.100.0/24`）以外の IP（例：`192.0.2.99`）からのアクセスは即座に `403 IP_NOT_ALLOWED` で遮断します。
2. **第2段：`User-Agent` ホワイトリスト検問**
   - エンドポイントごとに許可されたプレフィックス（取込口は `Datadog/` 等、架電コールバック口は **`TwilioProxy/`**）以外の `User-Agent`（空文字、`Mozilla/`、素の `curl/` 等）を `403 REJECTED_USER_AGENT` で遮断します。
3. **第3段：暗号学的電子署名ヘッダ検証**
   - **`Mesa` 取込口（`X-Terra-Signature`）**：リクエストボディに対する共有鍵の `HMAC-SHA256`（16進文字列）を定数時間比較（`hmac.compare_digest`）で検証します。
   - **`Raven` 架電コールバック口（`X-Twilio-Signature`）**：Twilio 公式仕様に準拠し、**「コールバック完全URL ＋ ソート済みPOSTパラメータ文字列」に対する AuthToken の `HMAC-SHA1` を Base64 エンコードした署名** を検証します。これにより第三者による「架電応答済み（ACK）」の偽装を完全に防ぎます。

---

## 2. `Raven` テナント別チケット起票テンプレートの設計

社外MSP契約顧客は、会社ごとに使っているプロジェクト管理・ITSMツールが異なります。
* **`AtlasCargo`（`atc`）**：**Redmine**（REST API `/issues.json`：`project_id`, `tracker_id`, `priority_id`［数値ID］, `subject`, `description`, `custom_fields` 形式）
* **`MeridianTravel`（`mrd`）** ／ **`TerraStay`（`tst`）**：**Backlog**（REST API `/api/v2/issues`：`projectKey`, `issueTypeName`, `priorityName`, `summary`, `description` 形式）

`Raven` のコード自体に顧客ごとの `if tenant == "atlascargo": ...` をハードコードしてしまうと、顧客が増えるたびにアプリの再ビルド・本番デプロイが必要になってしまいます。
そこで `Raven` は **`configs/raven_tenant_routing.json`（ルーティング表）＋ `templates/*.json`（外部テンプレートファイル）** のデータ駆動アーキテクチャを採っています。

### テンプレート追加依頼作業での必須チェックポイント
1. **重要度マッピングの整合**：`Mesa` の `critical` / `warning` が、相手先ツールの正しい優先度コード（例：Redmine の即時=`5` / 通常=`3`、Backlog の `高` / `中`）に変換されるか。
2. **未展開プレースホルダー（`{{...}}`）の残存ゼロ**：存在しない変数名（タイポした `{{host_name}}` など）を書くと、顧客のチケット件名にそのまま `{{host_name}}` と出てしまい信用問題になります。テストスクリプトで必ず展開後文字列に `{{` が残っていないことを検査します。
