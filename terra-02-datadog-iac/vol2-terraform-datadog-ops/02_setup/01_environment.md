# Vol.2 の環境準備（Application Key の発行と .env 設定）

このページでは、Vol.1 で用意した Datadog 無料トライアル環境に **Application Key（`DD_APP_KEY`）** を追加発行し、Terraform から安全に認証できるようにセットアップします。

---

## Step 1. 作業ディレクトリを `vol2-terraform-datadog-ops` へ移動する

```bash
# リポジトリルートにいる場合
cd vol2-terraform-datadog-ops

# （Vol.1 にいた場合は cd ../vol2-terraform-datadog-ops）
pwd
```
末尾が `/vol2-terraform-datadog-ops` になっていればOKです！

---

## Step 2. Datadog Application Key（`DD_APP_KEY`）を発行する

> *(※オフラインモードで進める方は、アカウント操作不要でそのまま Step 3 の `.env` コピーへ進んでください！)*

1. Datadog Web 画面左下のアカウントアイコン ➔ **`Organization Settings`** を開きます。
2. 左メニューの **`Application Keys`** をクリックし、右上の **`+ New Key`** を押します。
3. Name に `terra-course2-terraform` と入力して作成し、表示された **40文字の Application Key** をコピーします（※この画面を閉じると再表示できないため、すぐに Step 3 の `.env` へ貼り付けます）。

---

## Step 3. `.env` を作成して3つの鍵とサイトを設定する

```bash
cp 05_playground/.env.example .env
git status
```
`git status` に `.env` が表示されない（`.gitignore` で除外されている）ことを確認したうえで、VS Code で `.env` を開いて設定します。

```ini
# .env（Gitコミット厳禁！）
DD_SITE="ap1.datadoghq.com"
DD_API_KEY="Vol.1で発行した32文字のAPIキー"
DD_APP_KEY="今回発行した40文字のApplicationキー"
TF_VAR_canyon_webhook_token="local-canyon-hmac-token-2026"
```

ターミナルに読み込み、同梱の **API Key ＋ App Key ダブル認証チェッカー** を実行しましょう！

```bash
set -a && source .env && set +a

# 実トライアル環境で API Key と App Key の両方の権限疎通を確認する場合
python3 05_playground/scripts/check_dd_app_key.py

# （オフライン環境・プロキシ制限PCの方は --offline を付けて実行）
# python3 05_playground/scripts/check_dd_app_key.py --offline
```

`✅ Datadog API Key & Application Key 認証確認OK！` が表示されれば準備万端です。さっそく `[03_hands-on/01_provider_auth_and_first_monitor.md](../03_hands-on/01_provider_auth_and_first_monitor.md)` を開いて第1コマへ進みましょう！
