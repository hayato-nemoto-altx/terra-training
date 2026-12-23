# Vol.2：Auroraバージョンアップ検証 ＆ メンテ再連携・機能改修（全6コマ）

> **[SKELETON / TODO]** このファイルは構成確認用のプレースホルダーです。後続ステップで本文を執筆します。

## 概要
- terra-03-cloud-infra / vol2-aurora-upgrade-and-replay の目次ページです。

## 収録予定トピック
- `03_hands-on/01_pre_upgrade_sql_and_param_check.md` : 第1コマ：Aurora バージョンアップ事前検証（パラメータグループ差分・非推奨SQL・文字コード検査）
- `03_hands-on/02_replica_failover_simulation.md` : 第2コマ：Caldera Primary メンテナンス時の Replica 昇格・接続切り替えシミュレーション
- `03_hands-on/03_maint_mode_alert_suppression_and_s3_park.md` : 第3コマ：DBメンテ中のアラート回避（静観制御）と Gale S3 バケットへの受信イベント退避
- `03_hands-on/04_add_api_type_to_s3_alert_payload.md` : 第4コマ：【機能改修】S3保存アラート情報に欠落していた api_type フィールドの追加と正規化実装
- `03_hands-on/05_replay_s3_sqs_lambda_to_mesa_eap.md` : 第5コマ：メンテ明け再連携パイプライン（S3 ➔ SQS ➔ Falcon Lambda ➔ Mesa asg-eap）実装と検証
- `03_hands-on/06_vol2_capstone_mission.md` : 第6コマ：Vol.2 総仕上げ演習（DBアップグレード事前検証レポート＆無欠損再連携テストPR完結）
