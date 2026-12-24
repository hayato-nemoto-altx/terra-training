# 【Course 1 / Vol.2】Ansible構成管理 ＆ Shodanセキュリティ監査（全6コマ）

ようこそ！このフォルダ（`vol2-ansible-and-shodan/`）は、`terra-01-server-ops`（Course 1）の後半巻となる **第2巻（Vol.2）** です。

Vol.1 では監視基盤 **Zabbix** を構築して `Mesa` 取込APIへアラート連携する仕組みを作りました。しかし実務の現場には、監視対象となる Ubuntu サーバ（AWS EC2 や GCP GCE）が何十台も存在します。1台ずつ SSH ログインして手でエージェントを入れたりファイアウォールを設定したりすると、必ず **「設定漏れ」や「管理ポート（22/3306/10050）のうっかり全世界公開」** という重大事故が起きます。

本巻では、**Ansible Playbook による複数 Linux サーバの冪等（べきとう）な一括構成管理・監視エージェント（Zabbix Agent ＆ Datadog Agent）配備** と、**Shodan を用いたグローバルIP・公開ポート露出監査とファイアウォール自動遮断** を一気通貫で習得します。

> [!TIP]
> **Ansible や Docker が導入できない制限PC環境でも100%完走できます！**
> 本物の Ansible CLI ＋ Docker Ubuntu コンテナ群で実行する標準手順に加え、Python 3 標準ライブラリのみで INI インベントリ・Playbook YAML・Jinja2 テンプレートを解析して冪等性（2回目の実行で `changed=0`）やファイアウォール状態を検証するシミュレータ（`simulate_ansible_run.py`）と Shodan 監査ツール（`check_shodan_and_ports.py`）を同梱しています。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[ポート番号・Zabbix・Ansible・Shodan の超入門ガイド](../docs/01_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.2のゴールとデプロイ＆外部露出監査の全体像）](./00_intro/00_README.md)**
2. **座学編（手を動かす前に押さえる構成管理と攻撃対象領域監査の原則）**
   - [2-1. Ansible とは？エージェントレス構成管理と冪等性（Idempotency）の原則](./01_lecture/01_ansible_idempotency_and_inventory.md)
   - [2-2. Inventory による環境分離・Playbook / Template / Handler 構文・シークレット保護](./01_lecture/02_playbook_roles_and_vault.md)
   - [2-3. Shodan の仕組みとグローバルIP・管理ポート非公開監査の重要性](./01_lecture/03_attack_surface_and_shodan.md)
3. **[環境準備編（Ansible CLI またはオフライン検証環境の準備）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 30〜45分 × 全6コマ）**
   - [第1コマ：デプロイ拠点から複数 Ubuntu ホストへの接続確認と Inventory 作成（約30分）](./03_hands-on/01_ansible_inventory_and_adhoc.md)
   - [第2コマ：Playbook の作成①（パッケージ管理・設定配布・Robin 定期ジョブ配備）（約35分）](./03_hands-on/02_playbook_base_and_robin_deploy.md)
   - [第3コマ：Playbook の作成②（Ubuntu ホスト群への Zabbix Agent ＆ Datadog Agent 一括導入）（約40分）](./03_hands-on/03_deploy_monitoring_agents.md)
   - [第4コマ：Shodan 検索クエリと InternetDB API による外部公開ポート露出調査（約35分）](./03_hands-on/04_shodan_exposure_audit.md)
   - [第5コマ：管理ポート（22/3306/10050）公開ミスの検知とファイアウォール遮断 Playbook 適用（約40分）](./03_hands-on/05_close_exposed_ports_with_ansible.md)
   - [第6コマ：Vol.2 総仕上げ演習（新規サーバ構築 Playbook 作成＋公開ポートゼロ監査PR完結）（約45分）](./03_hands-on/06_vol2_capstone_mission.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
