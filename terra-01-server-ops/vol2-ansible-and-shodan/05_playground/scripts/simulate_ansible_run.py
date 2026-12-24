#!/usr/bin/env python3
"""Ansible アドホック実行 & Playbook 実行・Jinja2レンダリング・Handler・2回実行冪等性・UFW状態シミュレータ"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ansible_yaml_ini import parse_ini_inventory, parse_yaml_playbook


def render_jinja2_expr(text: str, ctx: dict) -> str:
    """代表的な Ansible Jinja2 構文 {{ var }} および {{ lookup('env', 'KEY') | default('...', true) }} を展開する"""
    def repl(match: re.Match) -> str:
        expr = match.group(1).strip()
        default_val = None
        if "|" in expr:
            main_part, filt_part = [p.strip() for p in expr.split("|", 1)]
            dm = re.search(r"default\(\s*['\"]([^'\"]*)['\"]", filt_part)
            if dm:
                default_val = dm.group(1)
        else:
            main_part = expr

        lm = re.match(r"lookup\(\s*['\"]env['\"]\s*,\s*['\"]([A-Za-z0-9_]+)['\"]\s*\)", main_part)
        if lm:
            val = os.environ.get(lm.group(1), "")
            if not val and default_val is not None:
                return default_val
            return val

        val = ctx.get(main_part, "")
        if (val == "" or val is None) and default_val is not None:
            return default_val
        return str(val)

    return re.sub(r"\{\{\s*(.*?)\s*\}\}", repl, str(text))


def execute_playbook_pass(inv: dict, plays: list[dict], pb_dir: Path, sim_root: Path, host_states: dict) -> dict[str, dict]:
    stats = {h: {"ok": 0, "changed": 0, "failed": 0, "handlers": 0} for h in inv["hosts"]}

    for play in plays:
        target_group = play.get("hosts", "all")
        target_hosts = inv["groups"].get(target_group, [target_group] if target_group in inv["hosts"] else [])
        play_vars_raw = play.get("vars") or {}

        for h in target_hosts:
            h_ctx = dict(inv["hosts"][h])
            for vk, vv in play_vars_raw.items():
                h_ctx[vk] = render_jinja2_expr(vv, h_ctx)

            st = host_states.setdefault(h, {
                "pkgs": set(),
                "files": {},
                "crons": {},
                "services": {},
                "ufw": {"enabled": False, "default_incoming": "allow", "rules": []},
            })
            notified_handlers: list[str] = []

            for task in (play.get("tasks") or []):
                changed = False
                if "ansible.builtin.shell" in task or "shell" in task or "ansible.builtin.command" in task or "command" in task:
                    # Raw shell/command without creates/changed_when always marks changed=True!
                    changed = True
                elif "ansible.builtin.apt" in task or "apt" in task:
                    mod = task.get("ansible.builtin.apt") or task.get("apt") or {}
                    names = mod.get("name", [])
                    if isinstance(names, str):
                        names = [names]
                    for pkg in names:
                        if pkg not in st["pkgs"]:
                            st["pkgs"].add(pkg)
                            changed = True
                elif "ansible.builtin.file" in task or "file" in task:
                    mod = task.get("ansible.builtin.file") or task.get("file") or {}
                    fpath = render_jinja2_expr(mod.get("path", ""), h_ctx)
                    meta = f"dir:{mod.get('mode', '0755')}"
                    if st["files"].get(fpath) != meta:
                        st["files"][fpath] = meta
                        (sim_root / h / fpath.lstrip("/")).mkdir(parents=True, exist_ok=True)
                        changed = True
                elif "ansible.builtin.copy" in task or "copy" in task:
                    mod = task.get("ansible.builtin.copy") or task.get("copy") or {}
                    src_rel = mod.get("src", "")
                    dest_p = render_jinja2_expr(mod.get("dest", ""), h_ctx)
                    src_full = (pb_dir / src_rel).resolve()
                    content = src_full.read_text(encoding="utf-8") if src_full.exists() else str(mod.get("content", ""))
                    rec_val = f"{mod.get('mode', '0644')}::{content}"
                    if st["files"].get(dest_p) != rec_val:
                        st["files"][dest_p] = rec_val
                        out_f = sim_root / h / dest_p.lstrip("/")
                        out_f.parent.mkdir(parents=True, exist_ok=True)
                        out_f.write_text(content, encoding="utf-8")
                        changed = True
                elif "ansible.builtin.template" in task or "template" in task:
                    mod = task.get("ansible.builtin.template") or task.get("template") or {}
                    src_full = (pb_dir / mod.get("src", "")).resolve()
                    dest_p = render_jinja2_expr(mod.get("dest", ""), h_ctx)
                    rendered = render_jinja2_expr(src_full.read_text(encoding="utf-8"), h_ctx)
                    rec_val = f"{mod.get('mode', '0644')}::{rendered}"
                    if st["files"].get(dest_p) != rec_val:
                        st["files"][dest_p] = rec_val
                        out_f = sim_root / h / dest_p.lstrip("/")
                        out_f.parent.mkdir(parents=True, exist_ok=True)
                        out_f.write_text(rendered, encoding="utf-8")
                        changed = True
                elif "ansible.builtin.cron" in task or "cron" in task:
                    mod = task.get("ansible.builtin.cron") or task.get("cron") or {}
                    cname = mod.get("name", "unnamed")
                    cjob = f"{mod.get('minute', '*')} {mod.get('user', 'root')} {mod.get('job', '')}"
                    if st["crons"].get(cname) != cjob:
                        st["crons"][cname] = cjob
                        changed = True
                elif "ansible.builtin.service" in task or "service" in task:
                    mod = task.get("ansible.builtin.service") or task.get("service") or {}
                    sname = mod.get("name", "")
                    sval = f"{mod.get('state', 'started')}:{mod.get('enabled', True)}"
                    if st["services"].get(sname) != sval:
                        st["services"][sname] = sval
                        changed = True
                elif "community.general.ufw" in task or "ufw" in task:
                    mod = task.get("community.general.ufw") or task.get("ufw") or {}
                    if "default" in mod:
                        pol = mod["default"]
                        if st["ufw"]["default_incoming"] != pol:
                            st["ufw"]["default_incoming"] = pol
                            changed = True
                    if "rule" in mod and "port" in mod:
                        rule_obj = {
                            "rule": mod["rule"],
                            "port": int(str(mod["port"])),
                            "proto": mod.get("proto", "tcp"),
                            "src": mod.get("src", "0.0.0.0/0"),
                        }
                        if rule_obj not in st["ufw"]["rules"]:
                            st["ufw"]["rules"].append(rule_obj)
                            changed = True
                    if mod.get("state") == "enabled" and not st["ufw"]["enabled"]:
                        st["ufw"]["enabled"] = True
                        changed = True

                stats[h]["ok"] += 1
                if changed:
                    stats[h]["changed"] += 1
                    notify_target = task.get("notify")
                    if isinstance(notify_target, str) and notify_target not in notified_handlers:
                        notified_handlers.append(notify_target)
                    elif isinstance(notify_target, list):
                        for nt in notify_target:
                            if nt not in notified_handlers:
                                notified_handlers.append(nt)

            # Execute notified handlers at end of play
            handlers_by_name = {hd.get("name"): hd for hd in (play.get("handlers") or [])}
            for h_name in notified_handlers:
                if h_name in handlers_by_name:
                    stats[h]["handlers"] += 1
                    stats[h]["changed"] += 1

    return stats


def main():
    parser = argparse.ArgumentParser(description="Offline Ansible Ad-hoc & Playbook Idempotency Simulator")
    parser.add_argument("--inventory", required=True, help="INI Inventory パス")
    parser.add_argument("--adhoc", choices=["ping"], help="アドホックモジュール実行")
    parser.add_argument("--target", default="all", help="アドホック対象グループ名またはホスト名")
    parser.add_argument("--playbook", help="実行する Playbook YAML パス")
    parser.add_argument("--check-idempotency", action="store_true", help="2回連続実行し 2回目が changed=0 になるか検証する")
    parser.add_argument("--export-fw-state", help="適用後のホスト別 UFW 状態 JSON の出力先")
    args = parser.parse_args()

    inv = parse_ini_inventory(Path(args.inventory))

    if args.adhoc == "ping":
        targets = inv["groups"].get(args.target, [args.target] if args.target in inv["hosts"] else [])
        if not targets:
            raise SystemExit(f"❌ 対象グループ/ホスト '{args.target}' に一致するホストが0台です。")
        for h in targets:
            hv = inv["hosts"][h]
            print(f"{h} | SUCCESS => {json.dumps({'ping': 'pong', 'ansible_host': hv.get('ansible_host'), 'sys_code': hv.get('sys_code'), 'env': hv.get('env')})}")
        return

    if not args.playbook:
        raise SystemExit("❌ `--adhoc ping` または `--playbook <file.yml>` を指定してください。")

    pb_path = Path(args.playbook)
    plays = parse_yaml_playbook(pb_path)
    sim_root = Path("tmp_out/ansible_sim")
    sim_root.mkdir(parents=True, exist_ok=True)
    host_states: dict = {}

    stats1 = execute_playbook_pass(inv, plays, pb_path.parent, sim_root, host_states)
    print(f"=== PLAY RECAP [Run 1: 初回適用] ({pb_path.name}) ===")
    for h, st in stats1.items():
        if st["ok"] > 0:
            print(f"  {h:18s} : ok={st['ok']}  changed={st['changed']}  handlers_fired={st['handlers']}  failed=0")

    if args.export_fw_state:
        fw_out = {
            h: {
                "public_ip": inv["hosts"][h].get("public_ip"),
                "ufw": host_states[h]["ufw"],
            }
            for h in host_states
        }
        out_p = Path(args.export_fw_state)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(fw_out, indent=2) + "\n", encoding="utf-8")

    if args.check_idempotency:
        stats2 = execute_playbook_pass(inv, plays, pb_path.parent, sim_root, host_states)
        print(f"\n=== PLAY RECAP [Run 2: 冪等性検証] ({pb_path.name}) ===")
        non_idempotent = []
        for h, st in stats2.items():
            if st["ok"] > 0:
                print(f"  {h:18s} : ok={st['ok']}  changed={st['changed']}  handlers_fired={st['handlers']}  failed=0")
            if st["changed"] > 0:
                non_idempotent.append(f"{h}(changed={st['changed']})")
        if non_idempotent:
            print(f"\n❌ FAIL [非冪等エラー]: 2回目の実行でも changed が発生しています: {', '.join(non_idempotent)}")
            raise SystemExit(1)
        print("\n✅ PASS [冪等性確認OK]: 2回目の実行は全対象ホストで changed=0, handlers_fired=0 に収束しました！")


if __name__ == "__main__":
    main()
