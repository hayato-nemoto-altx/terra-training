# 第3コマ：【依頼作業】AtlasCargo 向け Redmine テンプレ ＆ MeridianTravel 向け Backlog テンプレ追加対応（約40分）

基盤技術チーム（`@platform-ops`）に、MSP サービス導入担当から2件の定型依頼チケットが届きました！

1. **依頼①：`AtlasCargo`（テナント：`atlascargo` / コード：`atc`）向け Redmine 自動起票テンプレート追加**
   - Redmine プロジェクト識別子：`"atc-infra-ops"`、`tracker_id`: `1`（障害対応）
   - 重要度に応じた優先度マッピング：`critical` ➔ `5`（即時）、`warning` ➔ `3`（通常）
   - 件名に `[{{severity}}][{{env}}]`・ホスト名・タイトルを含め、本文にインシデントID・発生時刻・対象システム・メッセージ・一次確認項目、さらにカスタムフィールド（`sys_code`, `host`）を格納する。
2. **依頼②：`MeridianTravel`（テナント：`meridiantravel` / コード：`mrd`）向け Backlog 自動起票テンプレート追加**
   - Backlog `projectKey`: `"MRD_OPS"`、`issueTypeName`: `"障害対応"`
   - 重要度マッピング：`critical` ➔ `"高"`、`warning` ➔ `"中"`
   - `summary`（件名）と Markdown 形式の `description`（本文）を展開する。

第3コマでは、両テンプレートと `Raven` のテナント振り分け定義を整備し、擬似 ITSM API テストで起票ペイロードを検証します！

---

## Step 1. 作業ブランチを切り、デフォルト雛形を確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c5vol1-itsm-templates

mkdir -p templates_work configs
cat 05_playground/templates/redmine_default.json
cat 05_playground/templates/backlog_default.json
```

---

## Step 2. `AtlasCargo` 用 Redmine テンプレと `MeridianTravel` 用 Backlog テンプレを作成する

まず **`templates_work/redmine_atlascargo.json`** を作成します（タイポによる未展開変数 `{{...}}` が残らないよう標準変数名を正確に使います）。

```bash
cat << 'EOF' > templates_work/redmine_atlascargo.json
{
  "target_itsm": "redmine",
  "endpoint_path": "/issues.json",
  "tenant": "atlascargo",
  "priority_id_map": {
    "critical": 5,
    "warning": 3,
    "info": 2
  },
  "issue_payload_template": {
    "project_id": "atc-infra-ops",
    "tracker_id": 1,
    "subject": "[{{severity}}][{{env}}][AtlasCargo] {{host}}: {{title}}",
    "description": "## 自動検知インシデント概要 (Mesa / Raven 自動起票)
- インシデントID: {{incident_id}}
- 発生時刻(UTC): {{occurred_at}}
- テナント / システム: {{tenant}} / {{system}} ({{sys_code}})
- 対象ホスト: {{host}} (環境: {{env}})
- 検知経路(api_type): {{api_type}}

## アラート詳細メッセージ
{{message}}

## 一次確認依頼
対象サーバの稼働状態および直近の変更有無をご確認ください。",
    "custom_fields": [
      {
        "id": 101,
        "name": "sys_code",
        "value": "{{sys_code}}"
      },
      {
        "id": 102,
        "name": "target_host",
        "value": "{{host}}"
      }
    ]
  }
}
EOF
```

続けて **`templates_work/backlog_meridiantravel.json`** を作成します。

```bash
cat << 'EOF' > templates_work/backlog_meridiantravel.json
{
  "target_itsm": "backlog",
  "endpoint_path": "/api/v2/issues",
  "tenant": "meridiantravel",
  "priority_name_map": {
    "critical": "高",
    "warning": "中",
    "info": "低"
  },
  "issue_payload_template": {
    "projectKey": "MRD_OPS",
    "issueTypeName": "障害対応",
    "summary": "[{{severity}}][{{env}}][MeridianTravel] {{sys_code}} ({{host}}) - {{title}}",
    "description": "### Mesa 統合監視 自動起票チケット
* **インシデント番号**: {{incident_id}}
* **発生日時**: {{occurred_at}}
* **システム / ホスト**: {{system}} (`{{sys_code}}`) / `{{host}}` (`{{env}}`)
* **監視経路**: `{{api_type}}`

### 検知内容
{{message}}

### 対応フロー
調査結果および暫定・恒久対策を本 Backlog 課題のコメントへ記載してください。"
  }
}
EOF
```

さらに、`Raven` がテナント名を見てどのテンプレートと架電ポリシーを使うかを決めるルーティング設定 **`configs/raven_tenant_routing.json`** を作成します。

```bash
cat << 'EOF' > configs/raven_tenant_routing.json
{
  "tenants": {
    "terramart": {
      "tenant_code": "tmr",
      "ticket_system": "zenith_and_slack",
      "template_file": null,
      "night_auto_call_on_critical": true,
      "slack_channel": "#alert-terramart-sre"
    },
    "atlascargo": {
      "tenant_code": "atc",
      "ticket_system": "redmine",
      "template_file": "templates_work/redmine_atlascargo.json",
      "night_auto_call_on_critical": true,
      "slack_channel": "#msp-atlascargo-ops"
    },
    "meridiantravel": {
      "tenant_code": "mrd",
      "ticket_system": "backlog",
      "template_file": "templates_work/backlog_meridiantravel.json",
      "night_auto_call_on_critical": true,
      "slack_channel": "#msp-meridiantravel-ops"
    }
  }
}
EOF
```

---

## Step 3. 擬似 Redmine / Backlog API への起票レンダリングテストを実行して PR マージ！

```bash
python3 05_playground/scripts/test_mesa_pipeline.py   --mode templates   --routing configs/raven_tenant_routing.json
```

展開後の Redmine JSON（`priority_id: 5`）と Backlog JSON（`priorityName: "高"`）がプレビュー表示され、未展開変数 `{{...}}` がゼロであることが確認されて `✅ PASS` となりました！

```bash
git status
git add templates_work/redmine_atlascargo.json         templates_work/backlog_meridiantravel.json         configs/raven_tenant_routing.json
git commit -m "Course 5 Vol.1 第3コマ：AtlasCargo向けRedmineおよびMeridianTravel向けBacklog起票テンプレを追加"
git push -u origin feature/c5vol1-itsm-templates
```
（※マージ後、`git checkout main && git pull origin main` で同期します。第6コマの総仕上げでこのルーティング表に `TerraStay` をさらに追加します！）
