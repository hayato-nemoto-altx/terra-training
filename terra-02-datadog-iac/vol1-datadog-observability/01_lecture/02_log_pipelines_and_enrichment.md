# 座学②：Log Pipeline（Grok / Remapper）と Reference Tables による情報付与

## 1. なぜ Log Pipeline が必要なのか？

モダンなマイクロサービスは最初から綺麗な JSON ログを出力しますが、現場には必ず **「外部決済ゲートウェイ連携アダプタや商用ミドルウェアが出力する、1行テキスト（非構造化）ログ」** も混在しています。

```text
2026-12-24T07:15:02Z [ERROR] host=bsn-prd-api01 env=prd sys=bsn code=PGW_502_BAD_GATEWAY latency=4210ms msg="Upstream gateway closed connection"
```
このまま Datadog に取り込むと、ただの1本の長い文字列（`message`）として扱われ、`latency >= 3000` の数値検索も、`code` 別の件数集計もできません。
Datadog の **Log Pipeline** を使うと、**アプリケーションのコードを1行も改修・再デプロイすることなく**、受信時にクラウド側でリアルタイムに構造化JSONと同等の属性（Attributes）へ変換できます。

---

## 2. Grok Parser と3大 Remapper の正しい順序

パイプライン内のプロセッサは上から順番に実行されます。必ず **「① Grok で部品を切り出す ➔ ② Remapper で Datadog の公式予約フィールドへ昇格させる」** の順に並べます。

```text
[生の1行テキストログ]
   │
   ▼ ① Grok Parser（パターンマッチで属性を切り出す）
      %{date("yyyy-MM-dd'T'HH:mm:ss'Z'"):log_ts} \[%{word:log_level}\] host=%{notSpace:log_host} ... latency=%{integer:latency_ms}ms ...
      （※ integer で抜くことで、文字列ではなく数値比較 `> 3000` が可能になる！）
   │
   ▼ ② Date Remapper     : `log_ts` を公式のログ発生時刻（`@timestamp`）に昇格
   ▼ ③ Status Remapper   : `log_level` を公式の重要度（`ERROR` / `WARN` / `INFO` 色分け）に昇格
   ▼ ④ Service Remapper  : `sys_code`（または `system`）を公式の `service` ファセットに昇格
```

> **Grok 記述のコツ**：空白を含まないホスト名やハイフン入り識別子（`bsn-prd-api01`）には `%{word}`（英数字とアンダースコアのみ一致しハイフン `-` で切れてしまう！）ではなく **`%{notSpace}`** を使い、ダブルクォートで囲まれた自由メッセージには **`"%{data:msg}"`** を使うのが失敗しない鉄則です！

---

## 3. Reference Tables（参照テーブル）による「運用メタデータの後付け結合」

ログの中から `error_code: "PGW_502_BAD_GATEWAY"` を切り出せても、深夜に起こされたオンコール担当者は「このエラーコードはどのチームに連絡すべきか？自動架電対象か？どの手順書（Runbook）を見るのか？」がすぐにはわかりません。

そこで活躍するのが **Reference Tables（参照テーブル ＋ Lookup Processor）** です。
SQL の `LEFT JOIN` のように、CSV でアップロードした「エラーカタログ表」を `error_code` をキーにして受信ログへ自動結合できます。

| `error_code` (Primary Key) | `owner_team` | `runbook_id` | `customer_impact` | `auto_call` |
| :--- | :--- | :--- | :--- | :--- |
| `PGW_502_BAD_GATEWAY` | `terramart-payment-sre` | `RB-BSN-102` | `決済オーソリ失敗（売上直結）` | `true` |
| `OOM_WORKER_CRASH` | `platform-ops` | `RB-BVR-205` | `在庫引当キュー滞留` | `true` |

対応チーム名や手順書番号が変わったときも、**アプリを再リリースせず CSV を1枚更新するだけで翌秒のログとアラート通知文面に最新情報が載る** ため、大規模運用で絶大な威力を発揮します。
