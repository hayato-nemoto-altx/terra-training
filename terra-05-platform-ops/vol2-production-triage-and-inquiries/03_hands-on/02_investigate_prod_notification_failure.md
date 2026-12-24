# 第2コマ：【エラー調査①】商用 Mesa で検知した連携エラーの原因と影響件数をログ＆SQLで特定（約40分）

今朝 `02:00`、第1コマで配備したばかりの自己監視 Watchdog が早速火を噴きました！
> `🚨 [CRITICAL][prd][SELF-MONITOR] Raven 外部通知・起票失敗残存 (4件 > 0)`

第2コマでは、商用環境からダンプされたログ群（`05_playground/prod_incident_dump/`）と2層データベース **`Caldera`（`event_db.raw_events` ＆ `core_db.incidents`）** を横断調査し、**「どの顧客テナントで・何時から何時の間に・なぜエラーが起き・どのインシデントID（計何件・集約何回分）が未起票になり・電話架電や他テナントへの影響はどうだったのか」** を100%事実ベースで特定します！（次の第3コマでこの調査結果を Backlog チケットへ報告します。）

---

## Step 1. 作業ブランチを切り、`Caldera` 2層DB の全体状況を SQL で俯瞰する

```bash
git checkout main
git pull origin main
git checkout -b feature/c5vol2-prod-error-triage
```

まずは `query_prod_dump.py` を使って、商用スナップショットの `core_db.incidents` をテナント×通知ステータス別に集計してみましょう！

```bash
python3 05_playground/scripts/query_prod_dump.py   -q "SELECT tenant, notify_state, COUNT(*) AS inc_cnt, SUM(occurrence_count) AS total_events FROM core_db.incidents WHERE env = 'prd' GROUP BY tenant, notify_state ORDER BY tenant, notify_state;"
```

### 第1の手がかり（影響テナントの切り分け）
結果テーブルを見ると、重大な事実が一目で分かります！
* `terramart`、`terrapay`、`meridiantravel`、`terrastay` の本番インシデントはすべて **`notify_state = 'SENT'`**（チケット番号も正常発番済み）であり、**他テナントへの波及はゼロ**！
* **`atlascargo`（`atc`）だけが `notify_state = 'FAILED'` になっており、インシデント件数 `4件`（集約アラート回数 `19回`）が未起票で止まっている！**

---

## Step 2. 失敗した4インシデントの詳細を抽出する調査 SQL を作成・実行する

どのインシデントが未起票になっており、現在も障害継続中（`OPEN`）なのか復旧済み（`RESOLVED`）なのかを正確に把握するため、`triage_work/prod_failure_impact.sql` を作成して実行しましょう！

```bash
mkdir -p triage_work
cat << 'EOF' > triage_work/prod_failure_impact.sql
-- 商用エラー調査：通知失敗(FAILED)となっている本番インシデント明細と生イベント経路の結合抽出
SELECT
    i.incident_id,
    i.tenant,
    i.sys_code,
    i.host,
    r.api_type,
    i.severity,
    i.occurrence_count,
    i.incident_status,
    i.auto_call,
    i.ticket_ref,
    i.created_at
FROM core_db.incidents i
JOIN event_db.raw_events r
    ON i.source_raw_id = r.raw_id
WHERE i.env = 'prd'
  AND i.notify_state = 'FAILED'
ORDER BY i.created_at ASC;
EOF

python3 05_playground/scripts/query_prod_dump.py -f triage_work/prod_failure_impact.sql
```

### SQL から判明した4件の明細
1. **`INC-20261224-0103`**（`01:12:05Z` / `critical` / `occurrence_count=8` / 現在 **`RESOLVED`** / `auto_call=1`）
2. **`INC-20261224-0105`**（`01:20:40Z` / `warning` / `occurrence_count=4` / 現在 **`RESOLVED`** / `auto_call=0`）
3. **`INC-20261224-0108`**（`01:33:15Z` / `critical` / `occurrence_count=6` / 現在 **`OPEN`** / `auto_call=1`）
4. **`INC-20261224-0111`**（`01:44:50Z` / `warning` / `occurrence_count=1` / 現在 **`OPEN`** / `auto_call=0`）
（※合計 **4インシデント・集約19イベント**。現在も `OPEN` なのは後半の **2件**！）

---

## Step 3. `Raven` 自動通知ワーカーのエラーログ（`raven_notifier.jsonl`）から真因と架電成否を突き止める！

なぜ `AtlasCargo` の起票だけが `01:12Z` 以降すべて失敗したのでしょうか？また、`critical` 案件の夜間電話架電（Twilio）は鳴っていたのでしょうか？`raven_notifier.jsonl` から `atlascargo` のログを検索して確認します！

```bash
grep "atlascargo" 05_playground/prod_incident_dump/raven_notifier.jsonl
```

ログに決定的な証拠（Smoking Gun）が記録されていました！
* **Twilio 夜間自動架電と Slack 通知**：`INC-20261224-0103` と `INC-20261224-0108`（ともに `critical`）に対する **Twilio 架電は `HTTP 201 Created (call_status=delivered)` で正常に当番者へ繋がっており、緊急初動自体は遅れていなかった！**
* **Redmine 自動起票失敗の真因**：`https://redmine.atlascargo.example.com/issues.json` への POST がすべて **`HTTP 401 Unauthorized`**（レスポンスエラーコード：**`REDMINE_API_KEY_EXPIRED`**、`detail: "API key for user 'terra-raven-bot' expired at 2026-12-24T01:00:00Z per 90-day rotation policy"`）で拒否されていた！

つまり、`Mesa` や `Raven` のプログラムバグではなく、**顧客側 Redmine の90日パスワード/APIキー有効期限ポリシーにより `01:00:00Z` ちょうどにボット用 API キーが失効していたこと** が真因でした！

---

## Step 4. 調査エビデンス台帳を作成し、数値裏取りチェッカーを通過させて PR マージ！

特定した事実を `triage_work/prod_investigation_evidence.json` に正確に記録し、自動検証を通します。

```bash
cat << 'EOF' > triage_work/prod_investigation_evidence.json
{
  "affected_tenant": "atlascargo",
  "unaffected_tenants_verified": true,
  "root_cause_component": "external_redmine_api_auth",
  "http_error_status": 401,
  "error_code": "REDMINE_API_KEY_EXPIRED",
  "key_expired_at_utc": "2026-12-24T01:00:00Z",
  "failed_incident_count": 4,
  "total_aggregated_occurrences": 19,
  "failed_incident_ids": [
    "INC-20261224-0103",
    "INC-20261224-0105",
    "INC-20261224-0108",
    "INC-20261224-0111"
  ],
  "currently_open_incident_ids": [
    "INC-20261224-0108",
    "INC-20261224-0111"
  ],
  "twilio_auto_call_succeeded_for_critical": true
}
EOF

python3 05_playground/scripts/inspect_triage_and_inquiry.py   --mode triage-sql   --sql triage_work/prod_failure_impact.sql   --evidence triage_work/prod_investigation_evidence.json
```

`✅ PASS: 商用エラーの真因・影響件数(4件/19回)・架電成否の裏取りがすべて正確です！` と表示されたらコミット＆PRセルフマージを行います。

```bash
git status
git add triage_work/prod_failure_impact.sql triage_work/prod_investigation_evidence.json
git commit -m "Course 5 Vol.2 第2コマ：AtlasCargo Redmine起票401エラーの真因と影響範囲(4件/19回)を特定"
git push -u origin feature/c5vol2-prod-error-triage
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
