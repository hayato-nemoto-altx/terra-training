# 第2コマ：Caldera 2層DB（event_db ➔ core_db）のSQL追跡と未処理滞留の特定（約35分）

監視ツール側でアラートを発報しても、それを受け止める統合監視基盤 **`Mesa`（`msa`）** と2層データベース **`Caldera`（`cld`）** の途中でエラー滞留が起きていると、運用担当者へ電話もチケット通知も飛びません。

第2コマでは、内蔵SQLite上に再現された **`Caldera` 2層DB（`event_db.raw_events` と `core_db.incidents`）** に対して実際にSQLを実行し、「管理画面に出てこない未処理エラーイベント」をSQL結合（`LEFT JOIN`）で突き止めます！

---

## Step 1. 作業ブランチを切り、2層DBの全体件数をSQLで確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/vol2-caldera-sql-trace
```

同梱の `run_caldera_sql_sim.py` は、`05_playground/sql/init_caldera_mock.sql` の初期データを読み込んだ2層DBに対して、`-q`（直接クエリ）または `-f`（`.sql` ファイル）を実行できるシミュレータです。まずは第1層（`event_db.raw_events`）のステータス別件数を集計してみましょう！

```bash
python3 05_playground/scripts/run_caldera_sql_sim.py   -q "SELECT ingest_state, COUNT(*) AS event_cnt FROM event_db.raw_events GROUP BY ingest_state ORDER BY event_cnt DESC;"
```

結果テーブルを見てください！
* `PROCESSED`（正常に判定完了して `core_db` へ進んだもの）
* `SUPPRESSED`（メンテナンス静観や重複抑止で意図的にスキップされたもの）
* そして不穏な **`ERROR`** と **`NEW`**（未処理のまま残っているレコード）が存在しています！

続けて、第2層（`core_db.incidents`）の通知ステータス別件数も確認しましょう。

```bash
python3 05_playground/scripts/run_caldera_sql_sim.py   -q "SELECT notify_state, COUNT(*) AS incident_cnt FROM core_db.incidents GROUP BY notify_state;"
```
こちらにも、`SENT`（通知済み）以外に **`FAILED`（`Raven` による外部チケット起票や架電連携に失敗したインシデント）** が隠れていることがわかります。

---

## Step 2. 2層テーブルを `LEFT JOIN` し、`event_db` で詰まっている原因を特定する

「取込AP（`eap`）には届いたのに、判定エンジンで失敗して `core_db.incidents` に1行も作られていないアラート」を抽出する調査SQLファイル `sql_work/unprocessed_backlog.sql` を作成しましょう！

```bash
mkdir -p sql_work
cat << 'EOF' > sql_work/unprocessed_backlog.sql
-- Caldera 2層DB調査：event_db で未完了(NEW / ERROR)のまま core_db へ昇格できていないレコードを抽出
SELECT
    r.raw_id,
    r.event_id,
    r.api_type,
    r.tenant,
    r.sys_code,
    r.env,
    r.severity,
    r.ingest_state,
    r.retry_count,
    i.incident_id,
    r.received_at
FROM event_db.raw_events r
LEFT JOIN core_db.incidents i
    ON r.raw_id = i.source_raw_id
WHERE r.ingest_state IN ('NEW', 'ERROR')
ORDER BY r.retry_count DESC, r.raw_id ASC;
EOF
```

ファイルを実行して結果を確認します！

```bash
python3 05_playground/scripts/run_caldera_sql_sim.py   -f sql_work/unprocessed_backlog.sql
```

### 実行結果から読み解ける事実
1. `veritasmedia`（`vrt`）の `remote_mail` イベント2件が **`ingest_state = 'ERROR'` かつ `retry_count = 3`（リトライ上限到達）** で止まっており、`incident_id` が **`NULL`**（管理画面に未表示！）になっています。
2. さらにその生JSON（`payload_json`）を1行覗いて真因を確かめてみましょう。
   ```bash
   python3 05_playground/scripts/run_caldera_sql_sim.py      -q "SELECT raw_id, event_id, payload_json FROM event_db.raw_events WHERE ingest_state = 'ERROR';"
   ```
   なんと、古いS3経由イベントで必須フィールド値が不正（`"api_type": ""` 空文字や壊れたペイロード）になっていたために判定エンジンで弾かれていたことが一発で特定できました！（※この事象をサーバーレス側で自動補完する改修を後の `Course 3` で実装します！）

---

## Step 3. 作成した調査用 SQL をコミットしてセルフマージする

```bash
git status
git add sql_work/unprocessed_backlog.sql
git commit -m "Course 0 Vol.2 第2コマ：Caldera 2層DBの未処理・エラー滞留抽出SQLを追加"
git push -u origin feature/vol2-caldera-sql-trace
```
GitHub上でPRを作成し、`Files changed` を確認してセルフマージ（その後 `git checkout main && git pull origin main`）します。

---

## 🌟 チャレンジ課題

もし `LEFT JOIN` ではなく **`INNER JOIN`**（通常の `JOIN`）を使って `FROM event_db.raw_events r JOIN core_db.incidents i ON r.raw_id = i.source_raw_id WHERE r.ingest_state = 'ERROR'` と書いてしまうと、結果は何件になるでしょうか？実際に `-q` で試して「なぜ `core_db` に存在しない欠損データを探すときは必ず `LEFT JOIN` を使う必要があるのか」を体感してみましょう！
