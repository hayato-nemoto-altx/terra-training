#!/usr/bin/env python3
"""Course 2 / Vol.2 全コマ共通：Datadog Provider v4 HCL 構文・Grok エスケープ・Canyon 署名・for_each・廃止属性リンター"""
import argparse
from pathlib import Path
import re

CONFLICT_RE = re.compile(r"^(<{7}|={7}|>{7})", re.MULTILINE)
HARDCODED_CRED_RE = re.compile(r'\b(api_key|app_key|canyon_webhook_token)\s*=\s*"[^"$]{8,}"')
UNESCAPED_GROK_IN_TF_RE = re.compile(r'(?<!%)%\{(word|notSpace|integer|number|data|date)')


def strip_hcl_comments(text: str) -> str:
    lines = []
    for line in text.splitlines():
        s = line.lstrip()
        if s.startswith("#") or s.startswith("//"):
            continue
        lines.append(line)
    return "\n".join(lines)


def check_common_hcl_dir(tf_dir: Path) -> tuple[dict[str, str], list[str]]:
    if not tf_dir.exists():
        return {}, [f"ディレクトリが見つかりません: {tf_dir}"]
    issues = []
    tf_map: dict[str, str] = {}

    for p in sorted(list(tf_dir.glob("*.tf")) + list(tf_dir.rglob("*.tfvars"))):
        raw = p.read_text(encoding="utf-8")
        if CONFLICT_RE.search(raw):
            issues.append(f"[{p}] Git コンフリクトマーカーが残っています！")
        if HARDCODED_CRED_RE.search(raw):
            issues.append(f"[{p}] APIキーまたは Webhook トークンがコード内に直書きされています！環境変数から注入してください。")
        cleaned = strip_hcl_comments(raw)
        if cleaned.count("{") != cleaned.count("}"):
            issues.append(f"[{p}] 波括弧 `{{` ({cleaned.count('{')}) と `}}` ({cleaned.count('}')}) の数が一致していません。")
        if p.suffix == ".tf":
            if UNESCAPED_GROK_IN_TF_RE.search(cleaned):
                issues.append(f"[{p}] `.tf` 文字列内に生の Grok `%%{{...}}` が直書きされており HCL テンプレート構文と衝突します！`file()` で外部 `.grok` を読み込んでください。")
            tf_map[p.name] = cleaned

    leaked_state = list(tf_dir.glob("*.tfstate*"))
    if leaked_state:
        issues.append(f"[{tf_dir}] 直下に `.tfstate` が置かれています（`tmp_out/` 配下へ分離してください）。")

    return tf_map, issues


