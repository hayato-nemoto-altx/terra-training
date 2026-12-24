# 第3コマ：plan 差分の読み解き（安全な更新 `~` と危険な再作成 `-/+` の見極め）（約35分）

インフラエンジニアが本番環境へ Terraform を流すとき、一番冷や汗をかく瞬間が **「設定を1箇所変えただけなのに、本番データベースやサーバが削除＆再作成（`-/+`）されてしまう事故」** です。

第3コマでは、外部プロバイダのダウンロードすら不要な Terraform 組込リソース（`terraform_data`）で 2層DBクラスタ **`Caldera`（`cld-prd-db01`）** をモデル化し、**「無停止で済む安全な更新（`~`）」** と **「本番DBを吹き飛ばす危険な再作成（`-/+`）」** を自分の目で `plan` から見抜いて阻止する訓練を行います！

---

## Step 1. 作業ブランチを切り、`Caldera` DBモデルを初期デプロイする

```bash
git checkout main
git pull origin main
git checkout -b feature/vol3-plan-diff-reading

mkdir -p tf_work/step3_plan_diff
cp 05_playground/terraform_step3/*.tf tf_work/step3_plan_diff/
```

VS Code で `tf_work/step3_plan_diff/main.tf` を開いて構造を確認しましょう。
* **`triggers_replace`**（変更するとリソースの再作成が必要な「不変属性」）：`cluster_identifier`（DB識別子）や `engine_major_version`（DBメジャーバージョン）が登録されています。
* **`input`**（無停止でその場更新できる「可変運用パラメータ」）：`cpu_critical_percent`（監視閾値）や `backup_retention_days`（バックアップ保持日数）が登録されています。

まずは初期状態で本番DBクラスタ（`cld-prd-db01`）を作成（`apply`）します。

```bash
# Terraform CLI の方（外部通信不要で即 init & apply できます！）
terraform -chdir=tf_work/step3_plan_diff init
terraform -chdir=tf_work/step3_plan_diff apply -auto-approve -state=tmp_out/caldera_prd.tfstate
```
> *(※シミュレータの方：`python3 05_playground/scripts/simulate_terraform_local.py --dir tf_work/step3_plan_diff --action apply`)*

---

## Step 2. ケースA：安全なインプレース更新（`~ update in-place`）を確認する

運用チームから「`Caldera` 本番DBのバックアップ保持日数を `7日` ➔ `14日` に延ばし、CPU Critical閾値を `85%` ➔ `80%` に引き下げたい」と依頼が来ました。

`tf_work/step3_plan_diff/variables.tf` を開き、以下の2つの `default` 値を変更して保存します。
* `cpu_critical_percent` の `default`：`85` ➔ **`80`**
* `backup_retention_days` の `default`：`7` ➔ **`14`**

まだ `apply` はせず、**必ず先に `plan` を打って差分記号を読みます！**

```bash
terraform -chdir=tf_work/step3_plan_diff plan -state=tmp_out/caldera_prd.tfstate
```
> *(※シミュレータの方：`python3 05_playground/scripts/simulate_terraform_local.py --dir tf_work/step3_plan_diff --action plan`)*

### `plan` の読み解きポイント
* リソース名の先頭が黄色の **`~ update in-place`** になっています。
* 末尾のサマリーが **`Plan: 0 to add, 1 to change, 0 to destroy.`**（削除 `0` 件！）です。
* これなら本番DBを止めることなく安全に反映できます！

---

## Step 3. ケースB：【危険体験】うっかり識別子を変えて `-/+`（再作成）を引き起こす！

ここで、「ついでに `cluster_identifier` の名前も `"cld-prd-db01"` から `"cld-prd-aurora01"` に変えちゃおう」と誰かが `variables.tf` を書き換えたとします。実際に `tf_work/step3_plan_diff/variables.tf` の `cluster_identifier` の `default` を `"cld-prd-aurora01"` に書き換えて保存し、**`apply` は絶対にせず `plan` だけ** を打ってみましょう！

```bash
terraform -chdir=tf_work/step3_plan_diff plan -state=tmp_out/caldera_prd.tfstate
```

### 画面に出た警告サインを隅々まで観察してください！
1. 先頭記号が **`-/+ destroy and then create replacement`** に豹変しました！
2. `triggers_replace` の横に赤字で **`# forces replacement`（再作成を強制！）** と出ています。
3. そして末尾のサマリーが **`Plan: 1 to add, 0 to change, 1 to destroy.`** になっています！

もしこれを本番の RDS / Aurora（`Caldera`）でよく見ずに `apply` していたら、**何百万件ものアラート履歴が入った現行DB `cld-prd-db01` が削除（Destroy）され、空っぽの新規DBが作られる大惨事** になるところでした。`plan` を読む習慣があなたと本番環境を救った瞬間です！

---

## Step 4. 危険な変更だけを元に戻し、`0 to destroy` を確認して安全に反映する

1. `tf_work/step3_plan_diff/variables.tf` の `cluster_identifier` の `default` を元の **`"cld-prd-db01"`** に戻して保存します（Step 2 の `cpu_critical_percent = 80` と `backup_retention_days = 14` は残します）。
2. もう一度 `plan` を実行し、**`~ update in-place`** かつ **`0 to destroy`** に戻ったことを自分の目で指差し確認します！
   ```bash
   terraform -chdir=tf_work/step3_plan_diff plan -state=tmp_out/caldera_prd.tfstate
   ```
3. 安全を確認できたら `apply` を実行して変更を反映します。
   ```bash
   terraform -chdir=tf_work/step3_plan_diff apply -auto-approve -state=tmp_out/caldera_prd.tfstate
   ```

---

## Step 5. 差分監査メモを作成して PR セルフマージする

学んだ見極め基準を `tf_work/step3_plan_diff/plan_review_note.json` に記録しておきましょう。

```bash
cat << 'EOF' > tf_work/step3_plan_diff/plan_review_note.json
{
  "target_system": "caldera",
  "sys_code": "cld",
  "safe_in_place_symbol": "~",
  "dangerous_replace_symbol": "-/+",
  "pre_apply_mandatory_check": "0 to destroy",
  "updated_parameters": {
    "cpu_critical_percent": 80,
    "backup_retention_days": 14
  }
}
EOF

python3 -m json.tool tf_work/step3_plan_diff/plan_review_note.json > /dev/null
```

`git status` で `.tfstate` が含まれていないことを確認し、コミット＆PRセルフマージを行います。

```bash
git status
git add tf_work/step3_plan_diff/*.tf tf_work/step3_plan_diff/plan_review_note.json
git commit -m "Course 0 Vol.3 第3コマ：Caldera 閾値・保持日数の安全なインプレース更新(~)と差分監査記録"
git push -u origin feature/vol3-plan-diff-reading
```
（※GitHubでPRマージ後、`git checkout main && git pull origin main` で同期します。）
