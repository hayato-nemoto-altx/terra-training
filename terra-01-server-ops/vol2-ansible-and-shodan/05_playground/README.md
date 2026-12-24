# 05_playground（Course 1 / Vol.2 ハンズオン資材一式）

このフォルダには、Course 1 / Vol.2（第1コマ〜第6コマ）で使用する Ansible 設定・Inventory スターター・Jinja2 テンプレート・Playbook スターター・Shodan 監査用グローバルIP台帳、および Python 3 標準ライブラリのみで動作する Ansible 冪等性シミュレータ・Shodan 露出監査ツール・自動検査スクリプト一式が格納されています。

## 収録資材一覧

- `.env.example`：`.env` にコピーして使用する環境変数サンプル（ダミー `DD_API_KEY` および `DD_SITE`）
- `docker-compose.yml`：Docker 利用可能環境向けの Ansible Control Node ＋ SSH ターゲット Ubuntu コンテナ群定義
- `ansible/`
  - `ansible.cfg`：SSH ホスト鍵確認やリトライファイル抑止などの標準 Ansible 設定
  - `inventories/dev.ini`：第1コマ改修用（ホスト不足・タグ変数欠落の初期 Inventory）
  - `files/robin_sync.sh`：第2コマ・第6コマで各ホストの `/opt/terra/bin/robin_sync.sh` へ配布する `flock` 制御付き `Robin` 連携スクリプト
  - `templates/zabbix_agent2.conf.j2`：第3コマ・第6コマで展開する Zabbix Agent2 設定テンプレート（内部 Zabbix Server IP 限定許可）
  - `templates/datadog.yaml.j2`：第3コマ・第6コマで展開する Datadog Agent 設定テンプレート（Terra 必須5共通タグ自動付与）
  - `playbooks/site_starter.yml`：第2コマ改修用（`shell:` 乱用により実行するたびに行が増殖する非冪等 Playbook）
  - `playbooks/firewall_insecure_starter.yml`：第5コマ改修用（`22`/`3306`/`10050` を `0.0.0.0/0` に全開放している危険な Playbook）
- `sample_data/`
  - `public_ip_inventory.json`：Terra および MSP 環境の保有グローバルIP台帳（RFC 5737 ドキュメント専用IP帯）
  - `mock_shodan_internetdb.json`：Shodan InternetDB API（`https://internetdb.shodan.io/{ip}`）互換の露出観測スナップショット
- `scripts/`（すべて Python 3 標準ライブラリのみで動作・外部 `pip install` 不要）
  - `_ansible_yaml_ini.py`：標準ライブラリのみで INI インベントリと Ansible Playbook YAML を解析する共通パーサ
  - `simulate_ansible_run.py`：アドホック `ping`、Playbook 実行、`.j2` テンプレート展開、`handlers` 起動、**2回連続実行による冪等性検証（`--check-idempotency`）**、および UFW 状態出力を行うシミュレータ
  - `check_shodan_and_ports.py`：Shodan 検索クエリ検証・InternetDB API 互換ポート露出監査・FW Playbook 適用後の公開管理ポートゼロ検証ツール（第4・5・6コマ）
  - `inspect_ansible_playbook.py`：第1・2・3・5コマおよび第6コマ（総仕上げ演習）を一括検査するセルフチェッカー
- `missions/vol2_capstone/`
  - `mission_brief.md`、`report_template.md`：第6コマの MSP 顧客 `MeridianTravel`（`flc-prd-gce01`）構築＆公開ポートゼロ監査ミッション要件定義書とレポート雛形
