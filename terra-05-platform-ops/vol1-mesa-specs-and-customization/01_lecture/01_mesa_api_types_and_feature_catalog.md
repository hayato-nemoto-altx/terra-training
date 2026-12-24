# 座学①：Mesa の全 API 種別仕様と機能一覧（取込・重複抑止・静観・通知振り分け）

基盤技術チーム（`@platform-ops`）への問い合わせや改修依頼に対応するうえで、まず頭に入れておくべき **`Mesa`（`msa`）の全体仕様カタログ** を整理します。

---

## 1. `Mesa` が収容する4つの `api_type` と正規化ルール

| `api_type` | 主な発信元・経路 | 必須 `User-Agent` プレフィックス | 特徴と利用シーン |
| :--- | :--- | :--- | :--- |
| **`datadog_webhook`** | Datadog Monitor（Terra専用 / MSP共通） | `Datadog/` | アプリログ監視・APM・Snowflake `Orca` カスタムメトリクス監視からの標準経路 |
| **`zabbix_action`** | Zabbix Server アクションスクリプト | `Terra-Zabbix-Sender/` | OS死活・プロセス監視および `Mesa` 自身の外部相互監視経路 |
| **`cloud_public_api`** | CloudWatch / GCP Monitoring（`Strata` 経由含む） | `AmazonSNS/` / `Google-Alerts/` / `Terra-PublicAPI-Client/` | クラウドネイティブ監視やマネージドサービス障害イベント経路 |
| **`remote_mail`** | 顧客閉域網メール ➔ `Gale` (S3/SQS) ➔ `Falcon` | `Terra-Falcon-Relay/` | エージェント導入不可環境からの遠隔メール監視・DBメンテ明け再連携経路 |

---

## 2. `Mesa` 判定エンジン（`judge_engine.py`）の5大機能一覧

取込AP（`ingest_api.py`）が `Caldera` 第1層（`event_db.raw_events`）へ `ingest_state = 'NEW'` で保存したイベントに対し、判定エンジンは上から順番に以下の5つの評価を行います。

```text
[event_db.raw_events (NEW)]
   │
   ▼ 機能①：環境ガード (Non-Prod Filter)
      env が "prd" 以外 ("dev" / "stg") の場合、自動架電 (auto_call) は強制 OFF にする
   │
   ▼ 機能②：計画メンテナンス静観判定 (Maintenance Suppression)
      アクティブな静観スケジュール (tenant + sys_code + host/env + 時刻範囲) に一致したら、
      core_db へは通知せず raw_events を `SUPPRESSED` に更新して終了する
   │
   ▼ 機能③：復旧イベント連動クローズ (Resolution Lifecycle)
      status == "resolve" の場合、同一 dedup_key のオープン中インシデントを `RESOLVED` に更新し、
      復旧連絡を飛ばしてクローズする（該当オープン案件がなければノイズとしてスキップ）
   │
   ▼ 機能④：フラッピング（重複アラート嵐）抑止 (Deduplication)
      同一 dedup_key で既にオープン中のインシデントが存在する場合、新規起票せず
      既存レコードの `occurrence_count` を +1 加算して通知スパムを抑止する
      （※★第5コマ改修テーマ：warning ➔ critical への重要度悪化時は抑止を突破して再通知させる！）
   │
   ▼ 機能⑤：テナント・重要度別アクション振り分け (Raven Routing)
      新規インシデントとして `core_db.incidents` に `notify_state = 'PENDING'` で登録し、
      テナント設定に従って Raven ワーカー（Twilio架電 / Redmine / Backlog / Slack）を起動する
```

この「①〜⑤のどの段階でイベントが止まった（あるいは抑止された）のか」を正確に追えることが、次巻（Vol.2）の商用調査や問い合わせ回答の最大の武器になります。
