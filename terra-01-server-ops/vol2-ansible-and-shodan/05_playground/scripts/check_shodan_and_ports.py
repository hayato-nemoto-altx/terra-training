#!/usr/bin/env python3
"""Shodan InternetDB API スナップショットによる外部公開ポート露出監査 ＆ Ansible FW 適用後の遮断検証ツール"""
import argparse
import json
from pathlib import Path
import re

MOCK_INTERNETDB_PATH = Path(__file__).resolve().parent.parent / "sample_data" / "mock_shodan_internetdb.json"
FORBIDDEN_PUBLIC_PORTS = {22, 23, 2375, 3306, 5432, 6379, 10050, 10051, 27017}


def compute_effective_public_ports(initial_ports: list[int], ufw_state: dict | None) -> list[int]:
    """UFW Playbook 適用後の場合、0.0.0.0/0 (any) に許可されているポートのみがインターネットから観測される"""
    if not ufw_state or not ufw_state.get("enabled"):
        return sorted(initial_ports)

    public_allowed = set()
    for r in ufw_state.get("rules", []):
        if r.get("rule") == "allow" and r.get("src") in ("0.0.0.0/0", "any", "::/0"):
            public_allowed.add(int(r["port"]))

    if ufw_state.get("default_incoming") == "deny":
        return sorted(p for p in initial_ports if p in public_allowed)
    return sorted(set(initial_ports) | public_allowed)


def verify_findings_file(findings_path: Path, actual_exposures: dict[str, list[int]]) -> list[str]:
    if not findings_path.exists():
        return [f"ファイルが見つかりません: {findings_path}"]
    data = json.loads(findings_path.read_text(encoding="utf-8"))
    issues = []

    queries = data.get("shodan_queries", {})
    all_q = " ".join(str(v) for v in queries.values())
    for req_tok in ("net:203.0.113.0/24", "net:198.51.100.0/24", "port:22", "port:3306", "port:10050"):
        if req_tok not in all_q:
            issues.append(f"`shodan_queries` に必須検索フィルタ `{req_tok}` が含まれていません。")

    reported = {item.get("host"): sorted(item.get("unauthorized_open_ports", [])) for item in data.get("exposed_hosts", [])}
    if reported != actual_exposures:
        issues.append(f"`exposed_hosts` の特定内容が監査実態と一致しません（期待: {actual_exposures}, 現在: {reported}）。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Shodan InternetDB & Public Port Exposure Auditor")
    parser.add_argument("--ip-list", required=True, help="保有グローバルIP台帳 JSON")
    parser.add_argument("--verify-findings", help="第4コマの露出調査結果 JSON を検証する")
    parser.add_argument("--fw-state", help="第5コマで出力した UFW 適用状態 JSON")
    parser.add_argument("--post-remediation", action="store_true", help="是正後に公開管理ポートが 0件 であることを強制検証する")
    args = parser.parse_args()

    inv_data = json.loads(Path(args.ip_list).read_text(encoding="utf-8"))
    shodan_db = json.loads(MOCK_INTERNETDB_PATH.read_text(encoding="utf-8"))
    fw_map = json.loads(Path(args.fw_state).read_text(encoding="utf-8")) if args.fw_state else {}

    print("=== Shodan InternetDB グローバルIP 公開ポート露出監査 ===")
    exposures_by_host: dict[str, list[int]] = {}

    for tgt in inv_data.get("targets", []):
        host = tgt["host"]
        ip = tgt["public_ip"]
        sdb_entry = shodan_db.get(ip, {"ports": [], "vulns": []})
        ufw_st = fw_map.get(host, {}).get("ufw")
        open_ports = compute_effective_public_ports(sdb_entry.get("ports", []), ufw_st)
        bad_ports = sorted(p for p in open_ports if p in FORBIDDEN_PUBLIC_PORTS)
        vulns = sdb_entry.get("vulns", []) if bad_ports else []

        if bad_ports:
            exposures_by_host[host] = bad_ports
            vuln_note = f" | CVEs={vulns}" if vulns else ""
            print(f"  🚨 [EXPOSED] {host:18s} ({ip:14s}) -> open={open_ports} (禁止管理ポート露出: {bad_ports}{vuln_note})")
        else:
            print(f"  ✅ [SAFE]    {host:18s} ({ip:14s}) -> open={open_ports} (管理ポート露出なし)")

    if args.verify_findings:
        issues = verify_findings_file(Path(args.verify_findings), exposures_by_host)
        if issues:
            print("\n❌ 調査レポート検証エラー:")
            for iss in issues:
                print(f"  ・{iss}")
            raise SystemExit(1)
        print("\n✅ PASS (Shodan クエリ構文と全露出ポートの特定が正確です！)")
        return

    if args.post_remediation:
        if exposures_by_host:
            print(f"\n❌ FAIL: まだインターネットに露出している管理ポートが残っています: {exposures_by_host}")
            raise SystemExit(1)
        print("\n✅ PASS: 全保有グローバルIPにおいてインターネットへ露出した管理ポートは 0件 です！")


if __name__ == "__main__":
    main()
