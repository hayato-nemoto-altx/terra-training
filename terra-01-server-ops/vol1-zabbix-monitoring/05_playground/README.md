# 05_playground（Course 1 / Vol.1 ハンズオン資材一式）

このフォルダには、Course 1 / Vol.1（第1コマ〜第6コマ）で使用する Zabbix 7.0 LTS Docker Compose 定義、スターター設定JSON、アクションスクリプト雛形、および Python 3 標準ライブラリのみで動作する `Mesa` 模擬受口・Zabbix 7.0 JSON-RPC エミュレータ・自動検査ツール一式が格納されています。

## 収録資材一覧

- `.env.example`：`.env` にコピーして使用する環境変数サンプル（`ZABBIX_WEBHOOK_SECRET`、`ZABBIX_USER`、`ZABBIX_PASSWORD` 等）
- `docker-compose.yml`：Zabbix 7.0 LTS（MySQL 8.0 / Zabbix Server / Zabbix Web / Agent2 × 3ホスト）＋ `mock-mesa-receiver` コンテナ構成定義
- `sample_configs/`
  - `mesa_hosts_starter.json`：第2コマ改修用（ホスト不足・ポート番号誤りを含む初期ホスト定義）
  - `tmpl_noisy_starter.json`：第3コマ改修用（単発 `last()` 判定・復旧条件なし・`nodata` 欠落の初期テンプレート）
  - `cpu_and_nodata_metrics.jsonl`：第3コマのトリガー評価シミュレーション用時系列データ（単発スパイク・高負荷継続・通信途絶を含む）
- `action_scripts/`
  - `send_to_mesa.sh`：第4コマ改修用（User-Agent不備・HMAC署名欠落・復旧ステータス固定・生文字列JSON結合のバグを含む初期アクションスクリプト）
- `scripts/`（すべて Python 3 標準ライブラリのみで動作）
  - `mock_mesa_receiver.py`：`Canyon` 検問（User-Agent ＆ `X-Terra-Signature` HMAC-SHA256）を備えた `Mesa` 取込API受口（`:18081`）。`--with-mock-zabbix-api` 指定時は Docker なし環境向けに Zabbix 7.0 JSON-RPC 2.0 互換サーバ（`:18080`）も同時起動します。
  - `evaluate_zabbix_triggers.py`：テンプレートのトリガー条件式・復旧ヒステリシス・`nodata` 途絶検知を時系列検証するシミュレータ（第3コマ）
  - `test_action_to_mesa.py`：`send_to_mesa.sh` を4シナリオ（発報・復旧・特殊文字エスケープ・不正署名拒否）で実動テストするハーネス（第4コマ）
  - `zabbix_api_starter.py`：第5コマ改修用（Zabbix 7.0 で廃止された `"auth"` ボディパラメータを使っている初期 CLI スクリプト）
  - `inspect_zabbix_config.py`：第1・2・3・5コマおよび第6コマ（総仕上げ演習）の構成定義・E2E連携を一括検査するセルフチェッカー
- `missions/vol1_capstone/`
  - `mission_brief.md`、`report_template.md`：第6コマの MSP 顧客 `AtlasCargo`（`flc-prd-wrk01`）監視追加＆`Mesa` 発報連携ミッション要件定義書とレポート雛形
