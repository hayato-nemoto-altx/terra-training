# 第4コマ：【問い合わせ対応】問い合わせチャンネル（@platform-ops 宛）の質問・調査依頼3件への裏取りと回答文作成（約40分）

基盤技術チームの運用チャットチャンネル `#ask-platform-ops` に、今朝3つの異なるチームから **`@platform-ops` メンション付きの質問・調査依頼** が届いています！

第4コマでは、まず `05_playground/inquiry_threads/platform_ops_inquiries.md` を読んで3件の質問内容を把握し、**推測で答えるのではなく実際にログと `Caldera` 2層DB を SQL で裏取り** したうえで、相手がすぐ次のアクションに動ける明快・丁寧な回答文を作成します！

---

## Step 1. 作業ブランチを切り、届いている3件の問い合わせスレッドを読む

```bash
git checkout main
git pull origin main
git checkout -b feature/c5vol2-platform-ops-inquiries

mkdir -p reports
cp 05_playground/templates/inquiry_reply_template.md reports/platform_ops_inquiry_replies.md
cat 05_playground/inquiry_threads/platform_ops_inquiries.md
```

---

## Step 2. 質問3件すべてを SQL とログで「裏取り調査」する！

### 🔍 問い合わせ①の裏取り：「昨夜 `02:15Z` 頃の `TerraPay` `Bison` Critical アラートで当番電話が鳴らなかったのは `Mesa` のバグですか？」
`Caldera` 2層DB で `terrapay` の該当時間帯レコードを検索してみましょう！

```bash
python3 05_playground/scripts/query_prod_dump.py   -q "SELECT r.raw_id, r.event_id, r.env, r.severity, i.incident_id, i.host, i.auto_call, r.payload_json FROM event_db.raw_events r JOIN core_db.incidents i ON r.raw_id = i.source_raw_id WHERE r.tenant = 'terrapay';"
```
**裏取り事実**：
* `raw_id = 202`（`event_id = 'dd-tpy-20261224-0215'`, `incident_id = 'INC-20261224-0106'`）を確認すると、送信されてきた JSON ペイロードの **`"env"` が `"stg"`（対象ホストも `bsn-stg-api01`）** になっていました！
* `Mesa` の仕様上、検証環境テストによる夜間誤架電を防ぐため **`auto_call`（自動電話架電）は `env: "prd"` かつ `severity: "critical"` の場合のみ発動** します（`Mesa` のバグではなく正常な環境ガード動作）。事業部側の Datadog Monitor タグ設定または送信対象環境を確認いただくよう案内すれば解決します！

---

### 🔍 問い合わせ②の裏取り：「今朝 `03:30Z` に `MeridianTravel` の `cny-prd-apigw01` で発報テストをしたのに、`Mesa` 管理画面のインシデント一覧に1件も出てきません！」
管理画面（`core_db.incidents`）に出てこないときは、必ず **第1層 `event_db.raw_events`** と `mesa_ap_error.jsonl` を調べます！

```bash
python3 05_playground/scripts/query_prod_dump.py   -q "SELECT raw_id, event_id, tenant, sys_code, ingest_state, received_at, payload_json FROM event_db.raw_events WHERE tenant = 'meridiantravel';"

grep "meridiantravel" 05_playground/prod_incident_dump/mesa_ap_error.jsonl
```
**裏取り事実**：
* イベント自体は `03:30:10Z` に **`raw_id = 204`（`event_id = 'pubapi-mrd-0330'`）として正常に `Mesa` 取込APへ到着** していました！
* しかし、同時間帯（`03:00:00Z 〜 04:00:00Z`）に事前申請された計画メンテナンス静観スケジュール **`MW-MRD-20261224`**（対象：`meridiantravel` / `cny-prd-apigw01`）が有効だったため、判定エンジンが仕様通り **`ingest_state = 'SUPPRESSED'`（静観スキップ）** として処理していました。静観時間帯（`04:00Z` 以降）に外して再テストいただくか、静観設定解除後に実施すれば表示される旨を案内できます！

---

### 🔍 問い合わせ③の裏取り：「来月 `TerraStay`（`tst`）で閉域網の決済ゲートウェイ機器（Agent導入不可・HTTPS Webhook送信不可、SMTPメール送信のみ可能）を監視収容したい。どの連携方式を使い、何を準備して申請すればよいか？」
`terra-training-hub` および Course 3 / Course 5 Vol.1 の設計仕様から回答を整理します！
**案内すべき仕様と必要情報**：
* 推奨連携方式：**`api_type: "remote_mail"`**（エージェントレス遠隔メール監視経路：**`Gale`［SES受信 ➔ S3 `incoming/tst/*.eml` 原本保管 ➔ `TerraStay` 案件専用 SQS `gal-prd-sqs-tst` + DLQ］➔ `Falcon` Lambda 正規化 ➔ `Mesa` 取込AP**）。
* 依頼チームに準備・提示してもらう項目：① 送信元メールアドレスと件名サンプル（`[ALERT]` 識別子・重要度ルール）、② 障害時の通知・起票先設定（既存の `TerraStay` Backlog プロジェクト `TST_SRE` への起票と夜間架電要否）。

---

## Step 3. `reports/platform_ops_inquiry_replies.md` に3件の回答文を執筆し、自動検査を通す！

VS Code で `reports/platform_ops_inquiry_replies.md` を開き、今裏取りした具体的な ID（`raw_id=202` / `INC-20261224-0106` / `env: "stg"`、`raw_id=204` / `MW-MRD-20261224` / `SUPPRESSED`、`remote_mail` / `Gale` / `Falcon` / `TST_SRE`）を盛り込んで `TODO:` をすべて解消します。

```bash
python3 05_playground/scripts/inspect_triage_and_inquiry.py   --mode inquiries   --inquiry-doc reports/platform_ops_inquiry_replies.md
```

`✅ PASS: @platform-ops 問い合わせ3件すべてについて正確な裏取りエビデンスと次アクションが提示されています！` と表示されたら、コミット＆PRセルフマージを行います。

```bash
git status
git add reports/platform_ops_inquiry_replies.md
git commit -m "Course 5 Vol.2 第4コマ：@platform-ops 問い合わせ3件の裏取り調査と技術回答を作成"
git push -u origin feature/c5vol2-platform-ops-inquiries
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
