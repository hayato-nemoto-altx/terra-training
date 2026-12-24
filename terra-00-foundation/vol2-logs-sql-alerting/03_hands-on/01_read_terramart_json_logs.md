# 第1コマ：TerraMart 業務アプリ＆クラウドJSONログの読解と抽出（約30分）

いよいよ Vol.2 のハンズオン開始です！
第1コマでは、自社ECテナント **`TerraMart`（`tmr`）** の主要システム（注文受付API `Cheetah`、決済サービス `Bison`、在庫ワーカー `Beaver`）が出力した実際の構造化JSONログ（`.jsonl`）を手元の検査ツールで解剖し、「どの環境に・どんなレベルのログが・どんなタグ構造で流れているか」を正確に読み解いて調査サマリーを作成します。

---

## Step 1. 作業ブランチを切り、混合ログの全体像をスキャンする

`vol2-logs-sql-alerting` 直下にいることを確認し、作業ブランチを作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/vol2-read-json-logs
```

まずは同梱のログ解剖ツール **`inspect_logs.py`** を使って、`05_playground/sample_logs/terramart_cloud_mixed.jsonl` の全体統計を表示してみましょう！

```bash
python3 05_playground/scripts/inspect_logs.py   --log 05_playground/sample_logs/terramart_cloud_mixed.jsonl
```

ターミナルに以下の内訳が集計表示されます。
* **環境別（`env`）件数**：`dev` / `stg` / `prd` が混在していること
* **システムコード別（`sys_code`）件数**：`cht`（Cheetah）、`bsn`（Bison）、`bvr`（Beaver）の3システムが含まれていること
* **ログレベル別（`level`）件数**：`INFO`、`WARN`、`ERROR`、`FATAL` の分布

---

## Step 2. 本番環境（`prd`）の `ERROR` / `FATAL` だけを絞り込んで中身を読む

大量の `INFO` ログや開発環境（`dev` / `stg`）のログが混ざったままだと、本当に起きている本番障害が見えません。オプション `--env prd` と `--min-level ERROR` を付けて絞り込み表示してみましょう！

```bash
python3 05_playground/scripts/inspect_logs.py   --log 05_playground/sample_logs/terramart_cloud_mixed.jsonl   --env prd   --min-level ERROR   --show-records
```

抽出されたレコードのフィールドをじっくり観察してください！
1. **`bsn-prd-api01`（Bison 決済API）** で `PGW_TIMEOUT` が2件出ていますが、1件目は `"attempt": 1, "is_final_attempt": false`（リトライ途中）、もう1件が **`"attempt": 3, "is_final_attempt": true`（リトライ上限到達による確定失敗！）** になっています。
2. **`cht-prd-api01`（Cheetah 注文API）** に `level: "ERROR"` が1件ありますが、`error_code` を見ると **`"VALIDATION_400"`**（顧客の郵便番号入力フォーマット不備）という正常な業務バリデーションエラーです。
3. **`bvr-prd-wrk01`（Beaver 在庫ワーカー）** で **`level: "FATAL"` / `error_code: "OOM_WORKER_CRASH"`**（メモリ枯渇によるワーカー異常終了）が1件発生しています！

👉 たった数行の本番エラーログの中にも、**「①リトライ途中のノイズ」「②ユーザー入力ミスの業務エラー」「③本当に緊急対応すべき確定システム障害（2件）」** が混ざっていることが読み解けましたね！

---

## Step 3. ログ調査フィルター定義ファイルを作成して PR セルフマージする

読み解いた本番障害抽出条件を、`configs/prd_critical_log_filter.json` として記録・保存しましょう。

```bash
mkdir -p configs
cat << 'EOF' > configs/prd_critical_log_filter.json
{
  "filter_name": "TerraMart 本番システム確定障害ログ抽出フィルター",
  "tenant": "terramart",
  "target_env": "prd",
  "target_sys_codes": ["cht", "bsn", "bvr"],
  "include_levels": ["ERROR", "FATAL"],
  "require_final_attempt": true,
  "known_benign_error_codes": ["VALIDATION_400"],
  "identified_true_incidents": [
    {
      "sys_code": "bsn",
      "host": "bsn-prd-api01",
      "error_code": "PGW_TIMEOUT"
    },
    {
      "sys_code": "bvr",
      "host": "bvr-prd-wrk01",
      "error_code": "OOM_WORKER_CRASH"
    }
  ]
}
EOF

python3 -m json.tool configs/prd_critical_log_filter.json
```

構文エラーがないことを確認したらコミット＆プッシュし、GitHub上で Pull Request を作成して `Files changed` をセルフレビューしたうえで `main` へマージします。

```bash
git status
git add configs/prd_critical_log_filter.json
git commit -m "Course 0 Vol.2 第1コマ：TerraMart 本番確定障害ログ抽出フィルター定義を追加"
git push -u origin feature/vol2-read-json-logs
```
（※マージ後、`git checkout main && git pull origin main` で手元を最新化しておきます。）

---

## 🌟 チャレンジ課題

`05_playground/sample_logs/bison_payment_events.jsonl` に対しても `inspect_logs.py --log ...` を実行し、`dev` や `stg` のログが何件混ざっているか確認してみましょう（第3コマの誤報削減演習でこのログを使います！）。
