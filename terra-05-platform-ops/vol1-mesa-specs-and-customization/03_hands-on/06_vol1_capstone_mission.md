# 第6コマ：Vol.1 総仕上げ演習（新規テナント TerraStay 通知ルール追加＆Mesa 改修コードのPR完結）（約45分）

Course 5 / Vol.1 の集大成となる総仕上げミッションです！

自社グループの宿泊・旅行予約サービス **`TerraStay`（テナント：`terrastay` / 3文字コード：`tst`）** が新たに統合監視基盤 `Mesa` へオンボーディングされることになりました。
これまで第1〜5コマで実装してきた **`Canyon` 検問モジュール・改修済み `Mesa` 判定エンジン（重要度エスカレーション対応）・回帰テスト・`Zenith` 障害報インジェスタ** に加え、**`TerraStay` 向けの Backlog 自動起票テンプレートと `Raven` ルーティング登録** を行い、入口（`Canyon`）から出口（`Raven` 起票＆架電・`Zenith` 掲載）までのフルパイプライン結合テストをパスさせて Pull Request を完結させましょう！

---

## ミッション要件の確認

VS Code で以下の2ファイルを開いて仕様を確認してください。
1. **総仕上げ演習 要件定義書**：`05_playground/missions/vol1_capstone/mission_brief.md`
2. **基盤改修・オンボーディング検証レポート雛形**：`05_playground/missions/vol1_capstone/report_template.md`

---

## Step 1. 作業ブランチを切り、レポート雛形を準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/c5vol1-capstone-terrastay

mkdir -p templates_work configs reports
cp 05_playground/missions/vol1_capstone/report_template.md reports/vol1_capstone_report.md
```

---

## Step 2. `TerraStay`（`tst`）用 Backlog テンプレート作成と `Raven` ルーティング追加を行う

### ① `templates_work/backlog_terrastay.json` の新規作成
* `target_itsm`: `"backlog"`, `endpoint_path`: `"/api/v2/issues"`, `tenant`: `"terrastay"`
* `priority_name_map`: `{"critical": "高", "warning": "中", "info": "低"}`
* `issue_payload_template`: `projectKey` を **`"TST_SRE"`**、`issueTypeName` を **`"インシデント"`** とし、`summary` と `description` に必須情報（`{{incident_id}}`, `{{severity}}`, `{{env}}`, `{{tenant}}`, `{{system}}`, `{{sys_code}}`, `{{host}}`, `{{api_type}}`, `{{title}}`, `{{message}}`, `{{occurred_at}}`）を展開します。

```bash
cat << 'EOF' > templates_work/backlog_terrastay.json
{
  "target_itsm": "backlog",
  "endpoint_path": "/api/v2/issues",
  "tenant": "terrastay",
  "priority_name_map": {
    "critical": "高",
    "warning": "中",
    "info": "低"
  },
  "issue_payload_template": {
    "projectKey": "TST_SRE",
    "issueTypeName": "インシデント",
    "summary": "[{{severity}}][{{env}}][TerraStay] {{sys_code}} ({{host}}) - {{title}}",
    "description": "### TerraStay 自動検知インシデント (Mesa / Raven 連携)
* **インシデントID**: {{incident_id}}
* **発生時刻(UTC)**: {{occurred_at}}
* **テナント / システム**: {{tenant}} / {{system}} (`{{sys_code}}`)
* **対象ホスト / 環境**: `{{host}}` (`{{env}}`)
* **検知経路**: `{{api_type}}`

### アラート内容
{{message}}

### 初動対応
宿泊予約APIおよび決済連携のエラーレートを確認し、顧客影響がある場合は Zenith 障害報を発信してください。"
  }
}
EOF
```

### ② `configs/raven_tenant_routing.json` への `"terrastay"` エントリ追加
第3コマで作成した `configs/raven_tenant_routing.json` の `"tenants"` マップ内に、4つ目のテナントとして `"terrastay"` を追加して保存します。
* `"tenant_code": "tst"`
* `"ticket_system": "backlog"`
* `"template_file": "templates_work/backlog_terrastay.json"`
* `"night_auto_call_on_critical": true`
* `"slack_channel": "#alert-terrastay-sre"`

### ③ 検証サマリーレポート `reports/vol1_capstone_report.md` の記入
テンプレート内の `TODO:` をすべて自分の言葉で記入して完成させます。

---

## Step 3. Vol.1 フルパイプライン結合セルフチェッカーを実行する！

以下のコマンドを実行すると、第1〜6コマで作成した全モジュール（仕様台帳・`Canyon`/`Raven` 検問・3社分の Redmine/Backlog 起票テンプレ・`Zenith` 障害報 Upsert・改修済み `Mesa` 判定エンジン＆`unittest` 回帰テスト・レポート）が一括で結合テストされます！

```bash
python3 05_playground/scripts/inspect_c5vol1_submission.py   --catalog configs/mesa_feature_matrix.json   --guard-file mesa_work/canyon_guard.py   --routing configs/raven_tenant_routing.json   --zenith-file mesa_work/zenith_report_ingestor.py   --engine-file mesa_work/judge_engine.py   --test-file mesa_work/test_judge_regression.py   --report reports/vol1_capstone_report.md
```

**`🎉 Course 5 / Vol.1 総仕上げ演習の全検査項目をクリアしました！`** と表示されれば完全合格です！

---

## Step 4. PR セルフレビュー＆セルフマージで Vol.1 を完走する！

```bash
git status
git add configs/mesa_feature_matrix.json         configs/raven_tenant_routing.json         templates_work/*.json         mesa_work/*.py         reports/vol1_capstone_report.md
git commit -m "Course 5 Vol.1 総仕上げ：TerraStay通知ルール追加とMesa/Canyon/Raven/Zenith結合検証を完了"
git push -u origin feature/c5vol1-capstone-terrastay
```

GitHub 上で Pull Request を作成し、`Files changed` タブで `.env` や一時 DB ファイルが混入していないことをセルフレビューして `main` へマージ（その後 `git checkout main && git pull origin main`）してください。

**Course 5 / Vol.1（Mesa 仕様深掘り・外部連携依頼作業・機能改修編）完走おめでとうございます！**
次はいよいよ **Terra 演習エコシステム全83コマのグランドフィナーレ** となる **Course 5 / Vol.2（`vol2-production-triage-and-inquiries`：自己監視・商用エラー調査＆Backlogチケット記載・`@platform-ops` 問い合わせ対応・本番変更リリース総合演習）** へ進みましょう！
