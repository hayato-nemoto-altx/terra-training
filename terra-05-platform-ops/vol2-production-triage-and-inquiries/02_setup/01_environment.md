# Vol.2 の環境準備（作業ディレクトリの切り替えと商用ダンプDBの動作確認）

Course 5 / Vol.1 から続けて進める方は、追加のソフトウェア導入なしでそのまま開始できます。

---

## Step 1. 作業ディレクトリを `vol2-production-triage-and-inquiries` へ移動する

```bash
# リポジトリルートにいる場合
cd vol2-production-triage-and-inquiries

# （Vol.1 にいた場合は cd ../vol2-production-triage-and-inquiries）
pwd
```
末尾が `/vol2-production-triage-and-inquiries` になっていればOKです！

---

## Step 2. 環境変数 `.env` のコピーと `.gitignore` 保護確認

第5コマ・第6コマ（総合演習）の Ansible / Terraform 検査で使用するダミー環境変数を `.env` にコピーします。

```bash
cp 05_playground/.env.example .env
git status
```
`git status` に `.env` が現れない（`.gitignore` で除外されている）ことを確認してください。

---

## Step 3. 商用障害スナップショット 2層DB クエリツールの動作確認

本巻の `05_playground/prod_incident_dump/` には、商用環境で採取されたログ（`.jsonl`）と2層データベース `Caldera` のスナップショット（`caldera_snapshot.sql`）が格納されています。以下のコマンドで内蔵 SQLite クエリツールが正常に動作するか確認しましょう。

```bash
python3 05_playground/scripts/query_prod_dump.py --self-test
```

`✅ Production Incident Dump 2-Tier DB (event_db / core_db) Ready!` と表示されれば準備万端です。さっそく `[03_hands-on/01_self_monitoring_heartbeat_and_dlq.md](../03_hands-on/01_self_monitoring_heartbeat_and_dlq.md)` を開いて第1コマを始めましょう！
