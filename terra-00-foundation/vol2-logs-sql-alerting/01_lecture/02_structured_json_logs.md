# 座学②：クラウド・業務アプリ（Cheetah / Bison / Beaver）の構造化JSONログ読解

現代のクラウド環境（AWS CloudWatch Logs / GCP Cloud Logging / Datadog）では、人間向けの自由な文章ログではなく、プログラムや監視ツールが正確に項目を抽出できる **構造化JSONログ（1行1イベントのJSON Lines形式：`.jsonl`）** が標準です。

---

## 1. Terra 標準アプリJSONログの解剖図

自社EC `TerraMart`（`tmr`）の決済サービス **`Bison`（`bsn`）** が出力する1行のログを見てみましょう。

```json
{
  "timestamp": "2026-12-24T01:12:05Z",
  "tenant": "terramart",
  "system": "bison",
  "sys_code": "bsn",
  "env": "prd",
  "host": "bsn-prd-api01",
  "level": "ERROR",
  "error_code": "PGW_TIMEOUT",
  "attempt": 1,
  "max_attempts": 3,
  "is_final_attempt": false,
  "latency_ms": 3012,
  "message": "External payment gateway timed out on attempt 1/3; retrying..."
}
```

監視設計で特に注目すべきフィールドは以下の4つです。

1. **共通識別タグ（`tenant` / `system` / `sys_code` / `env` / `host`）**
   * **最重要は `env`（`dev` / `stg` / `prd`）です。** 開発者がテスト中の `dev` や `stg` のエラーログで夜間に本番オンコール電話（`Raven`）を鳴らしてしまうのは典型的な設定ミスです。
2. **ログレベル（`level`）**
   * `INFO`（正常な業務記録）、`WARN`（一時的な警告・リトライ中など）、`ERROR`（処理失敗）、`FATAL`（プロセス継続不能な致命的障害）。
   * 注意点として、アプリケーションによっては **リトライ途中の1回目エラーでも `level: "ERROR"` で出力してしまう実装** がよくあります。
3. **リトライ状態（`attempt` / `max_attempts` / `is_final_attempt`）**
   * 外部API通信やDB接続では、一瞬のネットワーク瞬断を吸収するために「最大3回まで自動リトライ」を行うのが一般的です。
   * 1回目（`is_final_attempt: false`）で失敗しても、1秒後の2回目で成功すればユーザー影響はゼロです。緊急アラートは **リトライ上限まで試しても救えなかった `is_final_attempt: true`** を狙い撃ちします。
4. **エラー分類コード（`error_code`）**
   * `VALIDATION_400`（ユーザーのカード番号入力ミス等の正常系業務エラー）と、`DB_DEADLOCK` や `PGW_TIMEOUT`（システム障害）を切り分ける手がかりになります。
