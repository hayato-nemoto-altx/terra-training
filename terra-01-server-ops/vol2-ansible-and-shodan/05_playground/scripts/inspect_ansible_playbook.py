#!/usr/bin/env python3
"""Course 1 / Vol.2 全コマ＆総仕上げ演習共通：Ansible Inventory / Playbook / セキュリティ / Shodan露出ゼロ一括チェッカー"""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ansible_yaml_ini import parse_ini_inventory, parse_yaml_playbook
from check_shodan_and_ports import FORBIDDEN_PUBLIC_PORTS, MOCK_INTERNETDB_PATH, compute_effective_public_ports
from simulate_ansible_run import execute_playbook_pass

HOST_ID_RE = re.compile(r"^[a-z]{3}-(dev|stg|prd)-[a-z0-9]+$")
HARDCODED_KEY_RE = re.compile(r'(dd_api_key|api_key)\s*:\s*["\']?(?!\{\{)[A-Za-z0-9_\-]{12,}', re.IGNORECASE)


def check_inventory(inv_path: Path, expected_hosts: tuple[str, ...] | None = None) -> list[str]:
    if not inv_path.exists():
        return [f"Inventory ファイルが見つかりません: {inv_path}"]
    inv = parse_ini_inventory(inv_path)
    issues = []

    hosts = inv["hosts"]
    if len(hosts) < (1 if expected_hosts and len(expected_hosts) == 1 else 4):
        issues.append(f"[{inv_path}] 登録ホスト数が不足しています（現在: {list(hosts.keys())}）。")

    if expected_hosts:
        for eh in expected_hosts:
            if eh not in hosts:
                issues.append(f"[{inv_path}] 必須ホスト `{eh}` が定義されていません。")
    else:
        if "robin_nodes" not in inv["groups"] or len(inv["groups"]["robin_nodes"]) < 2:
            issues.append(f"[{inv_path}] `[robin_nodes:children]` グループで Web と GCE の2ホスト以上を束ねてください。")

    for h, hv in hosts.items():
        if not HOST_ID_RE.match(h):
            issues.append(f"[{inv_path}] ホスト名 `{h}` が Terra 規約 `{{sys_code}}-{{env}}-{{role}}{{seq}}` に準拠していません。")
        for req_v in ("ansible_host", "tenant", "system", "sys_code", "env", "zabbix_server_ip"):
            if not hv.get(req_v):
                issues.append(f"[{inv_path}] ホスト `{h}` に必須変数 `{req_v}` が設定されていません。")
    return issues


def flatten_tasks(plays: list[dict]) -> list[dict]:
    tasks = []
    for p in plays:
        tasks.extend(p.get("tasks") or [])
    return tasks


def check_no_raw_shell_or_secrets(pb_path: Path, plays: list[dict]) -> list[str]:
    issues = []
    raw_txt = pb_path.read_text(encoding="utf-8")
    if HARDCODED_KEY_RE.search(raw_txt) or "dd-local-sandbox-dummy-key" in raw_txt:
        issues.append(f"[{pb_path}] APIキー等のシークレットが YAML に直書きされています！`lookup('env', 'DD_API_KEY')` を使用してください。")
    for t in flatten_tasks(plays):
        if any(k in t for k in ("ansible.builtin.shell", "shell", "ansible.builtin.command", "command")):
            issues.append(f"[{pb_path}] タスク `{t.get('name')}` で非冪等になりやすい `shell`/`command` が使われています。専用モジュールへ置き換えてください。")
    return issues


def check_base_playbook(pb_path: Path) -> list[str]:
    if not pb_path.exists():
        return [f"Playbook が見つかりません: {pb_path}"]
    plays = parse_yaml_playbook(pb_path)
    issues = check_no_raw_shell_or_secrets(pb_path, plays)
    tasks = flatten_tasks(plays)
    has_apt = any("ansible.builtin.apt" in t or "apt" in t for t in tasks)
    has_copy = any("ansible.builtin.copy" in t or "copy" in t for t in tasks)
    has_cron = any("ansible.builtin.cron" in t or "cron" in t for t in tasks)
    if not (has_apt and has_copy and has_cron):
        issues.append(f"[{pb_path}] `apt`・`copy`（robin_sync.sh配布）・`cron`（毎分ジョブ登録）の3モジュールをすべて使用してください。")
    return issues


