# 座学③：Canyon 向け署名付き Webhook のコード化・Grok エスケープ回避・安全なバージョン移行

## 1. Grok の `%{...}` と Terraform の `${...}` / `%{...}` が衝突する罠と `file()` 解決法

第2コマで Datadog の Log Pipeline（Grok Parser）を Terraform コード化するとき、世界中のエンジニアが一度はハマる罠があります。
実は Terraform（HCL2）の文字列リテラル内では、`${...}` だけでなく **`%{...}` も Terraform 自身のテンプレート制御構文（`%{if ...}` 等）として予約** されています！

* **❌ 失敗する書き方（`.tf` 内に直接 Grok を書く）**：
  `match_rules = "rule %{word:log_level} ..."` と書くと、Terraform が `word:log_level` を HCL の命令だと勘違いして **`Invalid template directive`** 構文エラーで止まります（回避するには `%%{word:log_level}` のように `%` と `"` をすべて二重エスケープする必要があり、可読性が崩壊します）。
* **✅ プロの解決法（`file()` 関数で外部 `.grok` ファイルから読み込む）**：
  `grok_rules/bison_pgw.grok` という独立ファイルに素の Grok ルールを書き、Terraform からは **`match_rules = file("${path.module}/grok_rules/bison_pgw.grok")`** で読み込みます。`file()` は中身を純粋な文字列リテラルとして読み込むためエスケープが一切不要になり、Grok ルール単体のテストも容易になります！

---

## 2. `Canyon` 境界検問を通過する `datadog_webhook` リソース設計

Datadog から統合監視基盤 **`Mesa`（`msa`）** へアラートを送るには、`datadog_webhook` リソースで **`Canyon`（`cny`）** の必須ヘッダ（`User-Agent` と `X-Terra-Signature`）および共通アラート JSON ペイロードを定義します。

* **署名シークレットの保護**：`custom_headers` に入れる共有トークンは `sensitive = true` の変数 `var.canyon_webhook_token`（`TF_VAR_canyon_webhook_token` 環境変数）から注入します。
* **Datadog Webhook 変数の記法**：ペイロード JSON 内で Datadog 側の動的変数（`$ID`, `$EVENT_TITLE`, `$ALERT_TRANSITION`, `$TAGS`）を使う際、`${...}` の形を含まない `$EVENT_TITLE` は HCL でもそのまま書けます（もし `${...}` 形式の文字列を出力したい場合のみ `$${...}` とエスケープします）。

---

## 3. ファイル分割・`for_each`・Provider v3➔v4 移行・`git revert` 切り戻し

1. **システム別ファイル分割と `for_each`**：
   Terraform は同じディレクトリ内の `*.tf` をすべて自動的に結合して評価します。巨大な `monitors.tf` 1本に全サービスを書くとコンフリクトが多発するため、`monitors_cht.tf` / `monitors_bsn.tf` / `monitors_bvr.tf` に分割し、さらに同一システム内の複数メトリクス監視（CPU・メモリ・キュー滞留など）は **`for_each`** マップで簡潔に量産します。
2. **Provider v3 ➔ v4 メジャーアップグレード時の廃止属性対応**：
   古いネット記事や既存資産（v2/v3時代）のコードを最新 Provider v4 で動かすと、廃止された `thresholds = { ... }`（マップ形式）や `locked = true` などがエラーになります。v4 標準の **`monitor_thresholds { ... }`（ブロック形式）** へ正しく移行する力を第7コマで養います。
3. **本番設定ミス時の `git revert` 即時ロールバック**：
   誤った閾値変更 PR をマージ＆`apply` して誤報嵐を起こしてしまったとき、慌てて手で数値を書き直すのではなく、**`git revert <コミットID>` で直前の変更を正確に打ち消すコミットを作り、`plan` ➔ `apply` で元の正常状態へ数分で戻す** のが IaC 運用の最大の強みです。
