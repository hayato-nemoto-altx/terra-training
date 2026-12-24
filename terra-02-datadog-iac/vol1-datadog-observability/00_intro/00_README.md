# Vol.1 の目的と8コマの全体ストーリー

「とりあえずサーバに Datadog Agent を入れて、エラー文字列でアラートを掛けただけ」の監視は、障害発生時に使い物になりません。
- レガシーな平文ログが構造化されておらず、レイテンシやエラーコードで集計できない
- エラーコードだけ飛んできても、どのチームが担当でどの手順書（Runbook）を見ればよいかわからない
- 1台だけメンテナンスしたいのに、本番環境全体の通知を止めてしまう
- 定期バッチや統合監視基盤 `Mesa` 側の稼働状況（`Robin`）が同じ画面で見えない

本巻の全8コマでは、これら現場の課題を Datadog の標準機能で1つずつ解決していきます。

---

## Vol.1 修了時の到達ゴール

1. **安全な API キー管理と Ubuntu ホスト（Sandbox）への Agent 導入**
   - `DD_SITE` と `DD_API_KEY` を `.env` で安全に分離管理し、GCE 想定の Ubuntu ホスト（`str-dev-gce01`）における `datadog-agent` の設定・Terra 必須5共通タグ付与・`datadog-agent status` によるヘルス診断ができる。
2. **Grok Pipeline と Reference Tables による「アプリ無改修でのログ高度化」**
   - 平文テキストログを Grok Parser で構造化し、標準属性（日時・ステータス・サービス名）へ Remap したうえで、CSV ベースの Reference Tables を結合して担当チームや Runbook ID を自動付与できる。
3. **Multi Alert・条件分岐メッセージ・スコープ限定 Downtime の精密運用**
   - ホスト×エラーコード単位で個別に発報・復旧を追跡する Multi Alert と `{{#is_alert}}` 分岐を実装でき、影響範囲を最小限（特定ホストのみ＋終了時刻必須）に絞った安全な Downtime を設計できる。
4. **`Robin` Custom Events 連携と `Zenith` 埋め込み用 Dashboard・匿名化エクスポート**
   - 毎分稼働スクリプト `Robin`（`rbn`）から Custom Events / Metrics を送信して `Zenith`（`znt`）向け統合ダッシュボードを構築でき、GUI で作った Monitor JSON から個人情報や組織固有IDを除去（サニタイズ）して Git 管理へ持ち込める。

---

## 作業ディレクトリの注意

コマンドを実行する際は、必ずターミナルで **`cd vol1-datadog-observability`** に移動した状態で作業してください。
