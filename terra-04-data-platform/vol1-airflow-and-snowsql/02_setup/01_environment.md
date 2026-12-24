# Vol.1 の環境準備（RSAキーペア生成・.env保護・SnowSQL / オフライン環境準備）

このページでは、Course 4 / Vol.1 の作業ディレクトリ移動、RSA キーペア（秘密鍵 `.p8` と公開鍵 `.pub`）の生成と Git 漏洩保護、および SnowSQL / オフラインシミュレータの動作確認を行います。

---

## Step 1. 自分専用の `Private` リポジトリ確認とディレクトリ移動

GitHub 上で必ず **`Private`（非公開）** の自分専用リポジトリ（例：`my-terra-04-data-platform`）を作成してクローンし、Vol.1 フォルダへ移動します。

```bash
cd vol1-airflow-and-snowsql
pwd
```
末尾が `/vol1-airflow-and-snowsql` になっていればOKです！

---

## Step 2. 監視サービスユーザー用の RSA キーペアを生成し、`.gitignore` 保護を確認する

`openssl` コマンド（WSL2 Ubuntu / macOS / Linux 標準搭載）を使い、暗号化なし PKCS#8 形式のテスト用秘密鍵と公開鍵を `.keys/` ディレクトリに生成します。

```bash
mkdir -p .keys
openssl genrsa 2048 | openssl pkcs8 -topk8 -inform PEM -out .keys/orca_mon_rsa_key.p8 -nocrypt
openssl rsa -in .keys/orca_mon_rsa_key.p8 -pubout -out .keys/orca_mon_rsa_key.pub
chmod 600 .keys/orca_mon_rsa_key.p8

# .env もテンプレートからコピーする
cp 05_playground/.env.example .env

# ★最重要チェック：.keys/ も .env も git status に一切表示されないことを確認！
git status
```
`git status` に `.keys/` や `.p8`、`.env` が現れなければ、秘密鍵の誤コミット防止は万全です！

---

## Step 3. 実行モードの確認（オフライン模擬エンジン ／ 実 Snowflake + SnowSQL）

* **💻 全環境共通（必須・すぐ動きます）**：
  Python 3 標準ライブラリのみで動く Airflow シミュレータ＆SnowSQL 互換エンジンを確認します。
  ```bash
  python3 05_playground/scripts/run_local_snowsql_sim.py --self-test
  ```
  `✅ Offline Snowflake & SnowSQL Simulator Ready!` と出ればOKです！

* **❄️ 実 Snowflake 30日間無料トライアル ＋ SnowSQL CLI も併用する方（任意）**：
  1. [Snowflake トライアル登録](https://signup.snowflake.com/) を完了し、アカウント識別子（`<orgname>-<accountname>`）を `.env` の `SNOWFLAKE_ACCOUNT` に控えます。
  2. [SnowSQL 公式ダウンロードページ](https://developers.snowflake.com/snowsql/) からお使いの OS 向け SnowSQL CLI を導入すると、第2〜4コマで作る SQL ファイルをそのまま実クラウド Snowflake にも流せます。

準備ができたら、`[03_hands-on/01_airflow_dag_and_task_monitoring.md](../03_hands-on/01_airflow_dag_and_task_monitoring.md)` を開いて第1コマを始めましょう！
