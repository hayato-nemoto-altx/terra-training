# 【Course 2 / Vol.1】Datadog Agent・ログパイプライン・統合ダッシュボード構築（全8コマ）

ようこそ！このフォルダ（`vol1-datadog-observability/`）は、`terra-02-datadog-iac` の **第1巻（Vol.1）** です。

次巻（Vol.2）で Terraform による監視のコード化（IaC）へ進む前に、まずは **Datadog 本体の仕組み（Agent・Log Pipeline・Reference Tables・Multi Alert・Downtime・Custom Events・Dashboard）** を自分の手で動かして解像度高く理解します。ここで作った設定やエクスポート JSON が、そのまま次巻の Terraform コード化の設計図になります。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[Datadog・ログ構造化・Webhook・ドリフト の超入門ガイド](../docs/01_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.1のゴールと8コマの全体ストーリー）](./00_intro/00_README.md)**
2. **座学編（手を動かす前に Datadog のデータモデルを掴もう）**
   - [2-1. Datadog Agent の構造と Terra 共通タグ（tenant/system/sys_code/env）設計](./01_lecture/01_datadog_agent_and_tags.md)
   - [2-2. Log Pipeline（Grok / Remapper）と Reference Tables による情報付与](./01_lecture/02_log_pipelines_and_enrichment.md)
   - [2-3. Multi Alert・Downtime 設計と Custom Events による Zenith ダッシュボード連携](./01_lecture/03_monitors_events_and_zenith_embed.md)
3. **[環境準備編（作業ディレクトリ移動と .env セキュリティ設定）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 30〜45分 × 全8コマ）**
   - [第1コマ：Datadog 無料トライアル開設と API キー安全管理（.env 分離）（約30分）](./03_hands-on/01_datadog_trial_and_api_key.md)
   - [第2コマ：GCE想定 Ubuntu ホストへの datadog-agent インストールと Sandbox 監視確認（約35分）](./03_hands-on/02_ubuntu_agent_sandbox_monitoring.md)
   - [第3コマ：TerraMart アプリログ送信と Grok Parser / Remapper パイプライン構築（約40分）](./03_hands-on/03_send_logs_and_grok_pipeline.md)
   - [第4コマ：Reference Tables によるエラーカタログ・対応チーム情報の自動付与（約35分）](./03_hands-on/04_reference_table_enrichment.md)
   - [第5コマ：Multi Alert と条件分岐テンプレートを使った Log Monitor 構築（約40分）](./03_hands-on/05_multi_alert_log_monitors.md)
   - [第6コマ：スコープ限定 Downtime（静観設定）と Log Explorer 異常切り分け（約35分）](./03_hands-on/06_downtime_and_explorer_triage.md)
   - [第7コマ：Robin からの Custom Events / Metrics 送信と Zenith 埋め込み用 Dashboard 構築（約40分）](./03_hands-on/07_robin_custom_events_and_zenith_dashboard.md)
   - [第8コマ：Vol.1 総仕上げ演習（Monitor JSON エクスポート・匿名化検査・PR完結）（約45分）](./03_hands-on/08_vol1_capstone_mission.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
