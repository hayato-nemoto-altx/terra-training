# 00. Terra 統合監視プラットフォーム＆事業エコシステム 全体構成

本カリキュラム群では、**「自社グループの主力事業（EC・決済・宿泊）と、社外のMSP契約顧客システムの両方を24時間365日収容するハイブリッド統合監視プラットフォーム」** を題材にします。

「監視を設定してアラートを発信する側（事業サービスSRE・データ基盤チーム）」と、「多様な経路から届くアラートを検問・集約・判定して自動通知やチケット起票へ繋ぐ側（基盤技術チーム `@platform-ops`）」の両面が一本のストーリーとして直結しています。

---

## 1. 全体アーキテクチャ図（Mermaid版）

![全体構成図](../assets/terra_overall_architecture.png)

```mermaid
flowchart LR
    subgraph Col1["① 監視対象テナント ＆ アラート発信元"]
        direction TB
        subgraph TerraGrp["自社グループ（Terra Group）"]
            TenantsA["TerraMart (tmr) / TerraPay (tpy) / TerraStay (tst)"]
            LandApps["コア業務API［陸の動物］<br/>Cheetah (cht) / Bison (bsn) / Beaver (bvr)"]
            WaterApps["データ基盤［水の動物］<br/>Otter (otr) / Orca (orc)"]
            DD_Terra["Datadog（Terra自社専用環境）"]
            TenantsA --- LandApps & WaterApps --> DD_Terra
        end

        subgraph MSPGrp["社外MSP契約テナント ＆ マルチ監視ソース"]
            TenantsB["AtlasCargo (atc) / MeridianTravel (mrd) / VeritasMedia (vrt)"]
            DD_MSP["Datadog（MSP共通環境）<br/>api_type: datadog_webhook"]
            ZBX["Zabbix Server（アクションスクリプト）<br/>api_type: zabbix_action"]
            MAIL["アラートメール（遠隔監視）<br/>api_type: remote_mail"]
            CLD_MON["CloudWatch / Cloud Monitoring<br/>api_type: cloud_public_api"]
            TenantsB --- DD_MSP & ZBX & MAIL & CLD_MON
        end
    end

    subgraph Col2["② 境界検問 ＆ 非同期中継パイプライン"]
        direction TB
        CNY["Canyon (cny)｜境界ゲートウェイ［地形］<br/>WAF / Cloud Armor / API GW / ALB<br/>グローバルIP制限・署名ヘッダ・UA検問"]
        GAL["Gale (gal)｜非同期イベント中継［天候］<br/>経路別SQS / SES・S3 ➔ 案件別SQS+DLQ<br/>GCP Pub/Sub / DBメンテ時退避バッファ"]
        FLC["Falcon (flc)｜高速取込リレー［空・鳥類］<br/>Lambda / Cloud Functions<br/>S3・メール正規化 / api_type補完 / 再連携"]
        CNY --> GAL --> FLC
    end

    subgraph Col3["③ 中核・統合監視基盤 ＆ 次世代コンテナ基盤"]
        direction TB
        subgraph MesaBox["Mesa (msa)｜中核・統合監視基盤［地形］"]
            EAP["取込AP (msa-prd-eap01/02)"]
            ENG["判定Engine (msa-prd-eng01/02)"]
            WEB["管理Web UI (msa-prd-web01/02)"]
            EAP --> ENG --- WEB
        end
        subgraph CalderaBox["Caldera (cld)｜2層DBクラスタ［地形］"]
            DB1["Primary (cld-prd-db01): event_db / core_db"]
            DB2["Replica (cld-prd-db02): HA同期・切替先"]
            DB1 -. "HAレプリケーション" .-> DB2
        end
        STR["Strata (str)｜次世代コンテナ基盤［地形］<br/>GCP GKE Autopilot / Cloud Run / Cloud SQL"]
    end

    subgraph Col4["④ 可視化ポータル ＆ 自動通知・起票"]
        direction TB
        ZNT["Zenith (znt)｜統合ダッシュボード基盤［天候/空］<br/>Datadog埋め込み表示・コンテンツ障害報DB"]
        RBN["Robin (rbn)｜定期ステータス連携［空・鳥類］<br/>毎分sh（flock制御）➔ Custom Events / Slack退避"]
        RVN["Raven (rvn)｜自動通知・起票ワーカー［空・鳥類］<br/>自動架電(Twilio) / SES / Redmine / Backlog / Slack"]
    end

    DD_Terra & DD_MSP & ZBX --> CNY
    MAIL & CLD_MON --> GAL
    CNY & GAL --> EAP
    FLC -. "遠隔取込 / メンテ明け再連携" .-> EAP
    GAL --> STR
    EAP --> DB1 --> ENG
    ENG -. "次世代キュー委譲" .-> STR
    WEB & STR --> RBN --> ZNT
    ENG --> RVN
```

