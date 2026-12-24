# 第4コマ：ステート分離による stg 先行検証から prd 適用・即 main マージ運用（約35分）

ここまで第1〜3コマでは、すべて検証環境（`envs/stg.tfvars` ＋ `tmp_out/stg.tfstate`）に対してリソースを作ってきました。本番環境（`prd`）にはまだ1つもデプロイしていません。

第4コマでは、監視閾値のチューニング変更を題材に、現場のゴールデンルールである **「① `stg` 環境で先行 `apply` 検証 ➔ ② `prd` の `plan` 差分（`0 to destroy`）を確認 ➔ ③ `prd` 独立ステートへ `apply` ➔ ④ 放置せず即座に `main` ブランチへ PR マージ」** の一連のリリース手順を実践します！

---

## Step 1. 作業ブランチを切り、`stg` と `prd` のパラメータ差分（`.tfvars`）を確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol2-stg-to-prd-release

cat iac_work/envs/stg.tfvars
cat iac_work/envs/prd.tfvars
```

`stg.tfvars` と `prd.tfvars` を見比べると、`canyon_ingest_url` の向き先（`cny-stg-apigw01` vs `cny-prd-apigw01`）や閾値が環境ごとに分離されています。
今回は本番リリースにあたり、`Cheetah`（`cht`）注文APIの本番 Critical 閾値をより早期に検知できるよう、`iac_work/envs/prd.tfvars` の `cht_critical_threshold` を `5` ➔ **`4`** に変更し、`iac_work/envs/stg.tfvars` 側も先行テスト用に `8` ➔ **`6`** へ変更して保存しましょう。

```hcl
# iac_work/envs/stg.tfvars
dd_site                = "ap1.datadoghq.com"
env                    = "stg"
canyon_ingest_url      = "https://cny-stg-apigw01.example.com/ingest"
cht_warning_threshold  = 3
cht_critical_threshold = 6
```

```hcl
# iac_work/envs/prd.tfvars
dd_site                = "ap1.datadoghq.com"
env                    = "prd"
canyon_ingest_url      = "https://cny-prd-apigw01.example.com/ingest"
cht_warning_threshold  = 2
cht_critical_threshold = 4
```
（※実トライアル環境の方は `dd_site` をご自身の `.env` の `DD_SITE` と一致させてください。）

---

## Step 2. `stg` ステートへの先行更新（`~ update in-place`）を実行する

```bash
set -a && source .env && set +a

# オフラインシミュレータ（または terraform -chdir=iac_work apply -var-file=envs/stg.tfvars -state=tmp_out/stg.tfstate）
python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/stg.tfvars   --action apply
```
`stg` 側のモニターだけが `~ update in-place`（`0 to destroy`）で安全に更新されました！

---

## Step 3. `prd` 独立ステートで `plan` を監査してから初回本番 `apply` を実行する！

次に、**`stg.tfstate` とは完全に分離された本番用ステート（`tmp_out/prd.tfstate`）** に対して、まず必ず **`plan`** を実行します。

```bash
python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/prd.tfvars   --action plan
```
（Terraform CLI の方は `terraform -chdir=iac_work plan -var-file=envs/prd.tfvars -state=tmp_out/prd.tfstate`）

* `stg` のリソースが消されたり上書きされたりせず、`[TerraMart][prd][cht]...` や `terra-canyon-prd` 等、**`prd` 専用のリソース4点が新規 `+ create`（`0 to destroy`）されること** を指差し確認します。
* 確認できたら本番 `apply` を実行し、直後に `--assert-no-drift` で `stg` と `prd` の両ステートがコードと100%一致していることを証明します！

```bash
python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/prd.tfvars   --action apply

# stg / prd 両方のステートがコードと差分ゼロ（No changes）であることを検査！
python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/stg.tfvars   --assert-no-drift

python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/prd.tfvars   --assert-no-drift
```

---

## Step 4. 適用完了直後に PR を作成して即座に `main` へマージする！

本番 `apply` が終わったブランチを放置せず、その場でコミット＆プッシュして `main` へマージします（`git status` で `tmp_out/*.tfstate` が除外されていることを必ず確認！）。

```bash
git status
git add iac_work/envs/stg.tfvars iac_work/envs/prd.tfvars
git commit -m "Course 2 Vol.2 第4コマ：stg先行検証とステート分離による prd 初回リリース完了"
git push -u origin feature/c2vol2-stg-to-prd-release
```
GitHub で PR をマージ後、`git checkout main && git pull origin main` を実行します。これで **`main` ブランチ ＝ 現在の本番正本** の状態が確立されました！
