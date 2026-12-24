# 第2コマ：Log Pipeline のコード化と file() 外部読み込みによる Grok 記号衝突回避（約35分）

前巻（Vol.1 第3コマ）で構築した決済サービス **`Bison`（`bsn`）** のレガシー決済GWログ用 Grok Pipeline を、Terraform の **`datadog_logs_custom_pipeline`** リソースとしてコード化します。

座学③で学んだ通り、Datadog Grok の `%{word:...}` を `.tf` ファイルの文字列リテラル内にそのまま貼り付けると、Terraform 自身のテンプレートディレクティブ `%{...}` と激突して構文エラーになります。**`file()` 関数による外部 `.grok` ファイル読み込み** でスマートかつ安全に解決しましょう！

---

## Step 1. 作業ブランチを切り、外部 Grok ファイルを確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol2-pipeline-as-code

cat iac_work/grok_rules/bison_pgw.grok
```

`iac_work/grok_rules/bison_pgw.grok` には、Vol.1 で100%パース成功を確認した素の Grok ルールが1行そのまま格納されています。二重エスケープ（`%%{...}` や `\"`）が一切不要なため、とても読みやすく保守しやすい状態です。

---

## Step 2. `iac_work/pipelines_bsn.tf` を新規作成する

`iac_work/pipelines_bsn.tf` を作成し、Grok Parser と 3種の Remapper（Date / Status / Service）を持つ `datadog_logs_custom_pipeline` を実装します。

```bash
cat << 'EOF' > iac_work/pipelines_bsn.tf
resource "datadog_logs_custom_pipeline" "bison_legacy_pgw" {
  name       = "[TerraMart][${var.env}][bsn] Bison Legacy Gateway Log Pipeline"
  is_enabled = true

  filter {
    query = "source:legacy-pgw env:${var.env}"
  }

  processor {
    grok_parser {
      name       = "Parse Bison legacy gateway text format"
      is_enabled = true
      source     = "message"
      samples = [
        "2026-12-24T07:12:19Z [ERROR] host=bsn-prd-api01 env=prd sys=bsn code=PGW_502_BAD_GATEWAY latency=4210ms msg="Upstream payment gateway returned 502""
      ]

      grok {
        support_rules = ""
        # ★ HCL の %{...} テンプレート構文との衝突を避けるため file() で外部ファイルから読み込む！
        match_rules   = trimspace(file("${path.module}/grok_rules/bison_pgw.grok"))
      }
    }
  }

  processor {
    date_remapper {
      name       = "Promote log_timestamp to official timestamp"
      is_enabled = true
      sources    = ["log_timestamp"]
    }
  }

  processor {
    status_remapper {
      name       = "Promote log_level to official status"
      is_enabled = true
      sources    = ["log_level"]
    }
  }

  processor {
    service_remapper {
      name       = "Map sys_code to service"
      is_enabled = true
      sources    = ["sys_code"]
    }
  }
}
EOF
```

---

## Step 3. エスケープ衝突リンター検査と `stg` への反映を確認する！

同梱の `inspect_hcl_and_security.py --mode pipeline` は、`.tf` 内に生の未エスケープ `%{word:...}` が混入していないか、`file()` 参照先の `.grok` ファイルが実在して正しくコンパイルできるか、Remapper の順序が正しいかを一括検査します。

```bash
set -a && source .env && set +a

python3 05_playground/scripts/inspect_hcl_and_security.py   --mode pipeline   --dir iac_work
```

`✅ PASS` を確認したら、`stg` 環境へ `plan` / `apply` します。
* **Terraform CLI の方**：`terraform -chdir=iac_work apply -auto-approve -var-file=envs/stg.tfvars -state=tmp_out/stg.tfstate`
* **オフラインシミュレータの方**：`python3 05_playground/scripts/simulate_drift_and_plan.py --dir iac_work --tfvars envs/stg.tfvars --action apply`

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add iac_work/pipelines_bsn.tf
git commit -m "Course 2 Vol.2 第2コマ：file() 外部読み込みによる Bison Grok Log Pipeline コード化を実装"
git push -u origin feature/c2vol2-pipeline-as-code
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
