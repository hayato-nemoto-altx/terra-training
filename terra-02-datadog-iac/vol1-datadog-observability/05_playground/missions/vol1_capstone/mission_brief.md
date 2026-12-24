# Course 2 / Vol.1 総仕上げ演習：Cheetah 注文API Multi Alert モニター匿名化実装と Zenith ダッシュボード連携

## ミッション背景
`TerraMart` の注文受付API **`Cheetah`（システム：`cheetah` / 3文字コード：`cht`）** について、担当者が Datadog GUI 上で試作してエクスポートした生 JSON（`raw_exported_cheetah_monitor.json`）を引き取りました。
このままでは作成者の個人メールアドレスや組織固有ID（`id` / `org_id`）が残っており、さらに Simple Alert で `env:prd` 分離もされていません。これを **匿名化（サニタイズ）＆本番 Multi Alert 基準へ改修** し、第7コマで構築した **`Zenith` 埋め込み用統合ダッシュボード** と検証サマリーレポートを揃えて Pull Request を完結させてください。

---

## 作成・提出する3つの成果物と必須仕様

### 成果物①：匿名化・本番基準化済み `Cheetah` Multi Alert モニター JSON
- **ファイルパス**：`monitors/cheetah_order_capstone_monitor.json`
- **必須仕様**：
  1. **不要メタデータ・個人情報の完全除去**：`id`, `org_id`, `creator`, `created`, `modified`, `overall_state` キー、および `message` 内の個人メールアドレス（`@dev.operator.personal@...`）が1つも残っていないこと。
  2. **Multi Alert ＆ 本番クエリ設計**：
     - `query` に `env:prd` と `sys_code:cht` が含まれ、正常系エラー（`VALIDATION_400`, `COUPON_EXPIRED_422`）が除外されており、**`.by("host,error_code")`** による Multi Alert になっていること。
     - `name` に `{{host.name}}` と `{{error_code.name}}` が含まれていること。
  3. **条件分岐メッセージと Reference Table 連携**：
     - `message` に `{{#is_alert}}`、`{{#is_warning}}`、`{{#is_recovery}}` の3ブロックが含まれていること。
     - Reference Table で付与された `{{log.attributes.owner_team}}` と `{{log.attributes.runbook_id}}`、初動対応ステップ、および `@webhook-terra-canyon-prd` / `@platform-ops` 通知指定が含まれていること。
  4. **必須5共通タグと段階閾値**：
     - `tags` に `"tenant:terramart"`, `"system:cheetah"`, `"sys_code:cht"`, `"env:prd"`, `"managed_by:datadog_ui"` の5タグが揃っていること。
     - `options.thresholds` に `"critical": 5` と `"warning": 2` が設定されていること。

### 成果物②：`Zenith` 埋め込み用統合ダッシュボード JSON
- **ファイルパス**：`dashboards/zenith_terramart_status.json`
- **必須仕様**：第7コマで構築した `$tenant` / `$env` テンプレート変数および `Robin`（`sys_code:rbn`）の Custom Events / Metrics 連携ウィジェットを含むダッシュボード定義。

### 成果物③：総仕上げ検証レポート
- **ファイルパス**：`reports/vol1_capstone_report.md`（`report_template.md` をコピーして記入）
- **必須仕様**：テンプレート内の `TODO:` をすべて自分の言葉で記入し、全3セクションを完成させること。
