# 05_playground（Course 5 / Vol.2 ハンズオン資材一式）

このフォルダには、Course 5 / Vol.2（第1コマ〜第6コマ：最終総合演習）で使用する監視基盤自己監視スターター、商用障害スナップショット（`Mesa` ログ・`Raven` 通知ログ・`Caldera` 2層DB SQL）、`@platform-ops` 問い合わせスレッド、各種ドキュメントテンプレート、および Python 3 標準ライブラリのみで動作するクエリ・自動検査ツール一式が格納されています。

## 収録資材一覧

- `.env.example`：`.env` にコピーして使用するローカル検証用環境変数テンプレート
- `prod_incident_dump/`（第2・3・4コマの調査対象となる商用スナップショット）
  - `caldera_snapshot.sql`：`Caldera` 2層DB（`event_db.raw_events` ＆ `core_db.incidents`）の商用障害時点ダンプ
  - `mesa_ap_error.jsonl`：`Mesa` 取込APおよび判定エンジンの稼働・静観判定・パースエラーログ
  - `raven_notifier.jsonl`：`Raven` 自動通知ワーカーの外部 API（Twilio 架電・Redmine・Backlog・Slack）実行結果ログ
- `inquiry_threads/`
  - `platform_ops_inquiries.md`：第4コマで裏取り調査して回答を作成する `#ask-platform-ops` 宛の問い合わせ3件
- `templates/`
  - `backlog_investigation_report_template.md`：第3コマ用の Backlog 障害調査報告＆確認依頼記載テンプレート
  - `inquiry_reply_template.md`：第4コマ用の `@platform-ops` 問い合わせ回答テンプレート
  - `release_runbook_template.md`：第6コマ（最終総合演習・後編）用の Shodan 監査＆定量的切り戻し基準付き本番リリース手順書テンプレート
- `missions/vol2_capstone/`
  - `mission_brief.md`：第5・6コマ連続の最終総合演習（`TerraPay` 高速リレーサーバ本番新設＋`Raven` 失敗検知モニター導入＋本番 Runbook 作成）要件定義書
- `scripts/`（すべて Python 3 標準ライブラリのみで動作・外部 `pip install` 不要）
  - `self_watchdog_starter.py` ＆ `test_self_watchdog.py`：第1コマの自己監視 Watchdog 雛形と5シナリオ実動テストハーネス
  - `query_prod_dump.py`：`caldera_snapshot.sql` を内蔵 SQLite（`event_db` / `core_db` 2層スキーマ）にロードして `-q` / `-f` で自在に SQL 調査できるツール
  - `inspect_triage_and_inquiry.py`：第2・3・4・5コマおよび最終第6コマ（`--mode grand-finale`）の全成果物を一括検証するセルフチェッカー
