# Vol.2 の目的と Terra アラートデータフロー

「監視ツールでアラートを設定する側のサービスSRE」と「アラートを受け止めて自動架電・チケット起票まで捌く基盤技術チーム（`@platform-ops`）」の両方に共通する必須スキルが、**構造化ログの読解・SQLによるデータ追跡・精度の高いアラート条件設計** です。

---

## Vol.2 修了時の到達ゴール

1. **構造化JSONログの読解とフィルタリング**
   - `TerraMart` の各アプリが出力するJSONログから、共通タグ（`tenant`, `system`, `sys_code`, `env`）、重要度（`level`）、リトライ最終試行フラグ（`is_final_attempt`）を正確に読み解ける。
2. **2層データベース `Caldera`（`event_db` / `core_db`）のSQL調査**
   - 生イベント取込層（`event_db.raw_events`）と管理・表示層（`core_db.incidents`）をSQLで検索・結合（`JOIN`）し、「どこでアラートが滞留・失敗しているか」や「どのキーがフラッピング（連発）しているか」を定量的に特定できる。
3. **誤報ゼロ・検知漏れゼロのアラート設計**
   - 非本番ノイズや自動リトライ成功による「誤報（オオカミ少年アラート）」を除外し、エラーコード決め打ちによる「検知漏れ（サイレント障害）」をブラックリスト除外方式で防げる。
   - 5分間平均によるスパイク対策、Warning/Criticalの段階閾値、受け手が迷わず初動に入れる通知文面を設計できる。

---

## 演習の舞台：TerraMart から Mesa・Caldera・Raven への流れ

```text
[自社EC: TerraMart (tmr)]
  ├─ Cheetah (cht) : 注文受付API       (cht-prd-api01)
  ├─ Bison   (bsn) : 決済処理サービス  (bsn-prd-api01)
  ├─ Beaver  (bvr) : 在庫引当ワーカー  (bvr-prd-wrk01)
  └─ Otter   (otr) : ログ整形バッチ    (otr-prd-bat01)
         │
         ▼ ① アプリJSONログ・メトリクス監視で異常検知（第1・3・4・5コマ）
[境界検問: Canyon (cny)] ──▶ [中核監視基盤: Mesa (msa)]
                                │
                                ▼ ② 2層DB Caldera (cld) で状態管理（第2・4・6コマ）
                       ┌────────────────┴────────────────┐
                       ▼                                 ▼
            [event_db.raw_events]             [core_db.incidents]
            (取込APが高速INSERT)    ──判定──▶ (重複集約・静観判定済)
            NEW / PROCESSED / ERROR           PENDING / SENT / FAILED
                                                         │
                                                         ▼
                                              [自動通知: Raven (rvn)]
                                              (架電 / Redmine / Backlog / Slack)
```

---

## 作業ディレクトリの注意

この巻のコマンドを実行する際は、必ずターミナルで **`cd vol2-logs-sql-alerting`** に移動した状態で作業してください（Vol.1 からの移動時は `cd ../vol2-logs-sql-alerting`）。
