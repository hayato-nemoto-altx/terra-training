# 第6コマ：Vol.2 総仕上げ演習（Otter パイプライン監視設計・Caldera 通知失敗SQL監査・PR完結）（約45分）

Vol.2 の集大成となる総仕上げミッションです！
水生生物ドメインのログ整形バッチ基盤 **`Otter`（`otr`）** の新規ログ監視＆通知設計と、2層データベース **`Caldera`（`cld`）** 上で外部通知に失敗している本番インシデントのSQL監査をセットで完遂しましょう。

---

## ミッション要件の確認

VS Codeで以下の2ファイルを開いて仕様を確認してください。
1. **総仕上げ演習 要件定義書**：`05_playground/missions/vol2_capstone/mission_brief.md`
2. **検証・監査レポート雛形**：`05_playground/missions/vol2_capstone/report_template.md`

---

## Step 1. 作業ブランチを作成し、対象ログと2層DBを事前調査する

```bash
git checkout main
git pull origin main
git checkout -b feature/vol2-capstone-release

mkdir -p monitors sql_work reports
cp 05_playground/missions/vol2_capstone/report_template.md reports/vol2_capstone_report.md
```

まずは `Otter`（`otr`）のバッチログ `05_playground/missions/vol2_capstone/otter_batch_logs.jsonl` にどんなログが入っているか、第1コマの `inspect_logs.py` で調査しましょう！

```bash
python3 05_playground/scripts/inspect_logs.py   --log 05_playground/missions/vol2_capstone/otter_batch_logs.jsonl   --env prd   --min-level ERROR   --show-records
```
本番（`prd`）のエラーの中に、リトライ途中のもの（`is_final_attempt: false`）、空ファイル到着時の正常スキップコード（`EMPTY_INPUT_SKIP`）、そして本当に検知すべき確定障害（`S3_READ_PERMISSION_DENIED` や `FATAL` の `SCHEMA_CORRUPTION_ABORT`）が含まれているのが見えてきます！

---

## Step 2. 3つの成果物を作成・検証する

`mission_brief.md` の仕様に沿って、以下の3ファイルを作成します。

### ① `Otter` ログ監視＆通知統合ルール：`monitors/otter_pipeline_monitor.json`
* `tenant: "terramart"`, `sys_code: "otr"`, `target_env: "prd"`、`include_levels: ["ERROR", "FATAL"]`、`require_final_attempt: true` とし、既知の正常スキップコード `"EMPTY_INPUT_SKIP"` を `exclude_error_codes` で除外（`include_error_codes` は空配列 `[]`）します。
* あわせて同じJSON内に通知定義（`notify_target`, `title_template`, `body_template`）を記載し、`{{severity}}`, `{{env}}`, `{{tenant}}`, `{{sys_code}}`, `{{host}}`, `{{value}}`（または `{{error_code}}`）と初動対応ステップを含めます。
* 作成後、評価ツールで誤報0・検知漏れ0を確かめます。
  ```bash
  python3 05_playground/scripts/evaluate_log_monitor.py     --rule monitors/otter_pipeline_monitor.json     --log 05_playground/missions/vol2_capstone/otter_batch_logs.jsonl
  ```

### ② `Caldera` 外部通知失敗インシデント監査SQL：`sql_work/caldera_failed_notify_audit.sql`
* `core_db.incidents i` と `event_db.raw_events r` を `i.source_raw_id = r.raw_id` で結合（`JOIN`）し、**本番環境（`i.env = 'prd'`）かつ通知失敗（`i.notify_state = 'FAILED'`）** になっているインシデントを抽出するSQLを作成します。
* 返却カラムは **`i.incident_id, i.tenant, i.sys_code, r.api_type, i.severity, i.occurrence_count, i.notify_state`** の7列（`ORDER BY i.occurrence_count DESC`）とし、`run_caldera_sql_sim.py -f sql_work/caldera_failed_notify_audit.sql` で動作確認します。

### ③ 検証・監査サマリーレポート：`reports/vol2_capstone_report.md`
* Step 1・Step 2 の実行結果をもとに、テンプレート内の `TODO:` をすべて自分の言葉で記入します。

---

## Step 3. 総合セルフチェッカーで全3成果物を一括検査する！

```bash
python3 05_playground/scripts/inspect_vol2_submission.py   --monitor monitors/otter_pipeline_monitor.json   --sql sql_work/caldera_failed_notify_audit.sql   --report reports/vol2_capstone_report.md
```

**`🎉 Course 0 / Vol.2 総仕上げ演習の全検査項目をクリアしました！`** と表示されれば合格です！

---

## Step 4. PRセルフレビュー＆セルフマージで Vol.2 を完走する

```bash
git status
git add monitors/otter_pipeline_monitor.json         sql_work/caldera_failed_notify_audit.sql         reports/vol2_capstone_report.md
git commit -m "Course 0 Vol.2 総仕上げ：Otterバッチ監視ルールとCaldera通知失敗監査SQLを追加"
git push -u origin feature/vol2-capstone-release
```

GitHub上で Pull Request を作成し、`Files changed` で差分をセルフレビューして `main` ブランチへマージ（その後 `git checkout main && git pull origin main`）してください。

**Vol.2（ログ読解・2層DB SQL・アラート設計編）完走おめでとうございます！**
次はいよいよ Course 0 の最終巻となる **Vol.3（`vol3-terraform-basics`：クラウド登録不要で学ぶ Terraform IaC の基本動作）** へ進みましょう！
