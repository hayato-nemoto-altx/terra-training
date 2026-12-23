# 第6コマ：Vol.1 総仕上げ演習（新規テナント設定分割・ヘルスチェックスクリプト改修・PR完結）（約45分）

Vol.1 のラストを飾る総仕上げミッションです！
ここまで学んだ **Gitブランチ＆ファイル分割設計・Linux/Dockerヘルスチェック・`flock`＆フォールバック付きシェルスクリプト実装・セルフレビューPR運用** を総動員して、3つの成果物を仕上げましょう。

---

## ミッション要件の確認

VS Codeで以下の2ファイルを開いて仕様を確認してください。
1. **総仕上げ演習 要件定義書**：`05_playground/missions/vol1_capstone/mission_brief.md`
2. **作業・検証サマリーレポート雛形**：`05_playground/missions/vol1_capstone/report_template.md`

---

## Step 1. 作業用ブランチを作成し、レポート雛形を準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/vol1-capstone-release

mkdir -p configs/systems scripts_work reports
cp 05_playground/missions/vol1_capstone/report_template.md reports/vol1_capstone_report.md
```

---

## Step 2. 3つの成果物を実装する

`mission_brief.md` の仕様に沿って、以下の3ファイルを作成・完成させます。

### ① 新規テナント `TerraPay`（`tpy`）の `Bison` 監視閾値ファイル：`configs/systems/tpy_bsn.json`
* 決済専用テナント `TerraPay`（`"tenant": "terrapay"`, `"tenant_code": "tpy"`）で動く決済サービス `Bison`（`"system": "bison"`, `"sys_code": "bsn"`, `"env": "prd"`）の設定ファイルを分割作成します。
* 決済テナントのためECよりも厳しい閾値（`"cpu_warning_percent": 60`, `"cpu_critical_percent": 75`, `"notify_channel": "#alert-terrapay-sre"`）を設定し、`python3 -m json.tool configs/systems/tpy_bsn.json` で構文を検証します。

### ② `Mesa` 取込AP 死活監視スクリプト：`scripts_work/mesa_healthcheck.sh`
* 毎分 `Mesa` 取込APの `/health` エンドポイント（`${MESA_HEALTH_URL:-http://localhost:18081/health}`）を死活監視するスクリプトを新規作成します（実行権限 `chmod +x` も付与）。
* 必須要件：
  1. 先頭に `#!/usr/bin/env bash` と `set -euo pipefail` を記載する。
  2. `flock -n` を使ってロックファイル（`${HC_LOCK_FILE:-/tmp/mesa_hc.lock}`）による多重起動防止を行う。
  3. `curl -sS --fail --max-time 5 "${MESA_HEALTH_URL}"` で疎通確認し、失敗した場合は `${SLACK_WEBHOOK_URL:-http://localhost:18083/slack/monitoring-alert}` へ `sys_code:msa` を含む緊急通知JSONをPOSTして `exit 1` で終了する。

### ③ 検証サマリーレポート：`reports/vol1_capstone_report.md`
* コピーしたテンプレート内の `TODO:` 箇所をすべて自分の言葉で記入します（ファイル分割のメリット、`flock -n` を使う理由、機密ファイル未混入の確認結果）。

---

## Step 3. 自動検査スクリプトで全成果物を一括セルフチェックする！

3つのファイルが揃ったら、同梱の自動検証ツールを実行します！このスクリプトはJSONスキーマ検査だけでなく、実際に内部でモックHTTPサーバを立ち上げてあなたの `mesa_healthcheck.sh` の正常時・多重起動時・`Mesa` ダウン時のSlack通知動作まで実動テストしてくれます。

```bash
python3 05_playground/scripts/inspect_vol1_submission.py   --config configs/systems/tpy_bsn.json   --script scripts_work/mesa_healthcheck.sh   --report reports/vol1_capstone_report.md
```

**`🎉 Course 0 / Vol.1 総仕上げ演習の全検査項目をクリアしました！`** と表示されるまでブラッシュアップしましょう！

---

## Step 4. セルフレビュー＆セルフマージで Vol.1 を完走する

```bash
git status
git add configs/systems/tpy_bsn.json         scripts_work/mesa_healthcheck.sh         reports/vol1_capstone_report.md
git commit -m "Course 0 Vol.1 総仕上げ：TerraPay閾値定義とMesa死活監視スクリプトを追加"
git push -u origin feature/vol1-capstone-release
```

1. GitHub上で Pull Request を作成し、**`Files changed`** タブで3ファイルの差分（および `tmp_out/` や `.lock` ファイルが混入していないこと）をセルフレビューします。
2. 自分で **`Merge pull request`** を押して `main` へマージし、ターミナルで同期します。
   ```bash
   git checkout main
   git pull origin main
   ```

**Vol.1（Git・Linux・Docker基本動作編）完走おめでとうございます！**
次の **Vol.2（`vol2-logs-sql-alerting`）** では、いよいよ `TerraMart` のアプリログ読解と、2層データベース `Caldera`（`event_db` / `core_db`）のSQL調査・誤報も検知漏れもないアラート設計へ進みます！
