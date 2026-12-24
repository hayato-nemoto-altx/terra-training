# 第6コマ：.tf コンフリクト解消とサービス別ファイル分割・for_each 一括量産（約40分）

システムが増えるにつれて全員が1つの `monitors.tf` に追記し続けると、毎回 Git コンフリクトが起きます。さらに「CPU使用率・メモリ使用率・未処理キュー滞留」のように同じ構造のモニターをコピペで何個も並べるとファイルが数百行に膨れ上がります。

第6コマでは、①1人2役で `.tf` ファイルのコンフリクトを安全に解消したあと、②**3文字システムコード別ファイル分割（`monitors_cht.tf` / `monitors_bvr.tf`）** と、③**`for_each` による `Beaver`（`bvr`）在庫ワーカー監視のスマートな一括量産** を実装します！

---

## Step 1. 1人2役で `.tf` のコンフリクトを体験し、綺麗に解消する

1. まず **Aさん役** として `iac_work/monitors.tf` の `renotify_interval` を `30` ➔ **`60`** に変更し、PR で先に `main` へマージします。
   ```bash
   git checkout main
   git pull origin main
   git checkout -b feature/c2vol2-hcl-member-a
   sed -i 's/renotify_interval   = 30/renotify_interval   = 60/' iac_work/monitors.tf
   git add iac_work/monitors.tf
   git commit -m "Aさん：Cheetah 再通知間隔を60分に変更"
   git push -u origin feature/c2vol2-hcl-member-a
   ```
   （※GitHub で PR を作成し、**先に `Merge pull request` まで完了** させてください！）

2. 次に **`git pull` しない古い `main`** から **Bさん役** のブランチを切り、同じ行を `15` に書き換えてコンフリクトを起こします。
   ```bash
   git checkout main
   # ★あえて git pull しない！
   git checkout -b feature/c2vol2-split-and-foreach
   sed -i 's/renotify_interval   = 30/renotify_interval   = 15/' iac_work/monitors.tf
   git add iac_work/monitors.tf
   git commit -m "Bさん：Cheetah 再通知間隔を15分に短縮"
   ```

3. `origin/main` をマージしてコンフリクトを発生させ、VS Code で `<<<<<<<` / `=======` / `>>>>>>>` マーカーをすべて削除して合意値 **`renotify_interval = 20`** の1行だけに整えて保存します。
   ```bash
   git fetch origin
   git merge origin/main || true
   # VS Code で iac_work/monitors.tf のコンフリクトマーカーを解消して renotify_interval = 20 にして保存！
   ```

---

## Step 2. システムコード別に `.tf` を分割し、`for_each` で `Beaver`（`bvr`）監視を一括量産する！

今後 Cheetah 担当者と Beaver 担当者が二度と衝突しないよう、まず `monitors.tf` を **`monitors_cht.tf`** にリネーム（`git mv`）します！

```bash
git mv iac_work/monitors.tf iac_work/monitors_cht.tf
```

そして新たに在庫引当ワーカー **`Beaver`（`bvr`）** 専用の **`iac_work/monitors_bvr.tf`** を作成し、**`for_each`** を使って3種類のメトリクス監視（CPU高負荷・メモリ逼迫・引当キュー滞留）をたった1つの `resource "datadog_monitor"` ブロックで一括量産しましょう！

```bash
cat << 'EOF' > iac_work/monitors_bvr.tf
locals {
  beaver_metric_monitors = {
    cpu_high = {
      title    = "CPU高負荷継続"
      metric   = "system.cpu.user"
      warning  = 75
      critical = 90
      unit     = "%"
    }
    mem_usable_low = {
      title    = "メモリ使用率逼迫"
      metric   = "system.mem.pct_usable"
      warning  = 80
      critical = 92
      unit     = "%"
    }
    queue_backlog = {
      title    = "在庫引当キュー滞留"
      metric   = "terra.beaver.pending_jobs"
      warning  = 100
      critical = 300
      unit     = "jobs"
    }
  }
}

resource "datadog_monitor" "beaver_metrics" {
  for_each = local.beaver_metric_monitors

  name  = "[TerraMart][${var.env}][bvr] Beaver ${each.value.title} ({{host.name}})"
  type  = "query alert"
  query = "avg(last_5m):avg:${each.value.metric}{env:${var.env},sys_code:bvr} by {host} >= ${each.value.critical}"

  message = <<-EOT
    {{#is_alert}}
    🚨 [CRITICAL][${var.env}] Beaver (bvr) ${each.value.title}: host={{host.name}} ({{value}} ${each.value.unit} >= ${each.value.critical})
    通知先: @webhook-terra-canyon-${var.env} @platform-ops
    {{/is_alert}}
    {{#is_warning}}
    ⚠️ [WARNING][${var.env}] Beaver (bvr) ${each.value.title} 予兆: host={{host.name}} #alert-terramart-sre
    {{/is_warning}}
    {{#is_recovery}}
    ✅ [RESOLVED][${var.env}] Beaver (bvr) ${each.value.title} 復旧: host={{host.name}} @webhook-terra-canyon-${var.env}
    {{/is_recovery}}
  EOT

  monitor_thresholds {
    critical = each.value.critical
    warning  = each.value.warning
  }

  tags = [
    "tenant:terramart",
    "system:beaver",
    "sys_code:bvr",
    "env:${var.env}",
    "monitor_key:${each.key}",
    "managed_by:terraform",
  ]
}
EOF
```

---

## Step 3. コンフリクト記号ゼロ＆`for_each` 構造検査を通して PR マージする！

```bash
python3 05_playground/scripts/inspect_hcl_and_security.py   --mode for-each   --dir iac_work

python3 05_playground/scripts/simulate_drift_and_plan.py   --dir iac_work   --tfvars envs/stg.tfvars   --action plan
```
`for_each` のおかげで、`datadog_monitor.beaver_metrics["cpu_high"]`、`["mem_usable_low"]`、`["queue_backlog"]` の3モニターがコピペゼロで展開されているのが確認できます！

```bash
git status
git add iac_work/monitors_cht.tf iac_work/monitors_bvr.tf
git commit -m "Course 2 Vol.2 第6コマ：コンフリクト解消・システム別ファイル分割と Beaver for_each 監視量産"
git push -u origin feature/c2vol2-split-and-foreach
```
GitHub で PR をマージ後、`git checkout main && git pull origin main` で同期します。
