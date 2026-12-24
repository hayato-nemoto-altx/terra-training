# Course 0 / Vol.2 総仕上げ演習：Otter ログ整形バッチ監視設計と Caldera 通知失敗監査

## ミッション背景
1. `TerraMart` のデータ基盤チームから、新たに本番稼働したログ整形・クレンジング基盤 **`Otter`（3文字コード：`otr`）** の監視ルール＆初動通知テンプレート作成を依頼されました。
2. 同時に、統合監視基盤 `Mesa` / `Caldera` 側で「インシデントとしては生成されたのに、外部起票・通知（`Raven`）に失敗して `notify_state = 'FAILED'` のまま止まっている本番案件」をSQLで洗い出す必要があります。

以下の3つの成果物を作成し、自動検査スクリプトと GitHub PR セルフレビューで `main` ブランチへマージしてください。

---

## 作成する3つの成果物と仕様

### 成果物①：`Otter` ログ監視＆通知ルール JSON
- **ファイルパス**：`monitors/otter_pipeline_monitor.json`
- **監視条件フィールド**：
  - `"monitor_name"`：わかりやすい本番監視名（例：`"[CRITICAL][prd] TerraMart Otter ログ整形バッチ確定障害監視"`）
  - `"tenant"`: `"terramart"`
  - `"sys_code"`: `"otr"`
  - `"target_env"`: `"prd"`
  - `"include_levels"`: `["ERROR", "FATAL"]`
  - `"require_final_attempt"`: `true`
  - `"include_error_codes"`: `[]`（決め打ち禁止）
  - `"exclude_error_codes"`: `["EMPTY_INPUT_SKIP"]`（空パーティション時の正常スキップのみ除外）
- **通知テンプレートフィールド（同じJSON内に同居）**：
  - `"notify_target"`：`"@platform-ops #alert-terramart-data"` のようにチームメンションまたは `#` チャンネルを含めること
  - `"title_template"` / `"body_template"`：`{{severity}}`, `{{env}}`, `{{tenant}}`, `{{sys_code}}`, `{{host}}`, `{{error_code}}`（または `{{value}}`）を含み、具体的な初動対応ステップ（`1. ...`）が記載されていること

### 成果物②：`Caldera` 本番通知失敗インシデント監査 SQL
- **ファイルパス**：`sql_work/caldera_failed_notify_audit.sql`
- **仕様**：
  - `core_db.incidents i` と `event_db.raw_events r` を `i.source_raw_id = r.raw_id` で `JOIN` すること（`SELECT *` 禁止）。
  - 条件：`i.env = 'prd' AND i.notify_state = 'FAILED'`
  - 返却カラム（7列）：`i.incident_id, i.tenant, i.sys_code, r.api_type, i.severity, i.occurrence_count, i.notify_state`
  - 並び順：`ORDER BY i.occurrence_count DESC`

### 成果物③：検証・監査サマリーレポート
- **ファイルパス**：`reports/vol2_capstone_report.md`（`report_template.md` をコピーして記入）
- **仕様**：テンプレート内の `TODO:` をすべて埋め、抽出した通知失敗テナント名（2社）と原因切り分け方針を記載すること。
