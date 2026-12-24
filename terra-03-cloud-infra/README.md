# terra-03-cloud-infra【Course 3：AWS / GCP 基盤構築・DB無停止保守編】

ようこそ！このリポジトリ（`terra-03-cloud-infra`）は、Terra 統合監視プラットフォーム＆事業SRE演習エコシステムの **Course 3（全3巻・計18コマ）** です。

`Course 0`（Terraform 基礎・2層DB SQL）や `Course 1`・`Course 2` で学んだ知識を土台に、統合監視プラットフォームそのものを支える **マルチクラウド基盤（AWS 中核基盤 `Mesa` / `Canyon` / `Caldera` / `Gale` / `Falcon` / `Raven`、および Google Cloud 次世代コンテナ基盤 `Strata`）の設計・Terraform 構築・DBメジャーバージョンアップ事前検証と無欠損メンテ再連携** を実践します。

AWS や Google Cloud の実アカウント登録・クレジットカード登録は **不要** です。ローカルのクラウドエミュレータ（LocalStack / SQLite・MySQL コンテナ）および Python 3 標準ライブラリ完結の HCL アーキテクチャ監査リンター＆イベント駆動パイプラインシミュレータにより、課金事故リスクなしで全18コマを完走できます。

---

## Course 3 全体の構成（全3巻・計18コマ）

| 巻 | フォルダ | テーマと習得スキル | コマ数 |
| :--- | :--- | :--- | :---: |
| **Vol.1** | `vol1-aws-network-and-remote/` | **AWS基盤構築 ＆ 遠隔監視パイプライン**<br>VPC（Public/Private Subnet・Route Table・IGW）、多層防御 Security Group チェーンと EC2（`Mesa`）・RDS（`Caldera`）構築、`Gale`（S3 / SQS+DLQ）× `Falcon`（Lambda）構築、【依頼作業】`VeritasMedia` 遠隔メール監視の案件専用キュー追加、`Raven` 自動通知 VPC Peering 分離と署名検問設計 | 全6コマ |
| **Vol.2** | `vol2-aurora-upgrade-and-replay/` | **Auroraバージョンアップ検証 ＆ メンテ再連携・機能改修**<br>`Caldera`（Aurora MySQL 想定）メジャーアップグレード事前互換性検査、Replica フェイルオーバー切替、DBメンテ中の誤報回避と `Gale` S3 退避、【機能改修】S3保存アラートへの `api_type` 自動補完、メンテ明け再連携（S3 ➔ SQS ➔ `Falcon` ➔ `Mesa` `asg-eap`） | 全6コマ |
| **Vol.3** | `vol3-gcp-and-strata-repro/` | **GCPサーバー/サーバーレス構築 ＆ 次世代基盤 `Strata` 再現**<br>GCE Ubuntu・GCS・Cloud SQL（`dev` シングル vs `prd` HA）・GKE Autopilot（＋Datadog 監視Pod）の Terraform 化、API Gateway ➔ Cloud Functions ➔ Pub/Sub 構築、既存 Public API 環境のモジュール化と `Strata` Dev（`str-dev`）への再現 | 全6コマ |

---

## はじめに読むドキュメント

手を動かす前に、まず以下のガイドを確認してください。

1. **[00. Course 3 学習ガイド（マルチクラウド構成と無料ローカル検証環境の進め方）](./docs/00_course_guide.md)**
2. **[01. 【超入門】そもそも クラウド（AWS / GCP）・VPC・サーバーレス・DB冗長化って何？（概念マップ）](./docs/01_beginner_primer.md)** *(※経験者はスキップ可)*
3. **[99. IT・インフラ・監視 逆引き用語辞典（VS Code内検索対応）](./docs/99_glossary.md)**

準備ができたら、**`[vol1-aws-network-and-remote/README.md](./vol1-aws-network-and-remote/README.md)`** から Vol.1 をスタートしましょう！
