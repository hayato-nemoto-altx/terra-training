# 第4コマ：Reference Tables によるエラーカタログ・対応チーム情報の自動付与（約35分）

第3コマの Grok Pipeline で、平文ログから `error_code`（例：`PGW_502_BAD_GATEWAY` や `DB_POOL_EXHAUSTED`）を綺麗に切り出せるようになりました。
第4コマでは、CSV のエラーカタログ **`05_playground/sample_data/error_catalog.csv`** を **Datadog Reference Table（参照テーブル）** として結合し、ログが到着した瞬間に **`owner_team`（担当チーム）・`runbook_id`（手順書番号）・`customer_impact`（顧客影響）・`auto_call`（夜間自動架電フラグ）** が自動付与される Lookup Enrichment を構築します！

---

## Step 1. 作業ブランチを切り、エラーカタログ CSV の中身を確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol1-reference-table

cat 05_playground/sample_data/error_catalog.csv
```

CSV には6種類の `error_code` を主キー（Primary Key）として、運用対応に必要なメタデータが整理されています。
> *(※実トライアル環境をお使いの方は、Datadog Web 画面の `Integrations ➔ Reference Tables ➔ + New Reference Table` からテーブル名 `terra_error_catalog` としてこの `error_catalog.csv` をドラッグ＆ドロップでアップロードし、Primary Key に `error_code` を選ぶだけで本物の参照テーブルが即座に完成します！)*

---

## Step 2. Lookup Processor（参照テーブル結合）定義を作成する

第3コマの Grok で切り出した `error_code` を検索キーにして `terra_error_catalog` から4つの運用属性を引き当てる設定 `pipelines/error_lookup_mapping.json` を作成します。

```bash
mkdir -p pipelines
cat << 'EOF' > pipelines/error_lookup_mapping.json
{
  "table_name": "terra_error_catalog",
  "source_csv": "05_playground/sample_data/error_catalog.csv",
  "primary_key": "error_code",
  "lookup_processors": [
    {
      "name": "Enrich owner_team from terra_error_catalog",
      "source_attribute": "error_code",
      "target_attribute": "owner_team",
      "lookup_column": "owner_team",
      "default_value": "platform-ops-triage"
    },
    {
      "name": "Enrich runbook_id from terra_error_catalog",
      "source_attribute": "error_code",
      "target_attribute": "runbook_id",
      "lookup_column": "runbook_id",
      "default_value": "RB-GEN-000"
    },
    {
      "name": "Enrich customer_impact from terra_error_catalog",
      "source_attribute": "error_code",
      "target_attribute": "customer_impact",
      "lookup_column": "customer_impact",
      "default_value": "影響範囲調査中"
    },
    {
      "name": "Enrich auto_call flag from terra_error_catalog",
      "source_attribute": "error_code",
      "target_attribute": "auto_call",
      "lookup_column": "auto_call",
      "default_value": "false"
    }
  ]
}
EOF
```

### ここでの実務設計ポイント：`default_value`（フォールバック値）
もしアプリケーションがカタログ未登録の新種エラーコードを出したとき、結合結果が空欄になってしまうと通知先が迷子になります。`default_value: "platform-ops-triage"` を設定しておくことで、未知のエラーも確実に一次切り分けチームがキャッチできます。

---

## Step 3. Grok ＋ Reference Table 結合の通しシミュレーションを実行する！

第3コマの `bison_legacy_grok.json` と今回の `error_lookup_mapping.json` を連結して実行し、平文ログがどこまでリッチな構造化イベントに進化するか確認しましょう！

```bash
python3 05_playground/scripts/simulate_grok_and_enrichment.py   --pipeline pipelines/bison_legacy_grok.json   --lookup pipelines/error_lookup_mapping.json   --samples 05_playground/sample_data/legacy_gateway_samples.txt
```

ただの1行テキストだった `PGW_502_BAD_GATEWAY` のログに、自動的に `"owner_team": "terramart-payment-sre"`, `"runbook_id": "RB-BSN-102"`, `"auto_call": "true"` が結合され **`✅ PASS`** が表示されました！次の第5コマで、この付与された属性をそのままアラート通知文面に埋め込みます。

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add pipelines/error_lookup_mapping.json
git commit -m "Course 2 Vol.1 第4コマ：Reference Tables エラーカタログ結合マッピングを実装"
git push -u origin feature/c2vol1-reference-table
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
