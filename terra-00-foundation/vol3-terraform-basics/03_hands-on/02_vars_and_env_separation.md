# 第2コマ：3文字コード規約（{sys_code}-{env}）に基づく変数化と tfvars 切り替え（約35分）

第1コマの `main.tf` は、環境名 `"dev"` やホスト名 `"msa-dev-eap01"` がファイル内に直接ベタ書き（ハードコード）されていました。これでは検証環境（`stg`）や本番環境（`prd`）を作るたびにコードをコピペしなければなりません。

第2コマでは、Terra 全社共通の命名規約 **`{sys_code}-{env}-{role}{seq}`** と **5つの必須共通タグ** を `variables.tf` ＋ `locals` で自動組み立てする設計へ進化させ、**環境別 `.tfvars` と環境別 `.tfstate`** で `dev`（シングル構成）と `prd`（HA冗長構成）を安全に出し分けます！

---

## Step 1. 作業ブランチを切り、環境分離スターターをコピーする

```bash
git checkout main
git pull origin main
git checkout -b feature/vol3-vars-and-tfvars

mkdir -p tf_work/step2_envs/envs
cp 05_playground/terraform_step2/*.tf tf_work/step2_envs/
cp 05_playground/terraform_step2/envs/*.tfvars tf_work/step2_envs/envs/
```

VS Code で `tf_work/step2_envs/variables.tf` を開いてみましょう。注目ポイントは **`validation` ブロック** です！
* `env` 変数：`contains(["dev", "stg", "prd"], var.env)` により、もし誰かが間違えて `"prod"` や `"production"` と指定したら `apply` 前にエラーで弾くガードレールが入っています。
* `sys_code` 変数：正規表現 `can(regex("^[a-z]{3}$", var.sys_code))` により、3文字の小文字システムコード（`bsn`, `cny`, `msa` 等）以外は受け付けません。

---

## Step 2. `stg.tfvars` を追加し、`main.tf` の必須共通タグを完成させる

まず、現在 `tf_work/step2_envs/main.tf` の `locals` ブロックを見ると、`common_tags` に3つのタグしか入っていません。Terra 命名マスター台帳の必須5タグ（**`tenant`, `system`, `sys_code`, `env`, `managed_by`**）が揃うよう、`tf_work/step2_envs/main.tf` の `locals` 部分を以下のように修正して保存してください。

```hcl
locals {
  host_id = "${var.sys_code}-${var.env}-${var.role}01"

  common_tags = {
    tenant     = var.tenant
    system     = var.system
    sys_code   = var.sys_code
    env        = var.env
    managed_by = "terraform"
  }
}
```

次に、`envs/dev.tfvars` と `envs/prd.tfvars` を見比べたうえで、真ん中の検証環境用ファイル **`tf_work/step2_envs/envs/stg.tfvars`** を新規作成しましょう！対象は `TerraMart` の決済サービス **`Bison`（`bsn`）** です。

```hcl
tenant               = "terramart"
system               = "bison"
sys_code             = "bsn"
env                  = "stg"
role                 = "api"
instance_count       = 1
cpu_critical_percent = 85
```

---

## Step 3. State（状態ファイル）を分けながら `dev`・`stg`・`prd` の3環境を展開する！

**ここが実務で非常に重要なポイントです。**
同じフォルダのコードを使って複数環境を `apply` するとき、`-state=...` を分けずに実行すると、前に作った `dev` のリソースが `prd` で上書き消去されてしまいます。環境ごとに別々の `.tfstate`（`tmp_out/dev.tfstate`, `stg.tfstate`, `prd.tfstate`）を指定して実行しましょう！

### 🔷 Terraform CLI を使う方
```bash
terraform -chdir=tf_work/step2_envs init
terraform -chdir=tf_work/step2_envs fmt
terraform -chdir=tf_work/step2_envs validate

# dev / stg / prd それぞれ独立した state と tfvars で apply する
terraform -chdir=tf_work/step2_envs apply -auto-approve   -var-file=envs/dev.tfvars -state=tmp_out/dev.tfstate

terraform -chdir=tf_work/step2_envs apply -auto-approve   -var-file=envs/stg.tfvars -state=tmp_out/stg.tfstate

terraform -chdir=tf_work/step2_envs apply -auto-approve   -var-file=envs/prd.tfvars -state=tmp_out/prd.tfstate
```

> *(※オフラインシミュレータを使う方は、以下で同じ3環境展開を実行できます)*
> ```bash
> for e in dev stg prd; do
>   python3 05_playground/scripts/simulate_terraform_local.py >     --dir tf_work/step2_envs --tfvars "envs/${e}.tfvars" --action apply
> done
> ```

生成された3つの環境ファイルを見比べてみましょう！
```bash
ls -l tf_work/step2_envs/tmp_out/*.json
cat tf_work/step2_envs/tmp_out/bsn-dev-api01.json
cat tf_work/step2_envs/tmp_out/bsn-prd-api01.json
```
1つの `main.tf` を一切書き換えることなく、`dev` は `bsn-dev-api01`（`instance_count: 1`, 閾値 `90%`）、`prd` は `bsn-prd-api01`（`instance_count: 2` の冗長構成, 閾値 `80%`）と共通5タグが完璧に出し分けられました！

---

## Step 4. わざと規約違反の変数を入れて `validation` に弾かれる動きを確かめる

試しにコマンドラインから `env="production"`（4文字以上）を渡して `plan` してみましょう。
```bash
terraform -chdir=tf_work/step2_envs plan -var-file=envs/dev.tfvars -var="env=production"
```
**`Invalid value for variable: env は dev / stg / prd の3文字コードのいずれかを指定してください。`** と即座にブロックされましたね！これがコードによるガードレールの威力です。

---

## Step 5. 静的リンター検査を通して PR セルフマージする

同梱の Terraform 基本設計リンター `inspect_tf_basics.py` で、ハードコード残存・必須5タグ・機密未混入を検査します。

```bash
python3 05_playground/scripts/inspect_tf_basics.py --dir tf_work/step2_envs
```
`✅ PASS` を確認したら、`git status` で `tmp_out/`（`.tfstate` や出力JSON）が除外されていることを確かめてコミット＆PRセルフマージします。

```bash
git status
git add tf_work/step2_envs/*.tf tf_work/step2_envs/envs/*.tfvars
git commit -m "Course 0 Vol.3 第2コマ：3文字コード変数化と dev/stg/prd の tfvars 環境分離を実装"
git push -u origin feature/vol3-vars-and-tfvars
```
（※GitHubでPRマージ後、`git checkout main && git pull origin main` で同期します。`tf_work/step2_envs` は第4コマでさらに拡張します！）