def check_agents_playbook(pb_path: Path) -> list[str]:
    if not pb_path.exists():
        return [f"Playbook が見つかりません: {pb_path}"]
    plays = parse_yaml_playbook(pb_path)
    issues = check_no_raw_shell_or_secrets(pb_path, plays)
    raw_txt = pb_path.read_text(encoding="utf-8")
    if "lookup('env', 'DD_API_KEY')" not in raw_txt and 'lookup("env", "DD_API_KEY")' not in raw_txt:
        issues.append(f"[{pb_path}] `DD_API_KEY` を `lookup('env', 'DD_API_KEY')` で環境変数から取得してください。")
    tasks = flatten_tasks(plays)
    tmpl_tasks = [t for t in tasks if "ansible.builtin.template" in t or "template" in t]
    if len(tmpl_tasks) < 2:
        issues.append(f"[{pb_path}] `zabbix_agent2.conf.j2` と `datadog.yaml.j2` の両方を `template` モジュールで展開してください。")
    if not any(t.get("no_log") is True for t in tmpl_tasks):
        issues.append(f"[{pb_path}] Datadog 設定を展開するタスクに `no_log: true` を付与してログ露出を防止してください。")
    all_handlers = []
    for p in plays:
        all_handlers.extend(p.get("handlers") or [])
    if len(all_handlers) < 2:
        issues.append(f"[{pb_path}] 設定変更時のみ両エージェントを再起動する2つの `handlers` を定義してください。")
    return issues


def check_firewall_playbook(pb_path: Path) -> list[str]:
    if not pb_path.exists():
        return [f"Playbook が見つかりません: {pb_path}"]
    plays = parse_yaml_playbook(pb_path)
    issues = check_no_raw_shell_or_secrets(pb_path, plays)
    ufw_mods = [
        (t.get("community.general.ufw") or t.get("ufw"))
        for t in flatten_tasks(plays)
        if ("community.general.ufw" in t or "ufw" in t)
    ]
    if not ufw_mods:
        return issues + [f"[{pb_path}] `community.general.ufw` タスクが見つかりません。"]

    has_default_deny = any(m.get("default") == "deny" for m in ufw_mods)
    has_enabled = any(m.get("state") == "enabled" for m in ufw_mods)
    if not has_default_deny:
        issues.append(f"[{pb_path}] UFW のデフォルト着信拒否 (`default: deny`) を設定してください。")
    if not has_enabled:
        issues.append(f"[{pb_path}] UFW の有効化 (`state: enabled`) タスクを含めてください。")

    for m in ufw_mods:
        if m.get("rule") == "allow" and "port" in m:
            port_n = int(str(m["port"]))
            src = m.get("src", "0.0.0.0/0")
            if port_n in FORBIDDEN_PUBLIC_PORTS and src in ("0.0.0.0/0", "any", "::/0"):
                issues.append(f"[{pb_path}] セキュリティ違反: 管理ポート `{port_n}/tcp` が `{src}`（全世界）へ開放されています！")
    return issues


