#!/usr/bin/env python3
"""第2コマ用：Ubuntu Sandbox (str-dev-gce01) 向け datadog.yaml & conf.yaml 静的セキュリティ検査・模擬 agent status 出力"""
import argparse
from pathlib import Path
import re

HEX32_RE = re.compile(r'api_key:\s*["\']?[0-9a-fA-F]{32}["\']?')
HOST_RE = re.compile(r'^[a-z]{3}-(dev|stg|prd)-[a-z0-9]+$')


def inspect_agent_files(agent_yaml: Path, check_yaml: Path) -> list[str]:
    issues = []
    for p in (agent_yaml, check_yaml):
        if not p.exists():
            return [f"ファイルが見つかりません: {p}"]
        if "\t" in p.read_text(encoding="utf-8"):
            issues.append(f"[{p}] YAML でタブ文字(Tab)が使われています。半角スペースに修正してください。")

    atxt = agent_yaml.read_text(encoding="utf-8")
    if HEX32_RE.search(atxt):
        issues.append(f"[{agent_yaml}] `api_key` に32文字の生キーが直書きされています！`${{DD_API_KEY}}` プレースホルダーを使用してください。")
    if 'api_key: "${DD_API_KEY}"' not in atxt and "api_key: '${DD_API_KEY}'" not in atxt and "api_key: ${DD_API_KEY}" not in atxt:
        issues.append(f"[{agent_yaml}] `api_key: \"${{DD_API_KEY}}\"` を設定してください。")

    hm = re.search(r'^\s*hostname:\s*["\']?([^"\'\s#]+)["\']?', atxt, flags=re.MULTILINE)
    hname = hm.group(1) if hm else ""
    if hname != "str-dev-gce01" or not HOST_RE.match(hname):
        issues.append(f"[{agent_yaml}] `hostname` は Terra 規約に沿った `\"str-dev-gce01\"` を設定してください（現在: {hname!r}）。")

    if not re.search(r'^\s*logs_enabled:\s*true\b', atxt, flags=re.MULTILINE):
        issues.append(f"[{agent_yaml}] Logs Agent を起動するため `logs_enabled: true` に変更してください。")

    for req_tag in ("tenant:platform", "system:strata", "sys_code:str", "env:dev", "managed_by:"):
        if req_tag not in atxt:
            issues.append(f"[{agent_yaml}] `tags` に必須共通タグ `{req_tag}...` が含まれていません。")

    ctxt = check_yaml.read_text(encoding="utf-8")
    for req_k in ("type: file", "path:", "service:", "source:"):
        if req_k not in ctxt:
            issues.append(f"[{check_yaml}] ログ収集設定に `{req_k}` が不足しています。")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Datadog Agent Ubuntu Sandbox Config Inspector")
    parser.add_argument("--agent-yaml", required=True, help="agent_work/datadog.yaml")
    parser.add_argument("--check-yaml", required=True, help="agent_work/conf.d/strata_worker.d/conf.yaml")
    parser.add_argument("--simulate-status", action="store_true", help="模擬 datadog-agent status 診断レポートを表示する")
    args = parser.parse_args()

    issues = inspect_agent_files(Path(args.agent_yaml), Path(args.check_yaml))
    print("=== Datadog Agent (Ubuntu Sandbox) 設定・セキュリティ診断 ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の設定不備が見つかりました:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    if args.simulate_status:
        print(
            "\n---------------- [Simulated: datadog-agent status] ----------------\n"
            "Agent (v7.58.0) | Hostname: str-dev-gce01\n"
            "Host Tags: [env:dev, managed_by:datadog_agent, sys_code:str, system:strata, tenant:platform]\n"
            "Forwarder:\n"
            "  API Key status: API Key ending with **** (env-injected) is valid\n"
            "Logs Agent:\n"
            "  Logs Agent is running\n"
            "  strata_worker (file: /var/log/terra/strata-worker.log)\n"
            "    Status: OK | service: strata | source: python\n"
            "-------------------------------------------------------------------"
        )
    print("\n✅ PASS (GCE Ubuntu Sandbox 向け Datadog Agent 設定・ログ収集・必須5タグすべて合格です！)")


if __name__ == "__main__":
    main()
