# 第5コマ：GUI 手動変更（ドリフト）の plan 検知とコード整合対応（約40分）

チーム運用を始めると必ず起きるのが **「昨日の深夜に誰かが Datadog の Web 画面（GUI）から直接モニター設定を書き換えてしまった（構成ドリフト）」** という事象です。

第5コマでは、2件の手動変更が発生したクラウド実態スナップショット（`05_playground/mock_remote_state/drifted_stg_state.json`）に対して `plan` を走らせてドリフトをあぶり出し、座学②で学んだ **「①危険な誤操作はコードで上書き修復する」「②妥当な緊急チューニングは `.tfvars` 側へ取り込んで差分ゼロ（`No changes`）に収束させる」** というハイブリッド解消を実践します！

---

## Step 1. 作業ブランチを切り、発生している2件の GUI ドリフトを `plan` で検知する！

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol2-reconcile-drift
```

昨夜、検証環境（`stg`）で負荷試験が行われた際、誰かが GUI 上でモニターを手動編集したとの連絡がありました。現在の `iac_work/` コードと、GUI 変更後のリモート状態 `05_playground/mock_remote_state/drifted_stg_state.json` を比較して `plan` 差分を出してみましょう！

```bash
python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/stg.tfvars   --remote-state 05_playground/mock_remote_state/drifted_stg_state.json   --action plan
```

### 検出された2箇所のドリフト（`~ update in-place`）を読み解こう！
ターミナルに表示された差分を見ると、1つのモニターの中で2つの手動変更が行われていたことが判明しました。

1. **`critical` 閾値のドリフト（クラウド実態：`12` vs コード：`6`）**
   - 変更履歴を確認したところ、「`stg` 環境では毎日深夜に負荷試験バッチを流すため、Critical 閾値は `6` ではなく `12` に引き上げておくのが妥当」と SRE チームで合意された正当なチューニングでした ➔ **【パターンB：コード（`envs/stg.tfvars`）側へ `12` を取り込むべき変更】**！
2. **`message` 通知先のドリフト（クラウド実態から `@webhook-terra-canyon-stg` が消えている！）**
   - 誰かがテスト中に「一旦 Webhook を外そう」と画面で消したまま、元に戻し忘れて帰宅してしまった危険なミスでした ➔ **【パターンA：コード通り `@webhook-terra-canyon-stg` 付きでクラウド側を上書き修復すべき変更】**！

---

## Step 2. 妥当な変更だけを `stg.tfvars` に取り込み、危険な通知欠落は `apply` で修復する！

まず、正当な閾値変更をコード正本へ反映するため、VS Code で `iac_work/envs/stg.tfvars` を開き、`cht_critical_threshold` を `6` ➔ **`12`** に更新して保存します。

```hcl
# iac_work/envs/stg.tfvars
dd_site                = "ap1.datadoghq.com"
env                    = "stg"
canyon_ingest_url      = "https://cny-stg-apigw01.example.com/ingest"
cht_warning_threshold  = 3
cht_critical_threshold = 12
```

この状態でもう一度リモート状態に対する `plan` を確認してみましょう！

```bash
mkdir -p tmp_out
cp 05_playground/mock_remote_state/drifted_stg_state.json tmp_out/reconciled_stg_state.json

python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/stg.tfvars   --remote-state tmp_out/reconciled_stg_state.json   --action plan
```
見てください！`critical` 閾値の差分が消え、**「消された `@webhook-terra-canyon-stg` を復活させる `message` の修復差分だけ」** に絞り込まれました！

そのまま `--action apply` を実行して `message` の欠落を修復し、最後に `--assert-no-drift` で完全一致（`No changes.`）を確認しましょう！

```bash
python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/stg.tfvars   --remote-state tmp_out/reconciled_stg_state.json   --action apply

python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/stg.tfvars   --remote-state tmp_out/reconciled_stg_state.json   --assert-no-drift
```
**`No changes. Your infrastructure matches the configuration.`** に収束しました！

---

## Step 3. ドリフト監査判断ログを記録して PR セルフマージする

どのようにドリフトを仕分けして解消したかを `iac_work/drift_resolution_record.json` に残してコミットします。

```bash
cat << 'EOF' > iac_work/drift_resolution_record.json
{
  "target_env": "stg",
  "detected_drifts": [
    {
      "attribute": "monitor_thresholds.critical",
      "remote_gui_value": 12,
      "previous_code_value": 6,
      "decision": "adopt_into_code",
      "reason": "夜間負荷試験の定常トラフィックを考慮した妥当な閾値調整のため stg.tfvars へ反映"
    },
    {
      "attribute": "message",
      "issue": "@webhook-terra-canyon-stg removed manually in GUI",
      "decision": "overwrite_with_terraform_apply",
      "reason": "テスト後の戻し忘れによる通知経路欠落事故のためコード正本で上書き復旧"
    }
  ]
}
EOF

python3 -m json.tool iac_work/drift_resolution_record.json > /dev/null
git status
git add iac_work/envs/stg.tfvars iac_work/drift_resolution_record.json
git commit -m "Course 2 Vol.2 第5コマ：GUIドリフトを検知し妥当な閾値取込とWebhook欠落修復を実施"
git push -u origin feature/c2vol2-reconcile-drift
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
