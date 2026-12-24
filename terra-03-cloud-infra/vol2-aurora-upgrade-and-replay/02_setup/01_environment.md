# Vol.2 の環境準備（作業ディレクトリの切り替えと .env 設定）

Course 3 / Vol.1 から続けて受講される方は、追加のツールインストールなしでそのまま開始できます。

---

## Step 1. 作業ディレクトリを `vol2-aurora-upgrade-and-replay` へ移動する

```bash
# リポジトリルートにいる場合
cd vol2-aurora-upgrade-and-replay

# （Vol.1 にいた場合は cd ../vol2-aurora-upgrade-and-replay）
pwd
```
末尾が `/vol2-aurora-upgrade-and-replay` になっていればOKです！

---

## Step 2. 再連携署名シークレット用の `.env` を準備する

`Falcon` Replay Lambda がメンテ明けに `Mesa` 取込AP（`asg-eap`）へ再連携する際の `Canyon` HMAC 署名シークレットを `.env` にコピーします。

```bash
cp 05_playground/.env.example .env
git status
```
`git status` に `.env` が現れない（`.gitignore` で除外されている）ことを確認してください。

---

## Step 3. Python 3 内蔵 DB エンジン（＋任意の Docker MySQL 8.0）の確認

本巻の互換性チェッカー・HA フェイルオーバーシミュレータ・S3 退避＆再連携テストハーネスはすべて **Python 3 標準ライブラリのみ** で即実行できます。

```bash
python3 -c "import sqlite3, hmac, hashlib; print('Course 3 Vol.2 Simulator Ready!')"
```
> *(※Docker が使える環境で実物の MySQL 8.0 Primary/Replica コンテナも起動して SQL を試したい方は、任意で `docker compose -f 05_playground/docker-compose.db.yml up -d` を利用することもできます。)*

準備ができたら、`[03_hands-on/01_pre_upgrade_sql_and_param_check.md](../03_hands-on/01_pre_upgrade_sql_and_param_check.md)` を開いて第1コマへ進みましょう！
