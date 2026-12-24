# Vol.2 の環境準備（Python 3・内蔵SQLiteの確認とディレクトリ移動）

Vol.1 の環境構築を済ませた方は、追加のソフトウェアインストールなしでそのまま Vol.2 を開始できます。

---

## Step 1. 作業ディレクトリを `vol2-logs-sql-alerting` へ切り替える

ターミナルを開き、現在地を Vol.2 のフォルダへ移動します。

```bash
# リポジトリルートにいる場合
cd vol2-logs-sql-alerting

# （Vol.1 のフォルダにいた場合は cd ../vol2-logs-sql-alerting）
pwd
```
末尾が `/vol2-logs-sql-alerting` になっていればOKです！

---

## Step 2. Python 3 と内蔵 SQLite エンジンの動作確認

以下のワンライナーを実行し、Python 3 と標準内蔵の `sqlite3` バージョンが表示されることを確認しましょう。

```bash
python3 -c "import sqlite3, json; print('Python & SQLite ready! SQLite version:', sqlite3.sqlite_version)"
```

`Python & SQLite ready!` と表示されれば準備完了です。さっそく `[03_hands-on/01_read_terramart_json_logs.md](../03_hands-on/01_read_terramart_json_logs.md)` を開いて第1コマへ進みましょう！
