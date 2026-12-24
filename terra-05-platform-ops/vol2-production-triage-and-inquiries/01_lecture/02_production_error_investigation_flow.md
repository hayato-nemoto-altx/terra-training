# 座学②：商用エラー発生時の横断調査フロー（Canyon ログ ➔ Gale SQS ➔ Caldera 2層DB ➔ Raven ログ）

商用環境で「アラート通知や自動起票にエラーが出ている」「顧客からチケットが作られていないと言われた」という事象が発生した際、闇雲にログを開くのではなく、**データの流れ（上流 ➔ 下流）または症状が観測された地点から逆算して境界を切り分ける** のが鉄則です。

---

## 1. 統合監視パイプライン 5段階の切り分けチェックリスト

```text
[① Canyon 境界検問] ➔ [② Gale 非同期中継] ➔ [③ Mesa 取込AP + event_db] ➔ [④ Mesa Engine + core_db] ➔ [⑤ Raven 外部通知]
```

| 確認レイヤー | 見るべきログ・SQL | ここで止まっている場合の典型原因 |
| :--- | :--- | :--- |
| **① `Canyon` 境界** | ALB / API GW アクセスログ（`401` / `403`） | 送信元グローバルIP変更による CIDR 拒否、`User-Agent` 不一致、`X-Terra-Signature` 鍵不一致 |
| **② `Gale` / `Falcon`** | SQS / DLQ メトリクス・Lambda ログ | メールフォーマット破損による3回リトライ後の DLQ 隔離、IAM 権限不足 |
| **③ `Caldera` 第1層**<br>(`event_db.raw_events`) | `SELECT ingest_state, COUNT(*) FROM event_db.raw_events GROUP BY ingest_state;` | `ingest_state = 'ERROR'`（必須項目欠落等）または `'SUPPRESSED'`（計画メンテ静観・重複抑止で意図的にスキップ） |
| **④ `Caldera` 第2層**<br>(`core_db.incidents`) | `SELECT notify_state, ticket_ref FROM core_db.incidents WHERE ...;` | `notify_state = 'PENDING'` のまま滞留（`Raven` ワーカー停止）、または **`notify_state = 'FAILED'`**（外部API呼び出し失敗！） |
| **⑤ `Raven` 通知ログ** | `raven_notifier.jsonl`（外部 HTTP ステータスとレスポンス本文） | 相手先 Redmine / Backlog の **API キー有効期限切れ（`401`）**、必須カスタムフィールド変更（`422`）、相手先メンテ（`503`） |

---

## 2. 障害調査で必ず押さえる「4つの定量数値」

曖昧に「いくつかエラーが出ていました」と報告してはいけません。SQL とログから以下の4点を確定させます。
1. **発生時間帯（Time Window）**：最初の失敗時刻（First Seen）と最新の失敗時刻（Last Seen）。
2. **影響範囲（Blast Radius）**：全テナント共通の基盤障害なのか、**特定の1テナント（例：`atlascargo` のみ）に限定** されており他テナント（`terramart` や `meridiantravel`）は正常なのか。
3. **影響件数の2軸集計**：
   - 未起票・通知失敗になった **インシデント件数**（`core_db.incidents` の行数と `incident_id` リスト）
   - そこに集約されていた **生アラート発生総回数**（`SUM(occurrence_count)`）
4. **他の通知チャネルの成否**：チケット起票は失敗したが、夜間電話架電（Twilio）や Slack 通知は成功していたのかどうか（顧客影響の重大度判断に直結します！）。
