# 座学③：Multi Alert・Downtime 設計と Custom Events による Zenith ダッシュボード連携

## 1. Simple Alert と Multi Alert の決定的な違い

Log Monitor を作るとき、集計単位の選び方ひとつで障害対応のスピードが変わります。

* **Simple Alert（全体合算で1つのアラート）**：
  - 全ホストのエラー合計が閾値を超えたら1通だけ発報します。
  - **弱点**：先に `bsn-prd-api01` で障害が起きてアラート中（`ALERT` 状態）のとき、5分後に隣の `bsn-prd-api02` でも別種のエラー（`DB_CONN_REFUSED`）が爆発しても、**モニター全体はすでに `ALERT` 状態のため追加の通知が1通も飛びません（続発障害のマスク事故）！**
* **Multi Alert（グループ単位で独立追跡：推奨）**：
  - `by {host,error_code}` のようにグループキーを指定すると、Datadog が内部で `(bsn-prd-api01, PGW_502)` と `(bsn-prd-api02, DB_CONN_REFUSED)` の状態を別々に追跡し、**それぞれの発生と復旧を漏れなく個別通知** してくれます。

### 条件分岐テンプレート変数（Conditional Variables）
1つの Monitor メッセージ欄の中に以下のタグを書くことで、発報時・警告時・復旧時で通知先や文面を綺麗に切り替えられます。
* `{{#is_alert}} ... {{/is_alert}}`：Critical 発報時のみ展開（例：本番 Webhook `@webhook-terra-canyon-prd` を呼び出して `Mesa` ➔ `Raven` 架電を起動！）
* `{{#is_warning}} ... {{/is_warning}}`：Warning 予兆時のみ展開（日中確認用の Slack チャンネルのみへ通知）
* `{{#is_recovery}} ... {{/is_recovery}}`：復旧時のみ展開（復旧連絡を送信）

---

## 2. Downtime（計画静観）の「爆風半径」事故を防ぐ

特定サーバ1台（`bsn-prd-api02`）の再起動メンテナンスを行う際、Downtime（通知ミュート）のスコープにうっかり **`env:prd` だけ** を指定してしまうと、**その時間帯に本番環境の全システム（注文API `Cheetah` や別号機 `bsn-prd-api01`）で起きた本物の重大障害まで一緒に黙殺** してしまいます。

### 安全な Downtime 設計の3原則
1. **スコープは必ず `AND` 条件で最小化する**：`["env:prd", "sys_code:bsn", "host:bsn-prd-api02"]` のように対象号機まで絞り込む。
2. **必ず終了時刻（`end`）を設定する**：無期限（`end: null`）の Downtime は解除忘れによる「数ヶ月間の監視死蔵事故」の元凶です。
3. **Downtime は「通知」だけを止め、ログ記録や Monitor 状態評価自体は裏で動き続ける** ことを理解しておく。

---

## 3. `Robin` からの Custom Events 連携と `Zenith` 埋め込みダッシュボード

全体構成図のカラム④にある統合ダッシュボードポータル **`Zenith`（`znt`）** は、各テナント向けに Datadog の埋め込み（Embedded）ダッシュボードを表示します。
ここにサーバリソースの折れ線グラフだけでなく、`Course 0 / Vol.1` で実装した定期連携スクリプト **`Robin`（`rbn`）** から毎分送られる **Custom Events（バッチ完了・DBメンテ切替・アラート同期イベント）** と **Custom Metrics（`Mesa` の未処理キュー件数等）** を重ねて描画（Overlay）することで、「14:00 のリリースイベント直後からエラーが増えた！」という因果関係が一目でわかる運用ポータルが完成します。
