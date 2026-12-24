# 第2コマ：Snowflake 無料トライアル開設・XSMALL 監視ウェアハウス・最小権限ロール・RSA鍵登録（約40分）

第2コマでは、`Orca` データマートが稼働する **Snowflake** 側に、外部監視エージェント（Datadog Agent）や CLI（SnowSQL）が安全・低コストに接続するための **「監視専用インフラ＆セキュリティ DDL（`01_setup_monitoring_role.sql`）」** を構築します！

スターターの SQL には、実務のセキュリティ監査＆コストレビューで必ずNGになる **「`LARGE` ウェアハウス＋10分スリープ放置」「`ACCOUNTADMIN` 過剰権限」「パスワード平文直書き認証」** が入っています。これらを **最小権限・`XSMALL` 60秒自動停止・Resource Monitor・RSAキーペア認証** へ全面改修しましょう！

---

## Step 1. （実トライアル併用の方のみ）Snowflake 30日間無料トライアルの開設と公開鍵文字列の確認

> *(※オフラインシミュレータで進める方はアカウント作成不要です！下の `openssl` 公開鍵抽出コマンドだけ体験して Step 2 へ進みましょう。)*

1. [Snowflake トライアル登録ページ](https://signup.snowflake.com/) で無料トライアル（`Enterprise` / `AWS ap-northeast-1` 推奨、クレカ不要）を開設します。
2. 環境準備編（`02_setup`）で生成した `.keys/orca_mon_rsa_key.pub` から、ヘッダ／フッタと改行を除いた1行の公開鍵文字列を取り出すコマンドを確認します。
   ```bash
   grep -v "PUBLIC KEY" .keys/orca_mon_rsa_key.pub | tr -d '
' && echo ""
   ```
   **注意**：この生文字列であっても、Git 管理する `.sql` ファイルには直接ベタ書きせず、SnowSQL の置換変数 **`'&rsa_public_key_body'`** として外から注入する設計にします！

---

## Step 2. 作業ブランチを切り、危険な初期セットアップ SQL を監査ツールにかける

```bash
git checkout main
git pull origin main
git checkout -b feature/c4vol1-snowflake-role-ddl

mkdir -p sql_work
cp 05_playground/sql/01_setup_monitoring_role.sql sql_work/01_setup_monitoring_role.sql
```

まずはコピー直後の初期 SQL をセキュリティ＆コスト監査チェッカーにかけてみましょう！

```bash
python3 05_playground/scripts/inspect_c4vol1_submission.py   --mode role-ddl   --role-sql sql_work/01_setup_monitoring_role.sql
```

コスト暴走リスクとセキュリティ違反が4件検出されました！

---

## Step 3. `XSMALL` 60秒自動停止・Resource Monitor・最小権限ロール・RSA鍵認証 DDL へ改修する

VS Code で `sql_work/01_setup_monitoring_role.sql` を開き、以下の本番ベストプラクティス DDL に書き換えて保存しましょう。

```sql
-- =============================================================================
-- TerraMart Orca (orc) Snowflake 監視専用ウェアハウス・最小権限ロール・RSA鍵認証 DDL
-- 実行例: snowsql ... -D rsa_public_key_body="$(grep -v 'PUBLIC KEY' .keys/orca_mon_rsa_key.pub | tr -d '
')" -f sql_work/01_setup_monitoring_role.sql
-- =============================================================================

-- 1. クレジット浪費を防ぐ月次リソースモニター (上限 15 credits で通知 & 強制サスペンド)
USE ROLE ACCOUNTADMIN;

CREATE RESOURCE MONITOR IF NOT EXISTS ORC_PRD_MON_RM
  WITH CREDIT_QUOTA = 15
  FREQUENCY = MONTHLY
  START_TIMESTAMP = IMMEDIATELY
  TRIGGERS
    ON 80 PERCENT DO NOTIFY
    ON 100 PERCENT DO SUSPEND_IMMEDIATE;

-- 2. 監視専用 XSMALL 仮想ウェアハウス (60秒無通信で即停止・30秒クエリタイムアウト保護)
CREATE WAREHOUSE IF NOT EXISTS ORC_PRD_MON_WH
  WITH
    WAREHOUSE_SIZE = 'XSMALL'
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    INITIALLY_SUSPENDED = TRUE
    STATEMENT_TIMEOUT_IN_SECONDS = 30
    RESOURCE_MONITOR = 'ORC_PRD_MON_RM'
    COMMENT = 'Dedicated XSMALL warehouse for TerraMart Orca (orc) Datadog & SnowSQL monitoring';

-- 3. 最小権限の監視専用カスタムロール作成 (データ書換・削除不可、参照のみ)
USE ROLE SECURITYADMIN;

CREATE ROLE IF NOT EXISTS ORCA_DATADOG_MON_ROLE
  COMMENT = 'Read-only monitoring role for TerraMart Orca data mart';

GRANT USAGE ON WAREHOUSE ORC_PRD_MON_WH TO ROLE ORCA_DATADOG_MON_ROLE;
GRANT USAGE ON DATABASE ORC_PRD_DWH TO ROLE ORCA_DATADOG_MON_ROLE;
GRANT USAGE ON SCHEMA ORC_PRD_DWH.MARTS TO ROLE ORCA_DATADOG_MON_ROLE;
GRANT USAGE ON SCHEMA ORC_PRD_DWH.STAGING TO ROLE ORCA_DATADOG_MON_ROLE;

-- 監視対象テーブルへの SELECT 権限のみを最小権限付与 (GRANT ALL は絶対に使わない！)
GRANT SELECT ON TABLE ORC_PRD_DWH.MARTS.FACT_ORDERS TO ROLE ORCA_DATADOG_MON_ROLE;
GRANT SELECT ON TABLE ORC_PRD_DWH.MARTS.FACT_PAYMENTS TO ROLE ORCA_DATADOG_MON_ROLE;
GRANT SELECT ON TABLE ORC_PRD_DWH.MARTS.DIM_INVENTORY TO ROLE ORCA_DATADOG_MON_ROLE;
GRANT SELECT ON TABLE ORC_PRD_DWH.STAGING.RAW_ORDER_INGEST_QUEUE TO ROLE ORCA_DATADOG_MON_ROLE;

-- 4. パスワードを持たない RSA キーペア認証専用の監視サービスユーザー
CREATE USER IF NOT EXISTS ORCA_DATADOG_MON_USER
  LOGIN_NAME = 'ORCA_DATADOG_MON_USER'
  DEFAULT_ROLE = ORCA_DATADOG_MON_ROLE
  DEFAULT_WAREHOUSE = ORC_PRD_MON_WH
  RSA_PUBLIC_KEY = '&rsa_public_key_body'
  MUST_CHANGE_PASSWORD = FALSE
  COMMENT = 'Passwordless RSA key-pair service account for Orca monitoring (sys_code:orc)';

GRANT ROLE ORCA_DATADOG_MON_ROLE TO USER ORCA_DATADOG_MON_USER;
```

---

## Step 4. DDL セキュリティ＆コスト監査と SnowSQL 変数展開テストを実行して PR マージ！

```bash
# 1. 静的セキュリティ＆コスト設計監査
python3 05_playground/scripts/inspect_c4vol1_submission.py   --mode role-ddl   --role-sql sql_work/01_setup_monitoring_role.sql

# 2. SnowSQL 互換シミュレータで -D 公開鍵変数置換と DDL 解釈をテスト！
PUB_BODY="$(grep -v 'PUBLIC KEY' .keys/orca_mon_rsa_key.pub | tr -d '
')"
python3 05_playground/scripts/run_local_snowsql_sim.py   -D "rsa_public_key_body=${PUB_BODY}"   -f sql_work/01_setup_monitoring_role.sql
```

両方とも `✅ PASS` が確認できたら、`git status` で **`.keys/` フォルダが追跡対象に含まれていないこと** を指差し確認してコミット＆PRセルフマージを行います！

```bash
git status
git add sql_work/01_setup_monitoring_role.sql
git commit -m "Course 4 Vol.1 第2コマ：Snowflake XSMALL監視WH・最小権限ロール・RSA鍵認証DDLを実装"
git push -u origin feature/c4vol1-snowflake-role-ddl
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
