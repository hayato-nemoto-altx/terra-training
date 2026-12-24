# 第7コマ：Provider v3➔v4 廃止属性修正と git revert による安全な切り戻し（約35分）

長期運用で必ず訪れる2つのイベントが、**「Terraform Provider のメジャーバージョンアップに伴う廃止属性の移行」** と **「誤った監視設定をリリースして誤報嵐が起きた際の緊急切り戻し（Rollback）」** です。第7コマではこの2つを一気に体得します！

---

## 前半：Provider v3 時代のレガシー `.tf` を v4 標準構文へアップグレードする

### Step 1. 作業ブランチを切り、v3 時代の廃止構文がエラーになる様子を確認する
```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol2-v4-migration

mkdir -p legacy_upgrade_work
cp 05_playground/legacy_v3_sample/legacy_monitors.tf legacy_upgrade_work/monitors_mesa_self.tf
```

まずはコピーした直後のファイルに Provider v4 移行チェッカーをかけてみましょう！

```bash
python3 05_playground/scripts/inspect_hcl_and_security.py   --mode v4-upgrade   --dir legacy_upgrade_work
```

古い Provider（v2/v3系）で書かれた3箇所の非互換・廃止属性が検出されました！
1. **`version = "~> 3.0"`** になっている ➔ `"~> 4.10"` へ更新する。
2. **`thresholds = { critical = 90, warning = 75 }`（`=` 付きのマップ属性）** ➔ v4 で完全廃止！`=` のないブロック構文 **`monitor_thresholds { critical = 90 warning = 75 }`** へ書き換える。
3. **`locked = true`（廃止された編集ロック属性）** ➔ v4 で廃止されたため行ごと削除する（権限制御が必要な場合は `restricted_roles` 等を使う仕様へ変更）。

### Step 2. Provider v4 標準構文へ書き換えて検査をパスさせる
VS Code で `legacy_upgrade_work/monitors_mesa_self.tf` を以下のように修正して保存します。

```hcl
terraform {
  required_version = ">= 1.5.0"
  required_providers {
    datadog = {
      source  = "DataDog/datadog"
      version = "~> 4.10"
    }
  }
}

resource "datadog_monitor" "mesa_eap_cpu_high" {
  name  = "[Platform][prd][msa] Mesa 取込AP CPU高負荷 ({{host.name}})"
  type  = "query alert"
  query = "avg(last_5m):avg:system.cpu.user{env:prd,sys_code:msa} by {host} >= 90"

  message = "🚨 [CRITICAL][prd] Mesa 取込AP ({{host.name}}) のCPU使用率が90%を超過しました。 @platform-ops"

  monitor_thresholds {
    critical = 90
    warning  = 75
  }

  tags = [
    "tenant:platform",
    "system:mesa",
    "sys_code:msa",
    "env:prd",
    "managed_by:terraform",
  ]
}
```

もう一度検査を実行して合格を確認し、一度 `main` へ PR マージします。
```bash
python3 05_playground/scripts/inspect_hcl_and_security.py   --mode v4-upgrade   --dir legacy_upgrade_work

git add legacy_upgrade_work/monitors_mesa_self.tf
git commit -m "Course 2 Vol.2 第7コマ前半：Provider v3 廃止属性(thresholds/locked)を v4 構文へ移行"
git push -u origin feature/c2vol2-v4-migration
```
（※GitHub で PR をマージし、`git checkout main && git pull origin main` で手元を最新化します！）

---

## 後半：誤った閾値変更（誤報嵐）を `git revert` で安全に切り戻す！

### Step 3. わざと「閾値を `15%` に下げすぎる設定ミス」を `main` に入れてしまう
誰かが `legacy_upgrade_work/monitors_mesa_self.tf` の Critical 閾値を誤って `90` ➔ **`15`**（平常時でも常時鳴りっぱなしになる異常値！）に変えてマージしてしまった事故を再現します。

```bash
git checkout -b feature/bad-threshold-change
sed -i 's/critical = 90/critical = 15/' legacy_upgrade_work/monitors_mesa_self.tf
sed -i 's/>= 90/>= 15/' legacy_upgrade_work/monitors_mesa_self.tf
sed -i 's/warning  = 75/warning  = 10/' legacy_upgrade_work/monitors_mesa_self.tf
git add legacy_upgrade_work/monitors_mesa_self.tf
git commit -m "誤設定コミット：Mesa CPU閾値を15%に下げすぎ"
git push -u origin feature/bad-threshold-change
```
（※GitHub でそのまま `main` へマージし、手元で `git checkout main && git pull origin main` を実行してください。）

### Step 4. 手作業の記憶に頼らず `git revert` で正確に打ち消して切り戻す！
本番で誤報が鳴り響いている緊急時、手で数値を書き直そうとすると「あれ、元の Warning 閾値は `70` だっけ？`75` だっけ？」と二次ミスを起こします。**`git revert`** を使って直前の誤コミットを機械的・正確に打ち消しましょう！

```bash
git checkout -b hotfix/revert-bad-threshold

# 直前のコミット履歴を確認し、一番上の誤設定コミットを打ち消す新しいコミットを自動生成する
git log -n 2 --oneline
git revert HEAD --no-edit
```

`cat legacy_upgrade_work/monitors_mesa_self.tf` を見てください！1文字の狂いもなく元の `critical = 90` / `warning = 75` に戻っており、しかも `git log` には「いつ誤設定が入り、いつ `Revert` で切り戻したか」の監査証跡が綺麗に残っています！

```bash
python3 05_playground/scripts/inspect_hcl_and_security.py   --mode v4-upgrade   --dir legacy_upgrade_work

git push -u origin hotfix/revert-bad-threshold
```
GitHub で緊急切り戻し PR をマージし、`git checkout main && git pull origin main` を実行しましょう！（実運用ではこの直後に `terraform apply` を流すことで1分以内に誤報嵐が鎮火します。）
