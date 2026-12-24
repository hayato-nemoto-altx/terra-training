# 第3コマ：【エラー調査②】Backlog チケットへの調査結果・暫定/恒久対策記載と確認依頼の作成（約35分）

第2コマで完璧な裏取り調査ができました。次はそれを社内・顧客担当ディレクターが管理している **Backlog 障害管理チケット（`PLAT-2048：AtlasCargo様 Redmine自動起票エラーの調査依頼`）** へ分かりやすく報告し、復旧作業を進めるための **確認依頼（意思決定事項）** を投げます！

---

## Step 1. 作業ブランチを切り、Backlog 調査報告テンプレートを準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/c5vol2-backlog-ticket-report

mkdir -p reports
cp 05_playground/templates/backlog_investigation_report_template.md reports/backlog_INC_investigation_report.md
```

VS Code で `reports/backlog_INC_investigation_report.md` を開いて構成を確認しましょう。座学③で学んだ **「5ブロック・フレームワーク（①結論サマリー、②定量的な影響範囲と対象ID、③ログ＆SQLエビデンス、④暫定復旧と恒久対策、⑤相手への確認依頼事項）」** になっています。

---

## Step 2. 第2コマの調査エビデンスに基づき Backlog チケット記載文を完成させる

`reports/backlog_INC_investigation_report.md` の `TODO:` をすべて解消し、以下の必須事実を漏れなく盛り込んだ実務水準のチケットコメントを作成して保存してください。

### 記載必須チェックポイント
1. **結論ファースト**：原因は `Mesa`/`Raven` の不具合ではなく、`AtlasCargo` 様側 Redmine（`redmine.atlascargo.example.com`）の90日ローテーションポリシーによる `terra-raven-bot` 用 **API キー有効期限切れ（`2026-12-24T01:00:00Z` 失効、`HTTP 401` / `REDMINE_API_KEY_EXPIRED`）** であること。また他テナントへの影響は一切なく、`critical` 2件に対する **Twilio 夜間自動電話架電と Slack 通知は正常に完了** していること（安心材料の提示！）。
2. **影響範囲の正確な数値とIDリスト**：
   - 未起票インシデント：**計 `4` 件（集約アラート回数 `19` 回）**
   - 全4件のIDと現在ステータス：`INC-20261224-0103`（`RESOLVED`）、`INC-20261224-0105`（`RESOLVED`）、`INC-20261224-0108`（`OPEN`）、`INC-20261224-0111`（`OPEN`）
3. **暫定対応・恒久対策**：
   - 暫定：新規 API キーを Secret Manager（環境変数）へ反映して疎通確認後、対象レコードを再起票バッチで連携。
   - 恒久：90日有効期限に対する事前ローテーションカレンダー／期限監視の追加と、`Raven` の `notify_state = 'FAILED'` 即時検知モニターの本番常設。
4. **顧客担当者（アカウントマネージャー）への確認依頼事項（2点）**：
   - **確認依頼①**：`AtlasCargo` 様側での `terra-raven-bot` 用 Redmine API キー再発行および安全な共有方法・予定時刻の確認。
   - **確認依頼②**：キー更新後の過去分リカバリ方針として、**「復旧済みの2件を含む全4件すべてを監査証跡用に再起票するか、現在も継続中（`OPEN`）の2件（`INC-20261224-0108`, `0111`）のみを起票するか」** の顧客意向確認。

---

## Step 3. チケット報告ライティング品質チェッカーを実行して PR マージ！

```bash
python3 05_playground/scripts/inspect_triage_and_inquiry.py   --mode backlog-report   --backlog-doc reports/backlog_INC_investigation_report.md
```

**`✅ PASS: Backlog 障害調査報告の定量エビデンス・対策・確認依頼事項すべて実務基準を満たしています！`** と表示されたら、コミット＆PRセルフマージを行います。

```bash
git status
git add reports/backlog_INC_investigation_report.md
git commit -m "Course 5 Vol.2 第3コマ：AtlasCargo Redmine連携エラーのBacklog調査報告と確認依頼を作成"
git push -u origin feature/c5vol2-backlog-ticket-report
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