def inspect_by_mode(tf_dir: Path, mode: str) -> list[str]:
    tf_map, issues = check_common_hcl_dir(tf_dir)
    if issues:
        return issues
    combined = "\n".join(tf_map.values())

    # Provider v4 check
    if "DataDog/datadog" not in combined or ('"~> 3.' in combined):
        issues.append("`versions.tf` で `DataDog/datadog` の Provider v4 (`\"~> 4.10\"` 等) を指定してください。")

    if mode == "v4-upgrade":
        if re.search(r"\bthresholds\s*=\s*\{", combined):
            issues.append("廃止された v3 構文 `thresholds = { ... }` が残っています。`monitor_thresholds { ... }` ブロックへ修正してください。")
        if re.search(r"\blocked\s*=\s*(true|false)", combined):
            issues.append("廃止された v3 属性 `locked = ...` が残っています。削除してください。")
        if "monitor_thresholds" not in combined:
            issues.append("Provider v4 標準の `monitor_thresholds { ... }` ブロックが見つかりません。")
        return issues

    # Common checks for iac_work modes
    if 'api_url = "https://api.${var.dd_site}/"' not in combined:
        issues.append("`providers.tf` に `api_url = \"https://api.${var.dd_site}/\"` を設定してください。")

    if mode in ("starter", "pipeline", "webhook-dashboard", "for-each", "capstone"):
        if 'resource "datadog_monitor" "cheetah_order_error"' not in combined:
            issues.append("`datadog_monitor.cheetah_order_error` が定義されていません。")
        if "monitor_thresholds" not in combined:
            issues.append("`datadog_monitor` に Provider v4 標準の `monitor_thresholds` ブロックを記述してください。")
        if '.by(\\"host,error_code\\")' not in combined:
            issues.append("Multi Alert 用の `.by(\\\"host,error_code\\\")` がクエリに含まれていません。")
        for req_tag in ("tenant:terramart", "sys_code:cht", "env:${var.env}", "managed_by:terraform"):
            if req_tag not in combined:
                issues.append(f"Monitor の `tags` に必須共通タグ `{req_tag}` が不足しています。")
        if "{{#is_alert}}" not in combined or "@webhook-terra-canyon-${var.env}" not in combined:
            issues.append("Monitor の `message` に `{{#is_alert}}` 条件分岐および `@webhook-terra-canyon-${var.env}` を記述してください。")

    if mode in ("pipeline", "webhook-dashboard", "for-each", "capstone"):
        if 'resource "datadog_logs_custom_pipeline" "bison_legacy_pgw"' not in combined:
            issues.append("`pipelines_bsn.tf` に `datadog_logs_custom_pipeline.bison_legacy_pgw` が定義されていません。")
        if 'file("${path.module}/grok_rules/bison_pgw.grok")' not in combined:
            issues.append("Grok ルールは `file(\"${path.module}/grok_rules/bison_pgw.grok\")` で外部読み込みしてください。")
        if not (tf_dir / "grok_rules/bison_pgw.grok").exists():
            issues.append(f"`{tf_dir / 'grok_rules/bison_pgw.grok'}` が見つかりません。")
        for rem in ("date_remapper", "status_remapper", "service_remapper"):
            if rem not in combined:
                issues.append(f"Log Pipeline に `{rem}` プロセッサが含まれていません。")

    if mode in ("webhook-dashboard", "for-each", "capstone"):
        if 'resource "datadog_webhook" "terra_canyon"' not in combined:
            issues.append("`webhooks_canyon.tf` に `datadog_webhook.terra_canyon` が定義されていません。")
        for wh_req in ("X-Terra-Signature", "var.canyon_webhook_token", "Datadog/", '"datadog_webhook"'):
            if wh_req not in combined:
                issues.append(f"`datadog_webhook` 定義に Canyon 連携必須要素 `{wh_req}` が含まれていません。")
        if 'resource "datadog_dashboard_json" "zenith_portal_status"' not in combined:
            issues.append("`dashboards_zenith.tf` に `datadog_dashboard_json.zenith_portal_status` が定義されていません。")

    if mode in ("for-each", "capstone"):
        if (tf_dir / "monitors.tf").exists():
            issues.append("モノリシックな `monitors.tf` が残っています。`monitors_cht.tf` 等へシステムコード別に分割（リネーム）してください。")
        for req_f in ("monitors_cht.tf", "monitors_bvr.tf"):
            if req_f not in tf_map:
                issues.append(f"システム別分割ファイル `{req_f}` が見つかりません。")
        if "for_each" not in tf_map.get("monitors_bvr.tf", ""):
            issues.append("`monitors_bvr.tf` で `for_each` を使ったメトリクスモニター量産が実装されていません。")

    if mode == "capstone":
        if "monitors_bsn.tf" not in tf_map:
            issues.append("決済サービス Bison 用の分割ファイル `monitors_bsn.tf` が見つかりません。")
        else:
            bsn_txt = tf_map["monitors_bsn.tf"]
            for req_b in ('resource "datadog_monitor" "bison_payment_error"', "sys_code:bsn", "{{log.attributes.owner_team}}", "{{log.attributes.runbook_id}}"):
                if req_b not in bsn_txt:
                    issues.append(f"`monitors_bsn.tf` に必須要素 `{req_b}` が含まれていません。")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Terra Datadog Provider v4 HCL & Security Linter")
    parser.add_argument("--mode", choices=["starter", "pipeline", "webhook-dashboard", "for-each", "v4-upgrade", "capstone"], required=True)
    parser.add_argument("--dir", required=True, help="検査対象の Terraform ディレクトリ")
    args = parser.parse_args()

    issues = inspect_by_mode(Path(args.dir), args.mode)
    print(f"=== Datadog Terraform HCL & セキュリティ検査 (mode={args.mode}, dir={args.dir}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の修正ポイントがあります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ Provider v4 標準構文・括弧バランス・コンフリクト記号ゼロ OK")
    print("  ✅ API Key / App Key / Canyon 署名トークン直書きゼロ OK")
    print("\n✅ PASS (すべての Monitoring as Code 設計基準を満たしています！)")


if __name__ == "__main__":
    main()
