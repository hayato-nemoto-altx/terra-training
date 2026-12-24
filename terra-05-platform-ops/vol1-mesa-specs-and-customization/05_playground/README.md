# 05_playground（Course 5 / Vol.1 ハンズオン資材一式）

このフォルダには、Course 5 / Vol.1（第1コマ〜第6コマ）で使用する模擬商用プラットフォーム（`Mesa` 取込AP・判定エンジン・`Canyon`/`Raven` 境界検問・`Zenith` 障害報取込）のアプリコード、Redmine / Backlog チケット起票テンプレート雛形、および Python 3 標準ライブラリのみで動作する統合テストスイートが格納されています。

## 収録資材一覧

- `.env.example`：`.env` にコピーして使用するローカル検証用署名シークレット（`TERRA_INGEST_HMAC_SECRET`、`TWILIO_AUTH_TOKEN`）
- `docker-compose.yml`：Docker 利用可能環境向けの `Mesa` 模擬コンテナ起動定義
- `mesa_app/`
  - `ingest_api.py`：全4種 `api_type` を共通スキーマで受け取り `Caldera` 第1層（`raw_events`）へ格納する取込AP実装
  - `judge_engine.py`：第1コマで動作確認し、第5コマで「`warning ➔ critical` 重要度エスカレーション突破」機能を追加改修する判定エンジン本体
  - `canyon_guard_starter.py`：第2コマ改修用（IP CIDR 制限・UA検問・`X-Twilio-Signature` が未実装の初期検問モジュール）
  - `zenith_report_ingestor_starter.py`：第4コマ改修用（続報・復旧報で重複行が作られステータスが `RESOLVED` にならない初期障害報インジェスタ）
  - `test_judge_regression_starter.py`：第5コマでエスカレーション＆格下げ防止テストケースを追加する `unittest` 自動回帰テスト雛形
- `templates/`
  - `redmine_default.json`：第3コマで `AtlasCargo`（`atc`）向け Redmine テンプレートを作成する際の標準リファレンス雛形
  - `backlog_default.json`：第3コマ・第6コマで `MeridianTravel`（`mrd`）・`TerraStay`（`tst`）向け Backlog テンプレートを作成する際の標準リファレンス雛形
- `scripts/`（すべて Python 3 標準ライブラリのみで動作・外部 `pip install` 不要）
  - `test_mesa_pipeline.py`：第1〜5コマの各モード（`smoke` / `explore` / `verify-catalog` / `guard` / `templates` / `zenith` / `engine`）を実行・採点する統合テストハーネス
  - `inspect_c5vol1_submission.py`：第6コマ（Vol.1 総仕上げ演習）の全成果物をフルパイプライン結合検査するセルフチェッカー
- `missions/vol1_capstone/`
  - `mission_brief.md`, `report_template.md`：第6コマの新規テナント `TerraStay`（`tst`）オンボーディング＆改修コード PR 完結ミッション要件とレポート雛形
