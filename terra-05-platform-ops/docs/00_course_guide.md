# 00. Course 5 学習ガイド（模擬商用プラットフォームの構成と実務トレーニング方針）

このドキュメントでは、基盤技術チーム（`@platform-ops`）の実務そのものを再現した Course 5 の模擬商用環境アーキテクチャと進め方を説明します。

---

## 1. Course 5 で操作・改修・調査する模擬商用環境（全体図）

```text
[4種の監視ソース]
 ・datadog_webhook   (Datadog Monitor)
 ・zabbix_action     (Zabbix Action Script)
 ・cloud_public_api  (AWS/GCP Public API)
 ・remote_mail       (Gale S3/SQS ➔ Falcon)
         │
         ▼ ① 境界検問: Canyon (cny) [IP CIDR制限 + User-Agent + X-Terra-Signature]
  ┌─── 中核・統合監視基盤: Mesa (msa) ───────────────────────────────┐
  │  ・取込AP (ingest_api.py)  ──▶ [Caldera 第1層: event_db.raw_events]
  │  ・判定Engine (judge_engine.py)                                  │
  │      ├─ 重複抑止 (dedup_key) / 重要度エスカレーション突破        │
  │      ├─ 計画メンテ静観判定 (SUPPRESSED)                          │
  │      └─ 環境・重要度ルーティング ──▶ [Caldera 第2層: core_db.incidents]
  └──────────────────────────────────────────┬───────────────────────┘
                                             │
         ┌───────────────────────────────────┴───────────────────────────────┐
         ▼ ② 自動通知・起票: Raven (rvn)                                     ▼ ③ ポータル: Zenith (znt)
  ・Twilio 自動電話架電 (+ X-Twilio-Signature コールバック検問)       ・コンテンツ障害報メール取込
  ・テナント別チケット自動起票:                                       ・zenith_db.incident_reports 登録
      AtlasCargo (atc)     ➔ Redmine API テンプレート                 ・運用 Slack (#service-status-notice) 通知
      MeridianTravel (mrd) ➔ Backlog API テンプレート
      TerraStay (tst)      ➔ Backlog API テンプレート
```

---

## 2. 基盤技術チーム（`@platform-ops`）に求められる3つの実務力

1. **既存コード・仕様を正確に読み解き、壊さずに改修する力（Vol.1）**
   - 統合監視基盤は全テナントの命綱です。一部のテナント向け改修で他テナントの通知が止まるデグレ（回帰バグ）を絶対に起こさないよう、**影響範囲の整理と自動回帰テスト（Regression Test）** をセットで書く習慣を身につけます。
2. **複数コンポーネントを横断して「事実（ログとSQL）」で真因を特定する力（Vol.2 前半）**
   - 「通知が届かない」という1行の申告に対し、推測で答えるのではなく `Canyon` 検問ログ ➔ `Gale` キュー ➔ `Caldera` 2層DB（`event_db` と `core_db` のギャップ）➔ `Raven` 外部API応答ログを順に辿り、影響件数まで定量的に特定してチケットに記載します。
3. **他チームからの技術問い合わせに「裏取り＋明快な根拠」で回答する力（Vol.2 後半）**
   - `@platform-ops` チャンネルに届く事業部エンジニアからの質問（「なぜ昨日のアラートは電話が鳴らなかったのか？」「新サービスを監視追加したいがどの経路を使うべきか？」等）に対し、仕様とDBレコードの裏取りを行ったうえでプロフェッショナルな回答文を作成します。

---

## 3. リポジトリ運用ルール（全コース共通）

* GitHub 上で必ず **`Private`（非公開）** の自分専用リポジトリ（例：`my-terra-05-platform-ops`）を作成して進めます。
* コマンド実行前に必ず対象巻フォルダ（`cd vol1-mesa-specs-and-customization` または `cd ../vol2-production-triage-and-inquiries`）へ移動します。
* 毎コマ同梱のテストスイート・セルフチェッカーで合格（`PASS`）を確認してから PR を作成し、`Files changed` を自分の目でセルフレビューしてセルフマージしてください。
