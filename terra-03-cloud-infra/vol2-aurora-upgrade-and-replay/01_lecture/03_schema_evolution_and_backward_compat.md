# 座学③：S3保存アラートへの api_type 追加改修と後方互換パース設計

## 1. 現場で実際に起きた不具合の振り返り（`api_type` 欠落バグ）

旧バージョンの退避処理では、受信した HTTP リクエストの **ボディ（JSON本文）だけ** をそのまま S3 バケットへ保存していました。
ところが、発信元の監視ツール（Datadog Webhook や CloudWatch / GCP Monitoring 等）が送ってくる生ペイロードには、`Mesa` 内部の分類キーである **`api_type`（`datadog_webhook` / `zabbix_action` / `remote_mail` / `cloud_public_api`）** が含まれていないケースがあります。

通常稼働時は取込APが HTTP リクエストのパスや **`User-Agent` ヘッダ** を見て `api_type` を判定して DB に入れていたのですが、**S3 へボディだけを退避した瞬間に HTTP ヘッダ情報が失われ、メンテ明けの再連携時に `api_type` が空文字 `""` となって判定エンジンで `ERROR` 滞留する不具合** が発生しました。

---

## 2. 正しいスキーマ進化（Schema Evolution）：「書き込み側の改善」＋「読み出し側の後方互換」

このようなパイプライン改修を行うとき、片方だけを直すと本番移行時に別の事故を起こします。プロの改修は必ず **「Producer（保存側）の明示付与」と「Consumer（再連携側）の後方互換フォールバック」の両輪** で実装します。

### ① Producer 側（S3 退避保存時）の改修
S3 へ退避オブジェクトを書き出す時点で、必ず **エンベロープ（包装）メタデータ付きの v2 スキーマ** として `api_type` を確定・記録します。

| 優先順 | `api_type` の確定ルール |
| :---: | :--- |
| **1** | 受信 JSON ペイロード内に有効な `api_type`（4種のいずれか）がすでに入っていればそれを採用 |
| **2** | なければ受信 HTTP ヘッダ `User-Agent` から判定（`Datadog/` ➔ `datadog_webhook`、`Terra-Zabbix-Sender/` ➔ `zabbix_action`、`Terra-Falcon-Relay/` ➔ `remote_mail`、`Google-Alerts` / `AmazonSNS` ➔ `cloud_public_api`） |

### ② Consumer 側（`Falcon` Replay Lambda）の後方互換（Backward Compatibility）設計
改修リリースの前後や過去の S3 アーカイブ再処理では、**改修前に保存された `api_type` フィールドを持たない旧形式 JSON** が同じバケット内に残っていることがあります。
ここで `payload["api_type"]` と決め打ち参照して `KeyError` でクラッシュさせてはいけません。

* `api_type` が明記されていればそれを使い、
* 万が一欠落または空文字だった場合でも、ペイロード内の特徴的なキーやタグ（例：`dd_tags` や `monitor_id` があれば `datadog_webhook`、`zabbix_severity` や `zbx-` イベントIDなら `zabbix_action`、`.eml` 由来なら `remote_mail`、それ以外はクラウドイベント特徴から `cloud_public_api`）を検査して安全に推論補完する **後方互換ノーマライザ** を実装します。

第4コマ・第5コマでこの両輪を自分の手で実装し、新旧混在データを1件のエラーもなく再連携させましょう！
