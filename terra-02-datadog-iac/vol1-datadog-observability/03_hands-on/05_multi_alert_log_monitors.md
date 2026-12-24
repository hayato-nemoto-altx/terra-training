# 第5コマ：Multi Alert と条件分岐テンプレートを使った Log Monitor 構築（約40分）

ログの構造化とエラーカタログ結合が完成したので、いよいよ **Datadog Log Monitor** を構築します！
第5コマでは、`TerraMart` 決済サービス `Bison`（`bsn`）の本番障害を対象に、続発障害のマスク事故を防ぐ **Multi Alert（`by host,error_code`）** と、Critical 時のみ境界検問 `Canyon` 経由で統合監視基盤 `Mesa` へ Webhook 発報する **条件分岐メッセージ（`{{#is_alert}}` / `{{#is_warning}}` / `{{#is_recovery}}`）** を設計します。

---

## Step 1. 作業ブランチを切り、Simple Alert スターターの欠陥を検査ツールで確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol1-multi-alert-monitor

mkdir -p monitors
cp 05_playground/sample_data/monitor_simple_broken.json monitors/bison_multi_alert_monitor.json
```

まずは初期ファイルに対してモニター検証ツール `sanitize_and_validate_monitor.py` を走らせてみましょう！

```bash
python3 05_playground/scripts/sanitize_and_validate_monitor.py   --input monitors/bison_multi_alert_monitor.json   --check-only
```

初期定義の問題点が一覧表示されました。
1. クエリに `env:prd` がなく、`by {host,error_code}` のグループ化もない **Simple Alert** になっている（1号機発報中に2号機の別障害がマスクされる）。
2. Warning と Critical の通知先が分かれておらず、ちょっと警告が出ただけで毎回本番 Webhook が鳴ってしまう。
3. Terra 必須5共通タグがモニターの `tags` に揃っていない。

---

## Step 2. Multi Alert ＋ 条件分岐通知 ＋ Reference Table 属性埋め込みモニターを完成させる

VS Code で `monitors/bison_multi_alert_monitor.json` を開き、Datadog 標準の Monitor JSON フォーマットに準拠した以下の定義に書き換えて保存しましょう。

```json
{
  "name": "[TerraMart][bsn] Bison 決済GWエラー急増 ({{host.name}} / {{error_code.name}})",
  "type": "log alert",
  "query": "logs("env:prd sys_code:bsn status:(error OR critical) -error_code:(OK_200 OR VALIDATION_400)").index("*").rollup("count").by("host,error_code").last("5m") >= 5",
  "message": "{{#is_alert}}
🚨 [CRITICAL][prd] TerraMart Bison 決済確定障害を検知しました！
・対象ホスト: {{host.name}}
・エラーコード: {{error_code.name}} (直近5分間: {{value}} 件 / 閾値: {{threshold}} 件)
・担当チーム / 手順書: {{log.attributes.owner_team}} / {{log.attributes.runbook_id}}
・想定影響: {{log.attributes.customer_impact}}

■ 初動対応ステップ
1. 手順書 {{log.attributes.runbook_id}} を開き、{{host.name}} の外部決済GW疎通およびDB接続プールを確認してください。
2. 統合監視基盤 Mesa へ自動連携します: @webhook-terra-canyon-prd @platform-ops
{{/is_alert}}
{{#is_warning}}
⚠️ [WARNING][prd] Bison エラー予兆検知: host={{host.name}} code={{error_code.name}} ({{value}} 件)。状況推移を監視してください: #alert-terramart-sre
{{/is_warning}}
{{#is_recovery}}
✅ [RESOLVED][prd] Bison エラーが復旧しました: host={{host.name}} code={{error_code.name}} @webhook-terra-canyon-prd #alert-terramart-sre
{{/is_recovery}}",
  "tags": [
    "tenant:terramart",
    "system:bison",
    "sys_code:bsn",
    "env:prd",
    "managed_by:datadog_ui"
  ],
  "options": {
    "enable_logs_sample": true,
    "notify_no_data": false,
    "renotify_interval": 30,
    "thresholds": {
      "critical": 5,
      "warning": 2
    }
  }
}
```

### この Monitor 設計の注目ポイント
* **`.by("host,error_code")`**：これにより自動的に **Multi Alert** モードになり、タイトルの `{{host.name}}` と `{{error_code.name}}` が発報単位ごとに展開されます。
* **通知先の精密制御**：`{{#is_warning}}` の段階ではチャット（`#alert-terramart-sre`）のみへ予兆を知らせ、`{{#is_alert}}`（5件以上）に到達したときと `{{#is_recovery}}`（復旧時）だけ `@webhook-terra-canyon-prd` をメンションして統合監視基盤 `Mesa` へ `datadog_webhook` イベントを飛ばしています！

---

## Step 3. バリデーション検査を通して PR セルフマージする

```bash
python3 05_playground/scripts/sanitize_and_validate_monitor.py   --input monitors/bison_multi_alert_monitor.json   --check-only
```
`✅ PASS` を確認したらコミット＆プッシュし、PR セルフマージを行います（実トライアル環境をお持ちの方は Datadog Web 画面の `Monitors ➔ New Monitor ➔ Import Monitor from JSON` にこの JSON を貼り付けると一発で本物のモニターとしてプレビュー・保存できます！）。

```bash
git status
git add monitors/bison_multi_alert_monitor.json
git commit -m "Course 2 Vol.1 第5コマ：Bison Multi Alert モニターと条件分岐通知テンプレートを実装"
git push -u origin feature/c2vol1-multi-alert-monitor
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
