# 座学①：「監視基盤自身が止まったら誰が気づくか？」を防ぐ自己監視・死活監視設計

古代ローマの警句に **「見張り番自身を誰が見張るのか？（Who watches the watchmen?）」** という言葉があります。統合監視プラットフォーム `Mesa` を運用する `@platform-ops` にとって、最も恐ろしい悪夢は **「監視基盤自身が静かに止まっており、全顧客の本番障害アラートが届いているのに誰にも通知されない状態が何時間も続くこと」** です。

---

## 1. 自己監視における最大のアンチパターン：「循環依存（自己参照通知）」

初心者がよくやってしまう設計ミスが、「`Mesa` 判定エンジンが異常停止したことを検知したスクリプトが、`Mesa` 取込AP（`/ingest`）へアラートを送る」という構成です。

```text
❌ ダメな設計（循環依存）：
  [Mesa Engine 停止！] ──(検知)──▶ [Mesa 取込APへ送信] ──▶ Engine が止まっているので永遠に通知されない！

✅ 正しい設計（独立バイパス経路 + 相互監視）：
  [外部 Zabbix / 独立 Watchdog]
     ├─ ① Mesa Engine 最終ハートビート時刻 (60秒以上更新なしで異常)
     ├─ ② Caldera Primary -> Replica レプリケーション遅延 (>= 30秒で異常)
     ├─ ③ Gale DLQ (Dead Letter Queue) メッセージ件数 (>= 1件で即異常)
     └─ ④ Raven 外部通知 FAILED 件数 (>= 1件で即異常)
             │
             ▼ Mesa / Raven を経由せず、独立経路から直接 Slack (#monitoring-alert) / Pager へ緊急発報！
```

---

## 2. 「プロセスが生きている（PIDあり）」だけでは不十分！見るべき4つの死活指標

1. **判定エンジンの処理ハートビート鮮度（Heartbeat Staleness）**
   - プロセス（`python3`）が存在し Web UI が `HTTP 200` を返していても、DB デッドロック等でポーリングループがフリーズ（ハング）していることがあります。エンジンが毎ループ更新する `engine_heartbeat_at` と現在時刻の差分（例：**60秒超で Critical**）を監視します。
2. **`Caldera` 2層DB のレプリケーション遅延（`replica_lag_seconds`）と未処理滞留**
   - Replica（`cld-prd-db02`）の同期遅延が大きくなると、障害時の HA フェイルオーバーで直近のアラート履歴が巻き戻ってしまいます（例：**30秒以上で Warning/Critical**）。また `event_db.raw_events` に `ingest_state = 'NEW'` が5分以上滞留していないかも監視します。
3. **`Gale` DLQ（Dead Letter Queue）のメッセージ残存（`dlq_visible_messages > 0`）**
   - 通常稼働時、DLQ のメッセージ数は常に **`0`** です。ここが **`1` 以上** になった瞬間、「パース不能なアラートが取りこぼされて隔離された」ことを意味するため即座に `@platform-ops` へ通知します。
4. **`Raven` の外部連携失敗（`core_db.incidents` の `notify_state = 'FAILED'`）**
   - 顧客の Redmine / Backlog API キー期限切れや相手先サーバ障害で起票に失敗した案件を放置しないよう、`FAILED` 発生を即時検知します。
