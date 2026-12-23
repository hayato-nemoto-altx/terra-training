# 05_playground（Course 0 / Vol.1 ハンズオン資材一式）

このフォルダには、Course 0 / Vol.1（第1コマ〜第6コマ）で使用するサンプル設定ファイル、ミニチュア `Mesa` コンテナ構成、模擬Linux障害ラボ、定期連携 `Robin` スタータースクリプト、および自動検証ツールが格納されています。

## 収録資材一覧

- `sample_configs/`
  - `services.json`：第1コマで `configs/services.json` にコピーして編集する `TerraMart` サービス台帳
  - `common_thresholds.json`：第2コマの1人2役コンフリクト演習で使用する共通閾値定義
- `docker-compose.yml` ＆ `mini_mesa/mesa_stack_app.py`
  - 第3コマで起動するミニチュア統合監視基盤（`msa-dev-eap01` / `cld-dev-db01` / `mock-external-sink`）。Docker未導入環境向けのローカルマルチポート起動モード（`--role local-all --daemon`）も内蔵しています。
- `triage_lab/`
  - `setup_linux_trouble.py` ＆ `broken_mesa_worker.sh`：第4コマの模擬Linux障害ラボ（巨大未ローテートログ・ポート18090競合プロセス・設定ファイル不備）の発生ツールと復旧検証スクリプト
- `scripts/`
  - `robin_sync_starter.sh`：第5コマで改修する定期連携 `Robin` の初期シェルスクリプト（`flock` と Slack退避が未実装の状態）
  - `test_robin_sync.py`：第5コマの `robin_sync.sh` を3シナリオ（正常送信・多重起動ブロック・API 503障害時のSlackフォールバック）で実動検査するテストハーネス
  - `inspect_vol1_submission.py`：第6コマ（Vol.1 総仕上げ演習）の全3成果物を構文・実動テスト・機密保護の観点で一括検査するセルフチェッカー
- `missions/vol1_capstone/`
  - `mission_brief.md` ＆ `report_template.md`：第6コマの要件定義書と検証サマリーレポート雛形
