# Vol.1 の環境準備（作業ディレクトリ移動と .env セキュリティ設定）

このページでは、Course 2 / Vol.1 の作業ディレクトリ確認と、API キーを Git 漏洩事故から守るための初期確認を行います。

---

## Step 1. 自分専用の `Private` リポジトリと作業ディレクトリの確認

`Course 0`・`Course 1` と同様に、GitHub 上で必ず **`Private`（非公開）** の自分専用リポジトリ（例：`my-terra-02-datadog-iac`）を作成してクローンし、Vol.1 フォルダへ移動します。

```bash
cd vol1-datadog-observability
pwd
```
末尾が `/vol1-datadog-observability` になっていればOKです！（※このサブフォルダ内で `git init` は実行しないでください。）

---

## Step 2. Python 3 実行環境と `.gitignore` の保護動作チェック

本巻のログ送信スクリプト・Grok エミュレータ・モニター匿名化検査ツールはすべて **Python 3 標準ライブラリのみ（`pip install` 不要）** で動作します。

```bash
python3 --version

# .env.example を .env にコピーして、git status に現れない（除外されている）ことを確認する
cp 05_playground/.env.example .env
git status
```

`git status` に `.env` が一切表示されなければ、誤コミット防止の防壁が正しく機能しています！
さっそく `[03_hands-on/01_datadog_trial_and_api_key.md](../03_hands-on/01_datadog_trial_and_api_key.md)` を開いて第1コマへ進みましょう！
