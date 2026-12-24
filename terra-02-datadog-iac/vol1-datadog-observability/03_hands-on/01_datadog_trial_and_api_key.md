# 第1コマ：Datadog 無料トライアル開設と API キー安全管理（.env 分離）（約30分）

いよいよ Course 2 の実践ハンズオン開始です！
第1コマでは、**Datadog 14日間無料トライアル** を開設し、最もつまずきやすい **`DD_SITE`（データセンターリージョン）の特定** と **`DD_API_KEY` の `.env` 分離管理** を行ったうえで、疎通確認ツールで API 接続を検証し、組織サイトプロファイル定義を Pull Request で登録します。

---

## Step 1. Datadog 14日間無料トライアルを開設し、`DD_SITE` と `DD_API_KEY` を控える

> *(※社内プロキシ制限等でアカウント作成をスキップしオフラインモードで進める方は、そのまま Step 2 の `.env` デフォルト値のままで進めます！)*

1. [Datadog 公式サイト](https://www.datadoghq.com/) 右上の **`GET STARTED FREE`** をクリックします。
   - Region（データセンター）を選べる場合は `Asia Pacific (Tokyo - AP1)` または `US1` など任意のリージョンを選び、氏名・メールアドレス・会社名（学習用は `Personal-Study` 等で可）を入力して開始します（クレジットカード入力は不要です）。
   - 初期アンケートの Agent インストール画面が出たら、まだ入れずに左メニュー一番下のアカウントアイコンをクリックしてホーム画面へ抜けてOKです。
2. **ブラウザの URL バーを見て自分の `DD_SITE` を確認します！**
   - `https://ap1.datadoghq.com/...` ➔ `DD_SITE="ap1.datadoghq.com"`
   - `https://us5.datadoghq.com/...` ➔ `DD_SITE="us5.datadoghq.com"`
   - `https://app.datadoghq.com/...` ➔ `DD_SITE="datadoghq.com"`（`app.` は付けない！）
3. **API キー（`DD_API_KEY`）を確認します**
   - 左下アカウントメニュー ➔ **`Organization Settings`** ➔ 左メニュー **`API Keys`** を開きます。
   - **`+ New Key`** から名前を `terra-course2-handson` として作成し、32文字の16進キー文字列をコピーします。

---

## Step 2. `.env` にキーを設定し、API 疎通確認スクリプトを実行する

`vol1-datadog-observability` 直下で `.env` を準備し、VS Code で開いて自分の `DD_SITE` と `DD_API_KEY` を記入して保存します。

```bash
cp -n 05_playground/.env.example .env
```
```ini
# .env の記載例（このファイル自体は絶対に Git コミットしない！）
DD_SITE="ap1.datadoghq.com"
DD_API_KEY="ここにコピーした32文字のAPIキーを貼り付け"
```

環境変数をターミナルに読み込み、同梱の疎通診断スクリプト **`check_dd_connection.py`** を実行しましょう！

```bash
set -a && source .env && set +a

# 実トライアル環境へ API Key 有効性検証 (/api/v1/validate) を行う場合
python3 05_playground/scripts/check_dd_connection.py

# （オフライン環境・プロキシ制限PCの方は --offline を付けて実行）
# python3 05_playground/scripts/check_dd_connection.py --offline
```

**`✅ Datadog API 接続確認OK (valid=true)`**（またはオフライン検証OK）が表示され、キーの末尾4文字だけが安全にマスク表示されれば成功です！

---

## Step 3. 作業ブランチを切り、非機密の接続プロファイル台帳を作成して PR マージする

チームでどのリージョン・どの共通タグ体系を使うかを明文化するため、**API キーを一切含まない** プロファイル定義 `configs/dd_site_profile.json` を作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol1-dd-site-profile

mkdir -p configs
cat << 'EOF' > configs/dd_site_profile.json
{
  "organization_alias": "terra-observability-sandbox",
  "dd_site": "ap1.datadoghq.com",
  "secret_injection_method": "env_file_excluded_by_gitignore",
  "mandatory_tags": [
    "tenant",
    "system",
    "sys_code",
    "env",
    "managed_by"
  ],
  "default_environment": "dev"
}
EOF
```
（※ `dd_site` の値はご自身のリージョン `datadoghq.com` / `ap1.datadoghq.com` / `us5.datadoghq.com` 等に合わせて書き換えてOKです。）

構文と機密未混入を検査してからコミット＆プッシュします！

```bash
python3 05_playground/scripts/check_dd_connection.py --verify-profile configs/dd_site_profile.json

# ★最重要指差し確認：git status に .env が絶対に出てこないことを確認！
git status
git add configs/dd_site_profile.json
git commit -m "Course 2 Vol.1 第1コマ：Datadog サイトプロファイルと共通タグ規約を定義"
git push -u origin feature/c2vol1-dd-site-profile
```
GitHub 上で PR の `Files changed` をセルフレビューし、自分で `Merge pull request` ➔ 手元で `git checkout main && git pull origin main` を実行します。
