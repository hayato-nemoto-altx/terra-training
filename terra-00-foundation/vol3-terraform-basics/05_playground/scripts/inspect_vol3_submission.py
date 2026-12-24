#!/usr/bin/env python3
"""Course 0 / Vol.3 総仕上げ演習（第5コマ）用：Canyon マルチ環境 Terraform コード一式＆進捗確認表セルフチェッカー"""
import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_tf_basics import inspect_tf_directory
from simulate_terraform_local import parse_simple_kv


def check_canyon_tf(tf_dir: Path) -> list[str]:
    issues = inspect_tf_directory(tf_dir, require_outputs=True)
    if issues:
        return issues

    vars_txt = (tf_dir / "variables.tf").read_text(encoding="utf-8")
    main_txt = (tf_dir / "main.tf").read_text(encoding="utf-8")
    out_txt = (tf_dir / "outputs.tf").read_text(encoding="utf-8")

    # 1. Check canyon_signing_key variable is sensitive and has NO default
    m_key = re.search(r'variable\s+"canyon_signing_key"\s*\{(.*?)\n\}', vars_txt, flags=re.DOTALL)
    if not m_key:
        issues.append(f"[{tf_dir / 'variables.tf'}] `variable \"canyon_signing_key\"` が定義されていません。")
    else:
        kbody = m_key.group(1)
        if not re.search(r"sensitive\s*=\s*true", kbody):
            issues.append(f"[{tf_dir / 'variables.tf'}] `canyon_signing_key` に `sensitive = true` を設定してください。")
        if re.search(r"\bdefault\s*=", kbody):
            issues.append(f"[{tf_dir / 'variables.tf'}] `canyon_signing_key` に `default` 値を設定しないでください（環境変数注入を強制するため）。")

    # 2. Check validation blocks exist
    if vars_txt.count("validation") < 2:
        issues.append(f"[{tf_dir / 'variables.tf'}] `sys_code` と `env` の両方に `validation` ブロックを実装してください。")

    # 3. Check raw signing key is not dumped directly without hashing
    if re.search(r'signing_key\s*=\s*var\.canyon_signing_key\b', main_txt):
        issues.append(f"[{tf_dir / 'main.tf'}] JSON出力内に生の `var.canyon_signing_key` を直接書き出さないでください（`sha256(...)` 等を使用）。")

    # 4. Check >= 4 outputs
    out_count = len(re.findall(r'output\s+"[a-zA-Z0-9_]+"', out_txt))
    if out_count < 4:
        issues.append(f"[{tf_dir / 'outputs.tf'}] 指定の4つ以上の `output` を定義してください（現在: {out_count}個）。")

    # 5. Check dev / stg / prd tfvars
    expected_envs = {
        "dev": {"replicas": 1, "waf": "count"},
        "stg": {"replicas": 1, "waf": "block"},
        "prd": {"replicas": 2, "waf": "block"},
    }
    for env_name, spec in expected_envs.items():
        p = tf_dir / "envs" / f"{env_name}.tfvars"
        if not p.exists():
            issues.append(f"[{p}] 環境別ファイル `{env_name}.tfvars` が見つかりません。")
            continue
        kv = parse_simple_kv(p.read_text(encoding="utf-8"))
        if kv.get("sys_code") != "cny":
            issues.append(f"[{p}] `sys_code = \"cny\"` を指定してください。")
        if kv.get("env") != env_name:
            issues.append(f"[{p}] `env = \"{env_name}\"` を指定してください。")
        if kv.get("ha_replicas") != spec["replicas"]:
            issues.append(f"[{p}] `ha_replicas` は `{spec['replicas']}` を指定してください（現在: {kv.get('ha_replicas')}）。")
        if kv.get("waf_mode") != spec["waf"]:
            issues.append(f"[{p}] `waf_mode` は `\"{spec['waf']}\"` を指定してください（現在: {kv.get('waf_mode')}）。")
        cidrs = kv.get("allowed_source_cidrs", [])
        if not cidrs or "0.0.0.0/0" in cidrs:
            issues.append(f"[{p}] `allowed_source_cidrs` が未設定か、`0.0.0.0/0`（フルオープン）が含まれています。")
        if "canyon_signing_key" in kv:
            issues.append(f"[{p}] `.tfvars` 内に `canyon_signing_key` を直書きしないでください！")

    return issues


def check_report(rep_path: Path) -> list[str]:
    if not rep_path.exists():
        return [f"レポートファイルが見つかりません: {rep_path}"]
    txt = rep_path.read_text(encoding="utf-8")
    issues = []
    if "TODO:" in txt or "TODO：" in txt:
        issues.append(f"[{rep_path}] 未記入の `TODO:` が残っています。")
    if re.search(r"\|\s*FALSE\s*\|", txt):
        issues.append(f"[{rep_path}] Terraform 進捗確認表にまだ `FALSE` の行が残っています（全6項目完了後にすべて `TRUE` へ更新してください）。")
    true_rows = len(re.findall(r"\|\s*TRUE\s*\|", txt))
    if true_rows < 6:
        issues.append(f"[{rep_path}] Terraform 進捗確認表の完了行数 (`TRUE`) が不足しています（現在: {true_rows}/6）。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 0 / Vol.3 総仕上げ演習セルフチェッカー")
    parser.add_argument("--tf-dir", required=True, help="tf_work/capstone_gateway のパス")
    parser.add_argument("--report", required=True, help="reports/vol3_capstone_report.md のパス")
    args = parser.parse_args()

    all_issues = []
    all_issues.extend(check_canyon_tf(Path(args.tf_dir)))
    all_issues.extend(check_report(Path(args.report)))

    print("=== Course 0 / Vol.3 総仕上げ演習 セルフチェック結果 ===")
    if all_issues:
        print(f"\n❌ {len(all_issues)} 件の修正ポイントが見つかりました:")
        for iss in all_issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ [1/3] Canyon (cny) Terraform HCL 構成・入力バリデーション・必須5共通タグ OK")
    print("  ✅ [2/3] dev/stg/prd 環境差分 (HA冗長・WAFモード・IP制限) ＆ 署名キー非直書き保護 OK")
    print("  ✅ [3/3] Terraform 進捗確認表 全6項目コンプリート ＆ 完了レポート OK")
    print("\n🎉 Course 0 / Vol.3 総仕上げ演習（および Course 0 全17コマ）の全検査項目をクリアしました！")


if __name__ == "__main__":
    main()