---

## 2. 4つのカラム（ゾーン）の設計意図

### ① 監視対象テナント ＆ アラート発信元
* **自社グループ（`TerraMart` 等）**：注文API `Cheetah`、決済サービス `Bison`、在庫ワーカー `Beaver`、売上・在庫DWH `Orca` などが稼働しており、自社専用のDatadog環境でログ・APM・カスタムメトリクスを監視しています。
* **社外MSP契約テナント（`AtlasCargo` 等）**：顧客ごとに利用している監視ツールや通知要件が異なります。Datadog（MSP共通環境）、Zabbixのカスタムアクションスクリプト、エージェント導入不可環境からの障害通知メール（遠隔監視）、AWS/GCPのパブリッククラウド監視イベントなど、4種類の経路からアラートが発生します。

### ② 境界検問（`Canyon`）＆ 非同期中継（`Gale` / `Falcon`）
* **`Canyon`（境界ゲートウェイ）**：インターネット越しに届くWebhookやAPI通信の最前線です。WAF / Cloud Armorによる送信元グローバルIP制限に加え、電子署名ヘッダや `User-Agent` の検証を行い、不正なリクエストや管理ポート（`22` / `3306` / `10050`）へのアクセスを遮断します。
* **`Gale`（非同期イベント中継）＆ `Falcon`（高速取込リレー）**：大量アラートのバーストを吸収するメッセージキュー（SQS / Pub/Sub）と、遠隔監視メールをSES ➔ S3 ➔ 案件専用SQS＋DLQ経由で受け取るサーバーレス基盤です。`Falcon`（Lambda / Cloud Functions）が生データを共通JSONへ正規化し、`api_type` を補完して中核基盤へ引き渡します。また、下流DBのメンテナンス時には `Gale` が一時退避バッファとして機能します。

### ③ 中核・統合監視基盤（`Mesa` / `Caldera`）＆ 次世代基盤（`Strata`）
* **`Mesa`（中核・統合監視基盤）**：全経路のアラートを集約する心臓部です。取込AP（`eap`）が受け取ったイベントを一度生取込DBへ書き込んだ後、判定エンジン（`eng`）が重要度判定・フラッピング（重複アラート嵐）抑止・メンテナンス静観判定を行い、管理Web（`web`）へ表示します。
* **`Caldera`（2層DBクラスタ）**：書き込み性能と画面表示・履歴管理を分離するため、**`event_db`（生イベント取込層）** と **`core_db`（判定済みインシデント管理層）** の2層構造を採っています。本番環境はPrimary（`db01`）とReplica（`db02`）のHAレプリケーション構成です。
* **`Strata`（次世代コンテナ基盤）**：Google Cloud（GKE Autopilot / Cloud Run / Cloud SQL）上に構築された次世代プラットフォームです。`dev`/`stg` はコスト効率の良いシングルDB構成、`prd` はマルチゾーンHA構成をTerraformモジュールで切り替えます。

### ④ 可視化ポータル（`Zenith`）＆ 定期連携・自動通知（`Robin` / `Raven`）
* **`Robin`（定期ステータス連携）**：`Mesa` Webサーバや `Strata` GCE上で毎分稼働する連携スクリプトです。`flock` で多重起動を防ぎながらジョブ完了情報やアラート統計をDatadogの Custom Events / Custom Metrics へ送信し、万が一Datadog API側が通信エラーになった際は直接運用Slack（`#monitoring-alert`）へ緊急フォールバック通知を飛ばします。
* **`Zenith`（統合ダッシュボード基盤）**：テナント担当者向けのステータスポータル（Cloud Run）です。Datadogの埋め込みダッシュボード表示と、メール経由で届くコンテンツ障害報の自動DB登録・表示を担います。
* **`Raven`（自動通知・起票ワーカー）**：VPC Peeringで分離された自動通知環境から、連絡先シフトとテナント別テンプレートに基づいて夜間当番への自動電話架電（Twilio想定）、メール配信（SES）、チケット自動起票（`AtlasCargo` はRedmine、`MeridianTravel` はBacklogなど）、および基盤運用チャット（`@platform-ops`）への通知を実行します。