def check_capstone(inv_path: Path, pb_path: Path, rep_path: Path) -> list[str]:
    issues = []
    issues.extend(check_inventory(inv_path, expected_hosts=("flc-prd-gce01",)))
    if not issues:
        hv = parse_ini_inventory(inv_path)["hosts"]["flc-prd-gce01"]
        expected_kv = {"tenant": "meridiantravel", "system": "falcon", "sys_code": "flc", "env": "prd", "public_ip": "198.51.100.80"}
        for k, v in expected_kv.items():
            if hv.get(k) != v:
                issues.append(f"[{inv_path}] `flc-prd-gce01` の `{k}` は `{v}` を設定してください（現在: {hv.get(k)!r}）。")

    issues.extend(check_agents_playbook(pb_path))
    issues.extend(check_firewall_playbook(pb_path))
    if issues:
        return issues

    # Run 2-pass idempotency & post-UFW Shodan zero-exposure simulation!
    inv = parse_ini_inventory(inv_path)
    plays = parse_yaml_playbook(pb_path)
    with tempfile.TemporaryDirectory() as tmpd:
        host_states: dict = {}
        os.environ.setdefault("DD_API_KEY", "capstone-test-dd-key")
        execute_playbook_pass(inv, plays, pb_path.parent, Path(tmpd), host_states)
        stats2 = execute_playbook_pass(inv, plays, pb_path.parent, Path(tmpd), host_states)
        if stats2["flc-prd-gce01"]["changed"] != 0:
            issues.append(f"[{pb_path}] 2回目の実行で `changed=0` になりませんでした（非冪等タスクがあります）。")

        st = host_states["flc-prd-gce01"]
        if not st["crons"]:
            issues.append(f"[{pb_path}] `Robin` 定期ジョブ (`ansible.builtin.cron`) が登録されていません。")

        shodan_db = json.loads(MOCK_INTERNETDB_PATH.read_text(encoding="utf-8"))
        init_ports = shodan_db["198.51.100.80"]["ports"]
        eff_ports = compute_effective_public_ports(init_ports, st["ufw"])
        bad_open = [p for p in eff_ports if p in FORBIDDEN_PUBLIC_PORTS]
        if bad_open:
            issues.append(f"[{pb_path}] UFW 適用後も `198.51.100.80` で管理ポート {bad_open} が外部露出しています！")
        if 443 not in eff_ports:
            issues.append(f"[{pb_path}] Webhook 受口用の `443/tcp` が外部許可されていません。")

    if not rep_path.exists():
        issues.append(f"レポートが見つかりません: {rep_path}")
    else:
        rtxt = rep_path.read_text(encoding="utf-8")
        if "TODO:" in rtxt or "TODO：" in rtxt:
            issues.append(f"[{rep_path}] 未記入の `TODO:` が残っています。")
        if "198.51.100.80" not in rtxt:
            issues.append(f"[{rep_path}] 対象グローバルIP `198.51.100.80` の監査記録を明記してください。")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 1 / Vol.2 Ansible & Shodan セルフチェッカー")
    parser.add_argument("--mode", choices=["inventory", "base-playbook", "agents", "firewall", "capstone"], required=True)
    parser.add_argument("--inventory", help="Inventory .ini パス")
    parser.add_argument("--playbook", help="Playbook .yml パス")
    parser.add_argument("--report", help="第6コマのレポート .md パス")
    args = parser.parse_args()

    if args.mode == "inventory":
        issues = check_inventory(Path(args.inventory))
    elif args.mode == "base-playbook":
        issues = check_base_playbook(Path(args.playbook))
    elif args.mode == "agents":
        issues = check_agents_playbook(Path(args.playbook))
    elif args.mode == "firewall":
        issues = check_firewall_playbook(Path(args.playbook))
    else:
        issues = check_capstone(Path(args.inventory), Path(args.playbook), Path(args.report))

    print(f"=== Ansible & 公開ポート監査セルフチェック (mode={args.mode}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の修正ポイントがあります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    if args.mode == "capstone":
        print("  ✅ [1/4] MeridianTravel (flc-prd-gce01) Inventory ＆ Terra 必須共通タグ OK")
        print("  ✅ [2/4] Zabbix Agent2 / Datadog Agent / Robin cron 一括配備 ＆ 2回実行冪等性(changed=0) OK")
        print("  ✅ [3/4] UFW 最小権限ルール適用 ＆ Shodan 監査想定(198.51.100.80) 露出管理ポート 0件 OK")
        print("  ✅ [4/4] 構築・公開ポートゼロ監査レポート全項目記入 ＆ 機密直書きゼロ OK")
        print("\n🎉 Course 1 / Vol.2 総仕上げ演習（および Course 1 全12コマ）の全検査項目をクリアしました！")
    else:
        print("✅ PASS (すべての構成管理・セキュリティ基準を満たしています！)")


if __name__ == "__main__":
    main()
