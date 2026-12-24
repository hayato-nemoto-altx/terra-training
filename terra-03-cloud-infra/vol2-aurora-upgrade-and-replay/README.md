# 【Course 3 / Vol.2】Auroraバージョンアップ検証 ＆ メンテ再連携・機能改修（全6コマ）

ようこそ！このフォルダ（`vol2-aurora-upgrade-and-replay/`）は、`terra-03-cloud-infra`（Course 3）の **第2巻（Vol.2）** です。

24時間365日アラートを受け止め続ける中核監視基盤 **`Mesa`（`msa`）** と、そのバックエンド2層データベース **`Caldera`（`cld`：Amazon Aurora MySQL 想定）** において、最も難度が高い運用イベントが **「データベースのメジャーバージョンアップと計画メンテナンス」** です。

もし無計画に本番 DB を止めてバージョンアップを行うと、① MySQL 8.0 の新予約語や廃止パラメータでアプリが起動不能になり、② メンテ中の DB 切断によって `Mesa` 自身が誤報嵐を鳴らし、③ その間に事業サービス（`TerraMart` 等）や MSP 顧客で発生した本物の障害アラートが `502` エラーで永久に失われます。

本巻では、**Aurora MySQL メジャーアップグレードの事前互換性検証・Replica フェイルオーバー制御・DBメンテ中の `Gale` S3 退避と誤報抑止・S3保存アラートへの `api_type` 追加機能改修（`Course 0 / Vol.2` で見つけたエラー滞留バグの恒久対策！）・およびメンテ明けの `S3 ➔ SQS ➔ Falcon Lambda ➔ Mesa 取込AP (asg-eap)` 無欠損一括再連携** までを一気通貫で実装・検証します。

> [!TIP]
> **外部クラウド課金ゼロ・Docker 未導入PCでも100%完走できます！**
> MySQL 8.0 コンテナ構成（`docker-compose.db.yml`）に加え、Python 3 標準ライブラリ（内蔵 `sqlite3` / `http.server` 等）のみで動作する **MySQL 8.0 互換性静的監査ツール・HA フェイルオーバーシミュレータ・S3 退避 ➔ SQS ➔ `Falcon` ➔ `Mesa` `asg-eap` E2E 再連携テストハーネス** をすべて同梱しています。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[クラウド（AWS / GCP）・VPC・サーバーレス・DB冗長化 の超入門ガイド](../docs/01_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.2のゴールと無欠損メンテナンス全体フロー）](./00_intro/00_README.md)**
2. **座学編（手を動かす前に押さえる DB 保守とイベント再連携の設計原則）**
   - [2-1. Caldera（Aurora MySQL）メジャーバージョンアップの事前検証項目と互換性リスク](./01_lecture/01_aurora_major_upgrade_risks.md)
   - [2-2. DBメンテナンス中の誤報回避と S3 ➔ SQS ➔ Lambda ➔ 取込AP 再連携アーキテクチャ](./01_lecture/02_zero_missed_alert_maintenance_design.md)
   - [2-3. S3保存アラートへの api_type 追加改修と後方互換パース設計](./01_lecture/03_schema_evolution_and_backward_compat.md)
3. **[環境準備編（作業ディレクトリの切り替えと .env 設定）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 30〜45分 × 全6コマ）**
   - [第1コマ：Aurora バージョンアップ事前検証（パラメータグループ差分・非推奨SQL・文字コード検査）（約35分）](./03_hands-on/01_pre_upgrade_sql_and_param_check.md)
   - [第2コマ：Caldera Primary メンテナンス時の Replica 昇格・接続切り替えシミュレーション（約35分）](./03_hands-on/02_replica_failover_simulation.md)
   - [第3コマ：DBメンテ中のアラート回避（静観制御）と Gale S3 バケットへの受信イベント退避（約40分）](./03_hands-on/03_maint_mode_alert_suppression_and_s3_park.md)
   - [第4コマ：【機能改修】S3保存アラート情報に欠落していた api_type フィールドの追加と正規化実装（約40分）](./03_hands-on/04_add_api_type_to_s3_alert_payload.md)
   - [第5コマ：メンテ明け再連携パイプライン（S3 ➔ SQS ➔ Falcon Lambda ➔ Mesa asg-eap）実装と検証（約40分）](./03_hands-on/05_replay_s3_sqs_lambda_to_mesa_eap.md)
   - [第6コマ：Vol.2 総仕上げ演習（DBアップグレード事前検証レポート＆無欠損再連携テストPR完結）（約45分）](./03_hands-on/06_vol2_capstone_mission.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
