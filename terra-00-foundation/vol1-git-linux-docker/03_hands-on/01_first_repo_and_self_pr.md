# 第1コマ：はじめてのブランチ作成・3文字コード設定追加・PRセルフマージ（約30分）

いよいよ実践ハンズオンのスタートです！
第1コマでは、自分専用の練習用 GitHub リポジトリを用意し、Terra の命名規則（システム名と3文字システムコードの分離）に沿って監視対象サービス台帳を更新し、**「ブランチ作成 ➔ 構文チェック ➔ PRセルフレビュー ➔ セルフマージ」** の基本動作を一通り体験します。

---

## Step 1. 自分専用の Private リポジトリを GitHub に用意する

### パターンA：テンプレートリポジトリとして共有されている場合
1. 配布元リポジトリ右上の **`Use this template`** ➔ **`Create a new repository`** をクリックします。
2. Repository name に **`my-terra-00-foundation`** と入力し、公開範囲を必ず **`Private`** にして作成します。
3. 手元のターミナルでクローンし、Vol.1 フォルダへ移動します。
   ```bash
   git clone https://github.com/<あなたのユーザー名>/my-terra-00-foundation.git
   cd my-terra-00-foundation/vol1-git-linux-docker
   ```

### パターンB：手元のZIPを解凍したフォルダから始める場合
1. GitHub右上の **`+` ➔ `New repository`** から、空の **`Private`** リポジトリ **`my-terra-00-foundation`** を作成します（「Add a README file」のチェックは外したままにします）。
2. VS Codeで一番上の **`terra-00-foundation` フォルダ** を開き、ターミナルで初回プッシュします。
   ```bash
   git init -b main
   git add .
   git commit -m "Initial commit: terra-00-foundation"
   git remote add origin https://github.com/<あなたのユーザー名>/my-terra-00-foundation.git
   git push -u origin main
   ```
   （※Passwordを聞かれたら環境構築で発行した `ghp_...` トークンを貼り付けます。）
3. 初回プッシュが完了したら、Vol.1 の作業ディレクトリへ移動します。
   ```bash
   cd vol1-git-linux-docker
   ```

---

## Step 2. 作業ブランチを切り、監視対象サービス台帳を編集する

`pwd` の末尾が `vol1-git-linux-docker` になっていることを確認してから作業ブランチを切ります。

```bash
git checkout main
git pull origin main
git checkout -b feature/vol1-add-bison-service
```

スターターの設定ファイルを `configs/services.json` にコピーします。

```bash
mkdir -p configs
cp 05_playground/sample_configs/services.json configs/services.json
```

VS Codeで `configs/services.json` を開いてみましょう。現在は自社ECテナント `TerraMart`（`tmr`）の注文受付API **`Cheetah`（`cht`）** だけが登録されています。
ここに、決済処理サービス **`Bison`（3文字コード：`bsn`、本番ホスト：`bsn-prd-api01`）** を2つ目の要素として追記し、以下の内容にして保存してください。

```json
{
  "tenant": "terramart",
  "tenant_code": "tmr",
  "services": [
    {
      "system": "cheetah",
      "sys_code": "cht",
      "domain": "order_api",
      "prod_hosts": ["cht-prd-api01", "cht-prd-api02"],
      "critical_notify": true
    },
    {
      "system": "bison",
      "sys_code": "bsn",
      "domain": "payment_service",
      "prod_hosts": ["bsn-prd-api01", "bsn-prd-api02"],
      "critical_notify": true
    }
  ]
}
```

---

## Step 3. JSON 構文チェックを通す（カンマ抜け・括弧ズレ防止）

JSONファイルは末尾のカンマ1つの過不足でシステム読み込みエラーになります。コミット前に必ず Python 標準の `json.tool` で構文検査を行います。

```bash
python3 -m json.tool configs/services.json
```
エラーが出ずに整形されたJSONが表示されれば構文OKです！（※わざとカンマを1つ消してもう一度実行し、`Expecting ',' delimiter` と怒られる動きも試してみてから元に戻しましょう。）

---

## Step 4. コミット＆プッシュし、GitHub PR でセルフレビュー＆マージする

```bash
git status
git add configs/services.json
git commit -m "Vol.1 第1コマ：TerraMart サービス台帳に Bison (bsn) を追加"
git push -u origin feature/vol1-add-bison-service
```

1. ブラウザで自分の GitHub リポジトリを開き、黄色いバナーの **`Compare & pull request`** をクリックします。
2. タイトルを確認して **`Create pull request`** を押します。
3. PR画面上部の **`Files changed`** タブをクリックし、緑色（`+`）の追加行にタイポや余計なファイル混入がないか **セルフレビュー** します。
4. 問題なければ **`Merge pull request` ➔ `Confirm merge`** をクリックして `main` へ合流させます。
5. 最後にターミナルへ戻り、手元の `main` を最新化しておきます。
   ```bash
   git checkout main
   git pull origin main
   ```

---

## 🌟 チャレンジ課題

同じ手順でもう1本新しいブランチ `feature/vol1-add-beaver-service` を切り、在庫引当ワーカー **`Beaver`**（`"system": "beaver"`, `"sys_code": "bvr"`, `"domain": "inventory_worker"`, `"prod_hosts": ["bvr-prd-wrk01"]`）を追記してPRセルフマージまで1人で回せるか試してみましょう！
