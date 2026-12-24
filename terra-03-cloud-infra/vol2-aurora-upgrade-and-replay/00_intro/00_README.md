# Vol.2 の目的と無欠損メンテナンス全体フロー

`Course 0 / Vol.2` の第2コマで `Caldera` 2層DB（`event_db.raw_events`）を SQL 調査した際、古い S3 経由イベントに `"api_type": ""`（欠落）のレコードが混ざって `ingest_state = 'ERROR'` で滞留していたのを覚えているでしょうか？
本巻ではその真因を改修しつつ、**「`Caldera` DB をメンテナンスやメジャーアップグレードで切り替える間も、外から飛んでくるアラートを1件も失わず、誤報も鳴らさず、メンテ完了後に全件自動で追いつかせる」** 本番アーキテクチャを完成させます。

---

## Vol.2 修了時の到達ゴール

1. **Aurora MySQL メジャーアップグレード（5.7系 ➔ 8.0系）の事前リスク排除**
   - DB パラメータグループの廃止項目（`query_cache_*`, `tx_isolation`）と文字コード（`utf8mb4`）、およびアプリ側 SQL の新予約語衝突（`RANK`, `SYSTEM`, `GROUPS` 等）や廃止構文（`GROUP BY ... ASC`）を事前に洗い出して修正できる。
2. **Primary / Replica 昇格時の Split-Brain 防止と高速フェイルオーバー設計**
   - クラスタエンドポイントの DNS TTL キャッシュによる旧 Writer 誤書き込みリスクを理解し、`read_only` ガードと再接続タイムアウト設定によってデータ欠損ゼロで切り替えられる。
3. **DBメンテ中の静観制御と `Gale` S3 退避・`api_type` 後方互換スキーマ改修**
   - メンテウィンドウ中の自己監視誤報を抑止しつつ、`Mesa` 取込APが受信したアラートに正確な `api_type` を付与して `Gale` S3 バケットへ一時退避でき、かつ `api_type` 欠落の旧オブジェクトも安全に推論補完できる。
4. **メンテ明けの `S3 ➔ SQS ➔ Falcon ➔ Mesa asg-eap` 冪等（べきとう）再連携**
   - 退避された S3 アラート群を SQS と `Falcon` Lambda 経由で `Mesa` 取込AP Auto Scaling Group（`msa-prd-asg-eap`）へ一括再連携し、`event_id` による重複排除で二重起票ゼロを保証できる。

---

## 演習で構築・検証する DBメンテ退避 ＆ 再連携アーキテクチャ

```text
【① DBメンテ中 (DB_MAINT_MODE = true)】
  [Datadog / Zabbix / Public API]
         │
         ▼
  [Mesa 取込AP (msa-prd-asg-eap)] ──(Caldera DB 書込を一時バイパス & 自己監視アラート静観)
         │  ★機能改修: User-Agent / ペイロードから api_type を確定して JSON に付与！
         ▼
  📦 [Gale S3 退避バケット (gal-prd-s3-maint-park)] (parked/prd/evt-xxxx.json として安全保全)

--------------------------------------------------------------------------------------------
【② DBメンテ完了後 (Caldera Aurora MySQL 8.0 昇格完了 & DB_MAINT_MODE = false)】
  📦 [Gale S3 退避バケット]
         │
         ▼ (再連携トリガー投入)
  📨 [Gale 再連携専用 SQS (gal-prd-sqs-maint-replay) + DLQ]
         │
         ▼
  🦅 [Falcon Replay Lambda (flc-prd-lambda-replay)]
         │  ・旧形式(api_type欠落)の後方互換補完
         │  ・User-Agent: Terra-Falcon-Relay/1.0 & X-Terra-Signature 付与
         ▼
  [Mesa 取込AP (msa-prd-asg-eap)] ──(event_id 重複排除チェック)──▶ 🗄️ [Caldera 2層DB (8.0)]
```

---

## 作業ディレクトリの注意

コマンドを実行する際は、必ずターミナルで **`cd vol2-aurora-upgrade-and-replay`** に移動した状態で作業してください（Vol.1 からの移動時は `cd ../vol2-aurora-upgrade-and-replay`）。
