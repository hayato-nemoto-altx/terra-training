# 【Course 1 / Vol.1】Zabbix構築 ＆ Mesa アクション連携（全6コマ）

ようこそ！このフォルダ（`vol1-zabbix-monitoring/`）は、`terra-01-server-ops` の **第1巻（Vol.1）** です。

エンタープライズ・MSP現場の定番OSS監視基盤である **Zabbix（7.0 LTS 準拠）** を構築し、統合監視基盤 **`Mesa`（`msa`）** 開発環境ホスト群の監視登録、誤報を防ぐテンプレート＆トリガー設計、障害検知時に **`Mesa` 取込APIへ `zabbix_action` イベントを自動送信するカスタムアクションスクリプト実装**、さらに **Zabbix API（JSON-RPC 2.0）による計画メンテナンス自動化** までを一気通貫で習得します。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[ポート番号・Zabbix・Ansible・Shodan の超入門ガイド](../docs/01_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.1のゴールと Zabbix ➔ Mesa 連携フロー）](./00_intro/00_README.md)**
2. **座学編（手を動かす前に Zabbix の構造と API 連携を理解しよう）**
   - [2-1. Zabbix Server / Web / Agent のアーキテクチャと監視データフロー](./01_lecture/01_zabbix_architecture.md)
   - [2-2. ホスト・アイテム・トリガー・テンプレートの設計指針](./01_lecture/02_items_triggers_templates.md)
   - [2-3. アクションスクリプトによる Mesa 取込API連携と Zabbix API（JSON-RPC）](./01_lecture/03_action_scripts_and_jsonrpc.md)
3. **[環境準備編（Docker Compose またはローカル模擬デーモンの準備）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 30〜45分 × 全6コマ）**
   - [第1コマ：Dockerによる Zabbix Server / Web / DB 構築と初期セットアップ（約30分）](./03_hands-on/01_zabbix_server_setup.md)
   - [第2コマ：Zabbix を使った Mesa 開発環境（取込AP / Engine / DB）の監視登録（約35分）](./03_hands-on/02_monitor_mesa_dev_hosts.md)
   - [第3コマ：監視テンプレート作成とトリガー条件・復旧ヒステリシス設定（約35分）](./03_hands-on/03_trigger_tuning_and_templates.md)
   - [第4コマ：アクションスクリプトを設定し Mesa 開発環境へアラート（zabbix_action）を自動送信（約40分）](./03_hands-on/04_action_script_to_mesa_api.md)
   - [第5コマ：Zabbix API を用いたホスト一覧抽出と計画メンテナンス自動登録（約40分）](./03_hands-on/05_zabbix_api_automation.md)
   - [第6コマ：Vol.1 総仕上げ演習（新規監視対象ホスト追加と Mesa 発報テストPR完結）（約45分）](./03_hands-on/06_vol1_capstone_mission.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
