#!/usr/bin/env python3
"""Terraform (.tf / .tfvars) の構文バランス・必須5共通タグ・3文字コード規約・機密直書き未混入を検査する静的リンター"""
import argparse
from pathlib import Path
import re

REQUIRED_TAGS = ("tenant", "system", "sys_code", "env", "managed_by")
SECRET_ASSIGN_RE = re.compile(r'(secret|signing_key|api_key|password)\s*=\s*"[^"$]{6,}"', re.IGNORECASE)
CONFLICT_RE = re.compile(r"^(<{7}|={7}|>{7})", re.MULTILINE)


def check_brace_balance(path: Path, text: str) -> list[str]:
    issues = []
    # Strip line comments before counting braces
    cleaned = re.sub(r"#.*", "", text)
    if cleaned.count("{") != cleaned.count("}"):
        issues.append(f"[{path}] 波括弧 `{{` ({cleaned.count('{')}) と `}}` ({cleaned.count('}')}) の数が一致していません。")
    if cleaned.count("(") != cleaned.count(")"):
        issues.append(f"[{path}] 丸括弧 `(` と `)` の数が一致していません。")
    return issues


def inspect_tf_directory(tf_dir: Path, require_outputs: bool = False) -> list[str]:
    if not tf_dir.exists():
        return [f"ディレクトリが見つかりません: {tf_dir}"]

    issues = []
    tf_files = sorted(tf_dir.glob("*.tf"))
    tfvar_files = sorted(tf_dir.rglob("*.tfvars"))

    for req_f in ("versions.tf", "variables.tf", "main.tf"):
        if not (tf_dir / req_f).exists():
            issues.append(f"[{tf_dir}] 必須ファイル `{req_f}` が存在しません。")
    if require_outputs and not (tf_dir / "outputs.tf").exists():
        issues.append(f"[{tf_dir}] `outputs.tf` が存在しません。")

    combined_tf = ""
    for f in tf_files + tfvar_files:
        txt = f.read_text(encoding="utf-8")
        if CONFLICT_RE.search(txt):
            issues.append(f"[{f}] Git コンフリクトマーカーが残っています。")
        issues.extend(check_brace_balance(f, txt))
        if SECRET_ASSIGN_RE.search(txt):
            issues.append(f"[{f}] シークレットと思しき固定文字列が直書きされています！`TF_VAR_` 環境変数で渡してください。")
        if f.suffix == ".tf":
            combined_tf += "\n" + txt

    # Check 5 mandatory Terra tags in main.tf
    main_path = tf_dir / "main.tf"
    if main_path.exists():
        main_txt = main_path.read_text(encoding="utf-8")
        for tag in REQUIRED_TAGS:
            if not re.search(rf"\b{tag}\s*=", main_txt):
                issues.append(f"[{main_path}] `common_tags` に必須共通タグ `{tag}` が含まれていません。")
        if "${var.sys_code}-${var.env}-" not in main_txt:
            issues.append(f"[{main_path}] Terra 識別子フォーマット `${{var.sys_code}}-${{var.env}}-...` が使用されていません。")

    if require_outputs and (tf_dir / "outputs.tf").exists():
        out_txt = (tf_dir / "outputs.tf").read_text(encoding="utf-8")
        if "sensitive" not in out_txt:
            issues.append(f"[{tf_dir / 'outputs.tf'}] 機密出力値に `sensitive = true` が指定されていません。")

    # Ensure no .tfstate was placed directly outside tmp_out/
    leaked_states = [p for p in tf_dir.glob("*.tfstate*")]
    if leaked_states:
        issues.append(f"[{tf_dir}] 直下に `.tfstate` ファイル {[p.name for p in leaked_states]} が置かれています（`tmp_out/` 配下に分離するか削除してください）。")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Terra Terraform 基本設計＆セキュリティ静的リンター")
    parser.add_argument("--dir", required=True, help="検査対象の Terraform ディレクトリ")
    parser.add_argument("--require-outputs", action="store_true", help="outputs.tf と sensitive 指定を必須検査する")
    args = parser.parse_args()

    issues = inspect_tf_directory(Path(args.dir), require_outputs=args.require_outputs)
    print(f"=== Terraform HCL 静的検査: {args.dir} ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の指摘事項があります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ HCL 括弧バランス・必須ファイル構成 OK")
    print("  ✅ Terra 3文字コード識別子 (${var.sys_code}-${var.env}-*) ＆ 必須5共通タグ OK")
    print("  ✅ シークレット直書きゼロ ＆ State保護 OK")
    print("\n✅ PASS (Terra IaC 標準規約に準拠しています！)")


if __name__ == "__main__":
    main()
