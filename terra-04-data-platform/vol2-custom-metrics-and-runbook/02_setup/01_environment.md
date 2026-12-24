# Vol.2 の環境準備（作業ディレクトリの切り替えとオフライン擬似DWH確認）

Course 4 / Vol.1 から続けて進める方は、追加インストールなしでそのまま開始できます。

---

## Step 1. 作業ディレクトリを `vol2-custom-metrics-and-runbook` へ切り替える

```bash
# リポジトリルートにいる場合
cd vol2-custom-metrics-and-runbook

# （Vol.1 にいた場合は cd ../vol2-custom-metrics-and-runbook）
pwd
```
末尾が `/vol2-custom-metrics-and-runbook` になっていればOKです！

---

## Step 2. 環境変数 `.env` のコピーと擬似 Snowflake 連携テスト

```bash
cp 05_playground/.env.example .env
git status
```
`git status` に `.env` が現れないことを確認したら、`custom_queries` バリデータのセルフテストを実行します。

```bash
python3 05_playground/scripts/validate_custom_queries.py --self-test
```

`✅ Custom Queries Validator & Mock Snowflake Engine Ready!` と表示されれば準備完了です。さっそく `[03_hands-on/01_datadog_custom_queries_mapping.md](../03_hands-on/01_datadog_custom_queries_mapping.md)` を開いて第1コマへ進みましょう！
