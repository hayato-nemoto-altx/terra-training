# 第8コマ：Vol.1 総仕上げ演習（Monitor JSON エクスポート・匿名化検査・PR完結）（約45分）

Course 2 / Vol.1（全8コマ）の総仕上げミッションです！

実務で Datadog Web GUI 上で試行錯誤して作った Monitor を `Export Monitor JSON` で書き出すと、その JSON の中には **作成した個人のメールアドレス（`creator.email` / `creator.handle`）や組織内部の固有ID（`id`, `org_id`）、うっかりテスト中に入れた個人宛メンション** がそのまま含まれています。これを無加工で Git リポジトリへコミットするのは情報管理違反になります。

第8コマでは、GUI からエクスポートされた直後の「汚れた `Cheetah`（`cht`）注文APIモニター生 JSON」を匿名化（サニタイズ）しつつ、**Multi Alert・条件分岐通知・Reference Table 変数・Terra 必須5タグ** を満たす本番基準へ仕上げ、第7コマの `Zenith` ダッシュボードと検証レポートを添えて Pull Request を完結させます！

---

## ミッション要件の確認

VS Code で以下の2ファイルを開いて仕様を確認してください。
1. **総仕上げ演習 要件定義書**：`05_playground/missions/vol1_capstone/mission_brief.md`
2. **検証サマリーレポート雛形**：`05_playground/missions/vol1_capstone/report_template.md`

---

## Step 1. 作業ブランチを切り、生エクスポート JSON をサニタイズ（匿名化）する

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol1-capstone-release

mkdir -p monitors dashboards reports
cp 05_playground/missions/vol1_capstone/report_template.md reports/vol1_capstone_report.md
```

まずは `05_playground/missions/vol1_capstone/raw_exported_cheetah_monitor.json` の中身を見てみましょう。
`"id": 14928374`, `"org_id": 991234`, `"creator": {"email": "dev.operator.personal@corp-internal.test", ...}` といったエクスポートノイズが入っているほか、クエリが Simple Alert になっており、`env:prd` 絞り込みや条件分岐通知も不足しています。

最初に同梱の `sanitize_and_validate_monitor.py` の **`--output`（自動サニタイズ機能）** を使って不要なメタデータ（`id`, `org_id`, `creator`, `created`, `modified` 等）を一括除去して `monitors/cheetah_order_capstone_monitor.json` へ書き出します！

```bash
python3 05_playground/scripts/sanitize_and_validate_monitor.py   --input 05_playground/missions/vol1_capstone/raw_exported_cheetah_monitor.json   --output monitors/cheetah_order_capstone_monitor.json || true
```
（※不要メタデータの除去は完了しますが、まだ中身が Simple Alert で個人メールメンションも残っているため検査エラーが表示されます。これを次の Step 2 で本番品質に仕上げます！）

---

## Step 2. 3つの成果物を本番基準へ仕上げる

`mission_brief.md` の仕様に沿って、以下の3点を完成させます。

### ① 匿名化＆Multi Alert 化済み `Cheetah` 注文APIモニター：`monitors/cheetah_order_capstone_monitor.json`
VS Code で `monitors/cheetah_order_capstone_monitor.json` を開き、以下の要件をすべて満たすように編集して保存します。
* `name`：`"[TerraMart][cht] Cheetah 注文受付API確定障害 ({{host.name}} / {{error_code.name}})"`
* `query`：`env:prd` かつ `sys_code:cht` に絞り、正常系エラー `VALIDATION_400` / `COUPON_EXPIRED_422` を除外し、**`.by("host,error_code")`** で Multi Alert 化する（例：`logs("env:prd sys_code:cht status:(error OR critical) -error_code:(VALIDATION_400 OR COUPON_EXPIRED_422)").index("*").rollup("count").by("host,error_code").last("5m") >= 5`）。
* `message`：本文中に残っている個人メールメンション（`@dev.operator...`）を削除し、`{{#is_alert}}` / `{{#is_warning}}` / `{{#is_recovery}}` の3分岐、Reference Table 属性（`{{log.attributes.owner_team}}`, `{{log.attributes.runbook_id}}`）、初動ステップ、および Critical/Recovery 時の `@webhook-terra-canyon-prd` / `@platform-ops` 通知を記述する。
* `tags`：必須5共通タグ（`"tenant:terramart"`, `"system:cheetah"`, `"sys_code:cht"`, `"env:prd"`, `"managed_by:datadog_ui"`）を揃える。
* `options.thresholds`：`"critical": 5`, `"warning": 2`。

単体チェックを通して合格を確認しましょう！
```bash
python3 05_playground/scripts/sanitize_and_validate_monitor.py   --input monitors/cheetah_order_capstone_monitor.json   --check-only
```

### ② `Zenith` 埋め込み用統合ダッシュボード：`dashboards/zenith_terramart_status.json`
* 第7コマで作成・マージ済みのダッシュボード JSON がそのまま配置されていることを確認します。

### ③ 総仕上げ検証レポート：`reports/vol1_capstone_report.md`
* テンプレート内の `TODO:` をすべて自分の言葉で記入します。

---

## Step 3. 総仕上げ一括セルフチェッカーを実行する！

```bash
python3 05_playground/scripts/inspect_c2vol1_submission.py   --monitor monitors/cheetah_order_capstone_monitor.json   --dashboard dashboards/zenith_terramart_status.json   --report reports/vol1_capstone_report.md
```

**`🎉 Course 2 / Vol.1 総仕上げ演習の全検査項目をクリアしました！`** と表示されれば完全合格です！

---

## Step 4. PR セルフレビュー＆セルフマージで Vol.1 を完走する！

```bash
git status
git add monitors/cheetah_order_capstone_monitor.json         dashboards/zenith_terramart_status.json         reports/vol1_capstone_report.md
git commit -m "Course 2 Vol.1 総仕上げ：Cheetah Multi Alert モニター匿名化実装と Zenith ダッシュボード連携を完了"
git push -u origin feature/c2vol1-capstone-release
```

GitHub 上で Pull Request を作成し、`Files changed` タブで `.env`（`DD_API_KEY`）や `creator` 個人情報、`tmp_out/` が一切含まれていないことをセルフレビューしてから `main` へマージ（その後 `git checkout main && git pull origin main`）してください。

**Course 2 / Vol.1（全8コマ）完走おめでとうございます！**
次の **Vol.2（`vol2-terraform-datadog-ops`）** では、無料トライアル期間をそのまま活かして **Application Key** を発行し、本巻で理解した **Monitor・Log Pipeline・`Canyon` 署名付き Webhook・`Zenith` Dashboard のすべてを Terraform（Datadog Provider v4）でコード管理・ドリフト解消・チーム運用する実戦編** へ突入します！
