#!/usr/bin/env python3
"""第5・8コマ用：Datadog Monitor JSON の匿名化（不要メタデータ除去）および Multi Alert・条件分岐・共通タグ検証ツール"""
import argparse
import json
from pathlib import Path
import re

STRIP_EXPORT_KEYS = {
    "id", "org_id", "creator", "created", "created_at", "modified", "deleted",
    "overall_state", "overall_state_modified", "matching_downtimes", "restricted_roles",
}
EMAIL_RE = re.compile(r"[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9-.]+")


def validate_monitor_dict(data: dict) -> list[str]:
    issues = []

    leaked_meta = STRIP_EXPORT_KEYS & set(data.keys())
    if leaked_meta:
        issues.append(f"GUIエクスポート固有の不要メタデータキーが残っています（サニタイズで除去してください）: {sorted(leaked_meta)}")

    raw_dump = json.dumps(data, ensure_ascii=False)
    emails = [e for e in EMAIL_RE.findall(raw_dump) if not e.endswith("@example.com")]
    if emails:
        issues.append(f"個人メールアドレスと思しき文字列が残っています: {emails}")

    name = str(data.get("name", ""))
    if "{{host.name}}" not in name or "{{error_code.name}}" not in name:
        issues.append("Multi Alert 発報対象が即判別できるよう `name` に `{{host.name}}` と `{{error_code.name}}` を含めてください。")

    query = str(data.get("query", ""))
    if "env:prd" not in query:
        issues.append("`query` に本番環境フィルタ `env:prd` が含まれていません。")
    if '.by("host,error_code")' not in query and ".by('host,error_code')" not in query and "by {host,error_code}" not in query:
        issues.append("続発障害のマスクを防ぐため `query` に `.by(\"host,error_code\")` を指定して Multi Alert 化してください。")

    msg = str(data.get("message", ""))
    for block in ("{{#is_alert}}", "{{#is_warning}}", "{{#is_recovery}}"):
        if block not in msg:
            issues.append(f"`message` に条件分岐ブロック `{block}` が含まれていません。")
    for attr in ("{{log.attributes.owner_team}}", "{{log.attributes.runbook_id}}"):
        if attr not in msg:
            issues.append(f"`message` に Reference Table 付与属性 `{attr}` を埋め込んでください。")
    if "@webhook-terra-canyon-prd" not in msg:
        issues.append("`message` に統合監視基盤連携 Webhook `@webhook-terra-canyon-prd` が指定されていません。")

    # Ensure @webhook-terra-canyon-prd is NOT inside {{#is_warning}} block
    warn_m = re.search(r"\{\{#is_warning\}\}(.*?)\{\{/is_warning\}\}", msg, flags=re.DOTALL)
    if warn_m and "@webhook-terra-canyon-prd" in warn_m.group(1):
        issues.append("`{{#is_warning}}` ブロック内で本番緊急 Webhook (`@webhook-terra-canyon-prd`) を鳴らさないよう分離してください。")

    tags = set(data.get("tags", []))
    tag_prefixes = {t.split(":", 1)[0] for t in tags if ":" in t}
    req_prefixes = {"tenant", "system", "sys_code", "env", "managed_by"}
    missing_t = req_prefixes - tag_prefixes
    if missing_t:
        issues.append(f"`tags` に Terra 必須5共通タグ {sorted(missing_t)} が不足しています。")
    if "env:prd" not in tags:
        issues.append("`tags` に `\"env:prd\"` を含めてください。")

    th = data.get("options", {}).get("thresholds", {})
    if "critical" not in th or "warning" not in th:
        issues.append("`options.thresholds` に `critical` と `warning` の両方を設定してください。")
    elif not (float(th["warning"]) < float(th["critical"])):
        issues.append("`warning` 閾値は `critical` 閾値より小さい値にしてください。")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Datadog Monitor JSON Sanitizer & Multi-Alert Validator")
    parser.add_argument("--input", required=True, help="入力 Monitor JSON パス")
    parser.add_argument("--output", help="不要メタデータを除去した JSON の書き出し先")
    parser.add_argument("--check-only", action="store_true", help="書き出しを行わず検査のみ実行する")
    args = parser.parse_args()

    raw_data = json.loads(Path(args.input).read_text(encoding="utf-8"))

    if args.output and not args.check_only:
        cleaned = {k: v for k, v in raw_data.items() if k not in STRIP_EXPORT_KEYS}
        out_p = Path(args.output)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(cleaned, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"🧹 不要メタデータ ({sorted(STRIP_EXPORT_KEYS & set(raw_data.keys()))}) を除去して {out_p} へ出力しました。")
        target_data = cleaned
    else:
        target_data = raw_data

    issues = validate_monitor_dict(target_data)
    print(f"=== Datadog Monitor 設計・匿名化チェック ({args.output or args.input}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の修正ポイントがあります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ 個人情報・組織固有エクスポートID混入ゼロ OK")
    print("  ✅ Multi Alert (.by(\"host,error_code\")) ＆ env:prd フィルタ OK")
    print("  ✅ 条件分岐 ({{#is_alert}} / {{#is_warning}} / {{#is_recovery}}) ＆ Reference Table 連携 OK")
    print("  ✅ Terra 必須5共通タグ ＆ Warning/Critical 段階閾値 OK")
    print("\n✅ PASS (そのまま本番運用および次巻 Terraform コード化に使える高品質 Monitor 定義です！)")


if __name__ == "__main__":
    main()
