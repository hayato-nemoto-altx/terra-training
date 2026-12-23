# 02. 共通アラートJSONスキーマ ＆ `api_type` インターフェース仕様

Course 0〜Course 5 の各演習では、事業サービス側（`TerraMart` 等）やMSP監視ツール（Zabbix / Datadog / 遠隔メール）が出力したアラートが、共通規格のJSONとして中核監視基盤 **`Mesa`** に集約され、2層DB **`Caldera`** に格納されます。

---

## 1. `Mesa` が受け付ける4つの `api_type`（API種別）

| `api_type` 値 | 発信元と経路 | 特徴・演習での登場箇所 |
| :--- | :--- | :--- |
| **`datadog_webhook`** | Datadog Monitor（Terra専用 / MSP共通）➔ `Canyon` ➔ `Gale` SQS ➔ `Mesa` | Course 2 でTerraform定義するWebhookペイロード。タグ情報が豊富に含まれます。 |
| **`zabbix_action`** | Zabbix Server カスタムアクションスクリプト ➔ `Canyon` ALB ➔ `Mesa` | Course 1 でシェルスクリプト実装する経路。ホスト障害・プロセス死活を即時連携します。 |
| **`remote_mail`** | 顧客環境のアラートメール ➔ `Gale` (SES ➔ S3 ➔ SQS) ➔ `Falcon` Lambda ➔ `Mesa` | Course 3 で構築・改修する経路。S3保管時の `api_type` 欠落補完やDBメンテ再連携の対象です。 |
| **`cloud_public_api`** | AWS CloudWatch / GCP Cloud Monitoring ➔ Public API (`Canyon` / `Strata`) ➔ `Mesa` | Course 3 Vol.3 で次世代基盤 `Strata` Dev環境へTerraform再現するサーバーレス受付経路です。 |

---

## 2. `Canyon` 境界ゲートウェイの必須HTTPヘッダ仕様

外部から `Canyon`（および `Raven` のコールバック受口）へWebhookリクエストを送信する際、送信元IPチェックに加えて以下のHTTPヘッダ検問が行われます（Course 1・2・5 で検証）。

| ヘッダ名 | 用途 | 検証ルール（演習仕様） |
| :--- | :--- | :--- |
| `Content-Type` | ペイロード形式 | `application/json` であること |
| `User-Agent` | 送信元クライアント識別 | 許可プレフィックス（`Datadog/`, `Terra-Zabbix-Sender/`, `Terra-Falcon-Relay/`, `TwilioProxy/`）に一致すること。空や一般ブラウザUAは `403` 遮断 |
| `X-Terra-Signature` | ペイロード改ざん防止 | リクエストボディに対する共有シークレットの `HMAC-SHA256` 署名（架電コールバック時は `X-Twilio-Signature` 相当） |

---

## 3. `Mesa` 標準正規化アラートJSONペイロード

各監視ソースのイベントは、取込AP（`msa-*-eap*`）または `Falcon` リレーによって以下の共通JSONフォーマットへ正規化されます。

```json
{
  "event_id": "evt-20261223-00142",
  "occurred_at": "2026-12-23T07:15:00Z",
  "api_type": "datadog_webhook",
  "tenant": "terramart",
  "system": "bison",
  "sys_code": "bsn",
  "env": "prd",
  "host": "bsn-prd-api01",
  "severity": "critical",
  "status": "trigger",
  "dedup_key": "terramart:bsn:db_conn_timeout:bsn-prd-api01",
  "title": "[CRITICAL][prd] TerraMart Bison 決済DB接続タイムアウト急増",
  "message": "直近5分間のDB接続タイムアウトが18件発生しました（閾値: 5件）。Calderaまたは決済DBの接続プールを確認してください。",
  "routing_hint": {
    "ticket_target": "slack_and_zenith",
    "auto_call": true
  }
}
```

### 主要フィールドの判定ルール
* **`status`**：`trigger`（異常発生）または `resolve`（復旧）。
* **`severity`**：`critical`（即時通知・夜間架電対象）／ `warning`（チケットまたはチャット通知のみ）／ `info`（記録のみ）。
* **`dedup_key`**：`Mesa` 判定エンジンがフラッピング（短時間の同一アラート連発）を抑止するための集約キー。

---

## 4. `Caldera` 2層データベースの基本テーブル構造

Course 0（Vol.2）、Course 3（Vol.2）、Course 5（Vol.1・2）のSQL調査で共通利用する2層テーブル定義です。

### ① 生取込層：`event_db.raw_events`
取込AP（`eap`）が受信直後に高速 `INSERT` する非同期キュー兼原本テーブルです。

| カラム名 | 型 | 説明 |
| :--- | :--- | :--- |
| `raw_id` | `BIGINT PRIMARY KEY` | 自動採番シーケンスID |
| `event_id` | `VARCHAR(64)` | 受信イベント識別子 |
| `api_type` | `VARCHAR(32)` | `datadog_webhook` / `zabbix_action` / `remote_mail` / `cloud_public_api` |
| `tenant` | `VARCHAR(32)` | テナント識別子（`terramart`, `atlascargo` 等） |
| `sys_code` | `CHAR(3)` | 3文字システムコード（`bsn`, `msa` 等） |
| `env` | `VARCHAR(8)` | `dev` / `stg` / `prd` |
| `severity` | `VARCHAR(16)` | `critical` / `warning` / `info` |
| `payload_json` | `TEXT` | 受信したJSON全文 |
| `ingest_state` | `VARCHAR(16)` | **`NEW`**（未判定）／ **`PROCESSED`**（判定済）／ **`SUPPRESSED`**（静観・重複抑止）／ **`ERROR`**（パース・判定失敗） |
| `retry_count` | `INT` | 判定エンジンの処理リトライ回数 |
| `received_at` | `TIMESTAMP` | 取込AP受信時刻 |

### ② 管理・表示層：`core_db.incidents`
判定エンジン（`eng`）が重要度・重複・静観スケジュールを評価した後に書き込み、`Mesa` 管理Webおよび `Raven` 自動通知ワーカーが参照するテーブルです。

| カラム名 | 型 | 説明 |
| :--- | :--- | :--- |
| `incident_id` | `VARCHAR(64) PRIMARY KEY` | インシデント管理番号（例：`INC-20261223-0089`） |
| `source_raw_id` | `BIGINT` | 元になった `event_db.raw_events.raw_id` |
| `tenant` | `VARCHAR(32)` | テナント識別子 |
| `sys_code` | `CHAR(3)` | 3文字システムコード |
| `env` | `VARCHAR(8)` | 環境コード（原則 `prd` のみ自動通知） |
| `severity` | `VARCHAR(16)` | 確定重要度 |
| `dedup_key` | `VARCHAR(128)` | 重複集約キー |
| `occurrence_count` | `INT` | 同一 `dedup_key` で集約された発生回数 |
| `notify_state` | `VARCHAR(16)` | **`PENDING`**（通知待ち）／ **`SENT`**（Raven通知完了）／ **`FAILED`**（外部API連携失敗） |
| `ticket_ref` | `VARCHAR(64)` | 自動起票された Redmine / Backlog チケット番号（未起票時は `NULL`） |
| `created_at` | `TIMESTAMP` | 初回インシデント生成時刻 |
| `updated_at` | `TIMESTAMP` | 最終更新時刻 |
