# 座学①：Terra エコシステム全体像と Caldera 2層DB（event_db / core_db）の仕組み

大規模な統合監視基盤 **`Mesa`（`msa`）** では、Datadog、Zabbix、遠隔メール、クラウド監視（`api_type` 4種）から毎秒のようにアラートイベントが飛び込んできます。これを1つのテーブルだけで処理しようとすると、大規模障害時の大量書き込みロックによって管理画面が開かなくなったり、通知処理が詰まったりします。

そこで `Mesa` のバックエンドDBである **`Caldera`（`cld`）** は、役割の異なる **2層データベース構造** を採用しています。

---

## 1. なぜ `event_db` と `core_db` の2層に分けるのか？

```text
[各種監視ソース] ──▶ [Mesa 取込AP (eap)]
                         │ ① まずはノーチェックで超高速 INSERT！
                         ▼
               🗄️ event_db.raw_events（生イベント取込層）
                  ingest_state: NEW ➔ PROCESSED / SUPPRESSED / ERROR
                         │
                         │ ② Mesa 判定Engine (eng) が非同期ポーリング
                         │    ・メンテナンス静観中なら SUPPRESSED へ
                         │    ・同一 dedup_key の連発なら回数を加算（集約）
                         ▼
               🗄️ core_db.incidents（インシデント管理・画面表示層）
                  notify_state: PENDING ➔ SENT / FAILED
                         │
                         ▼ ③ 通知対象だけを Raven (rvn) が外部連携！
               [Twilio架電 / Redmine / Backlog / Slack]
```

* **第1層：`event_db.raw_events`（生取込層）**
  * 取込AP（`msa-prd-eap01` 等）が受信した生データを欠損なく受け止める「受け皿」です。
  * もしJSONの必須項目欠落や想定外の型で判定エンジンが処理に失敗した場合、`ingest_state = 'ERROR'` となり、リトライ上限（例：`retry_count >= 3`）に達してここに滞留します。**管理画面（`core_db`）には1件も表示されないため、SQLで `event_db` を見に行かない限り気づけません。**
* **第2層：`core_db.incidents`（管理・表示層）**
  * 判定エンジンが「本当に人間へ知らせるべきインシデント」に絞り込み、同じ原因のアラート嵐を `dedup_key` で1行に束ねた（`occurrence_count` をカウントアップした）テーブルです。
  * 自動通知ワーカー `Raven` が外部のRedmineやBacklog APIへの起票に失敗した場合は、このテーブルの `notify_state` が **`FAILED`**（`ticket_ref IS NULL`）として記録されます。

---

## 2. 運用調査でよく使う3つのSQLパターン

第2コマ・第4コマで実際に手を動かして使う基本SQLを押さえておきましょう。

### ① ステータス別の件数集計（全体の詰まり具合を俯瞰する）
```sql
SELECT ingest_state, COUNT(*) AS cnt
FROM event_db.raw_events
GROUP BY ingest_state;
```

### ② 2層テーブルの外部結合（`LEFT JOIN` で「取込されたのにインシデント化されていない行」を探す）
```sql
SELECT r.raw_id, r.tenant, r.sys_code, r.ingest_state, r.retry_count, i.incident_id
FROM event_db.raw_events r
LEFT JOIN core_db.incidents i ON r.raw_id = i.source_raw_id
WHERE r.ingest_state IN ('NEW', 'ERROR');
```

### ③ フラッピング（短時間に連発しているアラート）のランキング抽出
```sql
SELECT tenant, sys_code, dedup_key, occurrence_count, notify_state
FROM core_db.incidents
WHERE occurrence_count >= 5
ORDER BY occurrence_count DESC;
```
