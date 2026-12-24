# 第1コマ：ローカル環境での Terraform セットアップと基本サイクル（init/plan/apply/destroy）（約30分）

いよいよ Vol.3（Terraform 基礎編）のハンズオン開始です！
第1コマでは、クラウド課金が一切発生しない公式の **`hashicorp/local` プロバイダ（`local_file` リソース）** を使い、統合監視基盤 **`Mesa`（`msa`）** の取込AP設定マニフェストを生成・管理しながら、Terraform の基本6コマンドと **「冪等性（べきとうせい）」「Stateによる自動復旧」** を自分の手で体験します。

---

## Step 1. 作業ブランチを切り、スターター `.tf` コードを準備する

`vol3-terraform-basics` 直下にいることを確認し、作業ブランチを作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/vol3-tf-hello-world

mkdir -p tf_work/step1_hello
cp 05_playground/terraform_step1/*.tf tf_work/step1_hello/
```

VS Code で `tf_work/step1_hello/versions.tf` と `main.tf` を開いて中身を確認しましょう。
* `versions.tf`：使用する Terraform 本体のバージョン条件と、`hashicorp/local` プロバイダを宣言しています。
* `main.tf`：`resource "local_file" "mesa_eap_manifest"` として、`tmp_out/step1/msa-dev-eap01.json` という設定ファイルを生成する「あるべき姿」を宣言しています。

---

## Step 2. `init` ➔ `fmt` ➔ `validate` ➔ `plan` ➔ `apply` を順番に実行する！

### 🔷 Terraform CLI を使う方（標準手順）
```bash
# 1. プロバイダの初期化（-chdir で対象フォルダを指定するとカレントを移動せず実行できて便利です）
terraform -chdir=tf_work/step1_hello init

# 2. コード整形と構文バリデーション
terraform -chdir=tf_work/step1_hello fmt
terraform -chdir=tf_work/step1_hello validate

# 3. 実行計画（差分）の確認：まだファイルは作られない！
terraform -chdir=tf_work/step1_hello plan
```

`plan` の出力に緑色の **`+ create`** と **`Plan: 1 to add, 0 to change, 0 to destroy.`** が表示されたことを確認したら、実際に反映（`apply`）します！

```bash
# 4. 反映実行（確認プロンプトが出たら yes と入力して Enter）
terraform -chdir=tf_work/step1_hello apply
```

> *(※プロキシ制限等で `terraform` が使えない環境の方は、代わりに `python3 05_playground/scripts/simulate_terraform_local.py --dir tf_work/step1_hello --action plan` および `--action apply` を実行すると同じ動作を体験できます！)*

生成された実物ファイルを確認してみましょう！
```bash
cat tf_work/step1_hello/tmp_out/msa-dev-eap01.json
```
コードで宣言した通りの JSON 設定ファイルが生成されています！同時に `tf_work/step1_hello/terraform.tfstate`（記憶装置）が作られたことも `ls -la tf_work/step1_hello/` で確認してみてください。

---

## Step 3. 「冪等性」と「手動破壊からの自動復旧」を体験する！

ここが Terraform の一番面白いところです。2つの実験をやってみましょう。

### 実験①：何も変えずにもう一度 `plan` を打つ（冪等性の確認）
```bash
terraform -chdir=tf_work/step1_hello plan
```
**`No changes. Your infrastructure matches the configuration.`** と表示されます！シェルスクリプトのように二重作成されることなく、「すでにコード通りの状態だから何もしない」と賢く判断してくれました。

### 実験②：誰かが誤って本番ファイルを消してしまった事故を再現する！
手で直接、生成されたファイルを削除（`rm`）してしまいましょう。
```bash
rm tf_work/step1_hello/tmp_out/msa-dev-eap01.json
```
この状態で `terraform -chdir=tf_work/step1_hello plan` を打つとどうなるでしょうか？
Terraform は `.tfstate` の記憶と現実のディスクを見比べ、**「あれっ、あるはずのファイルが消えている！もう1回 `+ create` して元に戻します！」** と検知します。そのまま `apply`（`yes`）を実行すると、寸分違わず元のファイルが自動復旧します！

---

## Step 4. リソースの撤収（`destroy`）と、初期ポート変更コミット

ひと通り復旧を確認したら、`destroy` で綺麗に片付ける練習もしておきます。
```bash
terraform -chdir=tf_work/step1_hello destroy
```
（`yes` と入力すると `Plan: 0 to add, 0 to change, 1 to destroy` が実行され、生成ファイルが綺麗に削除されます。）

最後に、理解確認として `tf_work/step1_hello/main.tf` を開き、`"listen_port": 8081` になっている箇所を **`18081`** に、`role` を `"ingest_ap_v2"` に書き換えて保存し、`terraform -chdir=tf_work/step1_hello fmt` と `validate` を通しましょう。

---

## Step 5. `.tfstate` が除外されていることを `git status` で確認して PR マージ！

**コミット前の最重要チェックです！** `git status` を打ってみてください。

```bash
git status
```
`.gitignore` のおかげで、`tf_work/step1_hello/.terraform/` や `terraform.tfstate`、`tmp_out/` は一切表示されず、**純粋なコードである `.tf` ファイル（と `.terraform.lock.hcl`）だけ** が見えているはずです！`.tf` ファイルだけをステージングして PR セルフマージを行いましょう。

```bash
git add tf_work/step1_hello/versions.tf tf_work/step1_hello/main.tf
git commit -m "Course 0 Vol.3 第1コマ：Mesa 取込APマニフェストの初回Terraform定義を追加"
git push -u origin feature/vol3-tf-hello-world
```
GitHub で PR の `Files changed` をセルフレビュー（`.tfstate` が混ざっていないか指差し確認！）して `main` へマージし、`git checkout main && git pull origin main` で同期します。

---

## 🌟 チャレンジ課題

もし実験②とは逆に、「実物ファイルは残したまま、`terraform.tfstate` の方を `rm` で消してしまった」ら何が起きるでしょうか？
Terraform は「自分が作った記憶」を失うため、クラウド環境（AWS/GCP/Datadog）だと「同じ名前のリソースをもう1個新規作成しようとして `Already Exists` エラーで止まる（または重複課金になる）」というトラブルになります。だからこそ `.tfstate` は絶対に手で消してはいけないのです！
