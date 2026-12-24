# Vol.3 の環境準備（作業ディレクトリの切り替えとサービスアカウント鍵事故防止）

このページでは、Course 3 / Vol.3 の作業ディレクトリ確認と、Google Cloud の Terraform 運用で最も重要な認証セキュリティ原則を確認します。

---

## Step 1. 作業ディレクトリを `vol3-gcp-and-strata-repro` へ移動する

```bash
# リポジトリルートにいる場合
cd vol3-gcp-and-strata-repro

# （Vol.2 にいた場合は cd ../vol3-gcp-and-strata-repro）
pwd
```
末尾が `/vol3-gcp-and-strata-repro` になっていればOKです！

---

## Step 2. ローカル検証用の `.env` 準備と「SA JSON キーを発行・コミットしない」鉄則

Google Cloud で一番多い重大セキュリティ事故は、**サービスアカウントの JSON 秘密鍵ファイル（`*-credentials.json`）を手元のPCにダウンロードして Git リポジトリへ誤コミットしてしまう事故** です。

* 実務でローカルから GCP Terraform を動かす際は、JSON 鍵ファイルをダウンロードせず `gcloud auth application-default login`（ADC：Application Default Credentials）または CI/CD の **Workload Identity Federation（鍵レス認証）** を使います。
* 本演習では実クラウド接続なしで全コマを検証できるよう、Webhook 署名シークレットと DB パスワード用のダミー環境変数のみを `.env` にセットします。

```bash
cp 05_playground/.env.example .env
git status
```
`git status` に `.env` が表示されない（`.gitignore` で保護されている）ことを確認してください。

---

## Step 3. Python 3 標準ライブラリ検査器＆サーバーレスエミュレータの動作確認

```bash
python3 05_playground/scripts/inspect_gcp_strata_hcl.py --help > /dev/null && echo "GCP Strata Linter Ready!"
```

`GCP Strata Linter Ready!` と表示されれば準備完了です。さっそく `[03_hands-on/01_gcp_gce_ubuntu_gcs_and_sql.md](../03_hands-on/01_gcp_gce_ubuntu_gcs_and_sql.md)` を開いて第1コマを始めましょう！
