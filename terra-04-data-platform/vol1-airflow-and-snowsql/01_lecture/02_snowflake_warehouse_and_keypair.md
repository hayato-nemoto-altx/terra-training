# 座学②：Snowflake ウェアハウス課金の鉄則・メタデータ遅延・RSAキーペア認証と SnowSQL

## 1. Snowflake の「ストレージとコンピュート分離」と監視課金の罠

オンプレミスの DB や従来の RDS と異なり、Snowflake は **データを保管する層（Storage）** と **SQL を計算する層（Virtual Warehouse）** が完全に分離されています。

* **課金の仕組み**：仮想ウェアハウスが起動している時間（最低60秒、以降1秒単位）× サイズ（`XSMALL`=1クレジット/時、`SMALL`=2、`MEDIUM`=4、`LARGE`=8...）でクレジットが消費されます。
* **現場で実際に起きたコスト炎上事故**：
  データ分析チームが使っている `LARGE`（8クレジット/時）かつ `AUTO_SUSPEND = 600`（10分間アイドル維持）のウェアハウスを、監視担当者がそのまま Datadog のカスタムクエリ実行先に指定して5分間隔で `SELECT` を流してしまいました。結果、**10分経つ前に次の監視クエリが来るため `LARGE` ウェアハウスが24時間365日一度も停止せず、監視だけで月間数千ドルを浪費** してしまいました。

### 監視用 Snowflake 設計の4原則（第2コマで DDL 実装）
1. **監視専用の `XSMALL` ウェアハウス（`ORC_PRD_MON_WH`）を必ず分離作成する**。
2. **`AUTO_SUSPEND = 60`（60秒で即サスペンド）かつ `AUTO_RESUME = TRUE`** を設定する。
3. **`STATEMENT_TIMEOUT_IN_SECONDS = 30`** を設定し、万が一重いクエリを書いても30秒で強制キャンセルさせる。
4. **`RESOURCE MONITOR`**（例：月間 15 クレジット上限）をウェアハウスに紐づけ、閾値超過時に通知＆強制停止する安全弁を入れる。

---

## 2. メタデータ調査の重大な罠：`INFORMATION_SCHEMA` vs `ACCOUNT_USAGE`

Snowflake でテーブルのロード失敗履歴（`COPY_HISTORY`）やクエリ履歴（`QUERY_HISTORY`）を調べるとき、同じ名前のビューが2箇所に存在します。この違いを知らないと「さっき起きた障害が SQL に1件も出てこない！」と混乱します。

| 比較項目 | `<DB>.INFORMATION_SCHEMA`（テーブル関数等） | `SNOWFLAKE.ACCOUNT_USAGE`（アカウント横断ビュー） |
| :--- | :--- | :--- |
| **データの反映遅延（Latency）** | **リアルタイム（遅延ゼロ！）** | **最大 45分 〜 3時間 の反映遅延あり！** |
| **履歴の保持期間** | 直近 7日間 〜 14日間 | 過去 365日間（1年間） |
| **向いている用途** | **直近障害の緊急切り分け・リアルタイム監視（★第3コマで使用）** | 月次コスト分析・長期トレンド監査 |

👉 **鉄則**：「今朝のバッチでロードエラーが起きた原因ファイルを今すぐ特定したい」という直近調査や数分〜15分単位の監視に `ACCOUNT_USAGE` を使うと、最大3時間遅れて検知漏れになります。直近の運用監視・一次調査には必ず **`INFORMATION_SCHEMA.COPY_HISTORY(...)`** または実テーブルのタイムスタンプ集計を使います！

---

## 3. RSA キーペア認証と SnowSQL CLI の変数置換（`-D` / `&変数`）

### ① パスワード不要の RSA キーペア認証
監視エージェント（Datadog Agent）やバッチ（Airflow）、CLI（SnowSQL）用のサービスユーザー（`ORCA_DATADOG_MON_USER`）にはパスワードを持たせず、手元で生成した **2048bit RSA 鍵ペア** のうち **公開鍵（Public Key）文字列だけ** を Snowflake 側の `ALTER USER ... SET RSA_PUBLIC_KEY = '...'` に登録します。秘密鍵（`orca_mon_rsa_key.p8`）は `.keys/`（`.gitignore` 対象）に置いてパーミッション `600` で厳重管理します。

### ② SnowSQL CLI の実践オプション
Web ブラウザのワークシートに SQL をコピペして手作業で環境名を書き換える運用はミスが起きます。公式 CLI である **SnowSQL** では、SQL ファイル内に **`&変数名`** を書いておき、コマンドラインの **`-D 変数名=値`** で安全に注入できます。

```bash
snowsql -a <account_identifier> -u ORCA_DATADOG_MON_USER   --private-key-path .keys/orca_mon_rsa_key.p8   -o variable_substitution=true   -D env_db=ORC_PRD_DWH   -D lookback_hours=24   -f sql_work/02_check_load_errors.sql
```
第3コマ・第4コマでは、本物の `snowsql` と全く同じ `-f` / `-D` インターフェースを持つローカルシミュレータ（および実トライアル環境）でこの CLI ワークフローを体得します！
