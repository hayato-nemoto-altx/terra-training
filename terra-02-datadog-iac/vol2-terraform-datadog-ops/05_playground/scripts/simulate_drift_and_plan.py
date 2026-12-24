#!/usr/bin/env python3
"""Course 2 / Vol.2 オフライン対応：Terraform × Datadog 環境別 plan / apply ＆ GUI 構成ドリフト検知シミュレータ"""
import argparse
import json
from pathlib import Path
import re


def parse_tfvars(text: str) -> dict:
    kv = {}
    for m in re.finditer(r'^\s*([a-zA-Z0-9_]+)\s*=\s*(.+?)\s*$', text, flags=re.MULTILINE):
        k, rv = m.group(1), m.group(2).strip()
        if rv.startswith('"') and rv.endswith('"'):
            kv[k] = rv[1:-1]
        elif re.fullmatch(r"-?\d+", rv):
            kv[k] = int(rv)
        elif rv in ("true", "false"):
            kv[k] = (rv == "true")
    return kv


def extract_var_defaults(vars_tf: str) -> dict:
    defaults = {}
    for vname, body in re.findall(r'variable\s+"([a-zA-Z0-9_]+)"\s*\{(.*?)\n\}', vars_tf, flags=re.DOTALL):
        dm = re.search(r'\bdefault\s*=\s*(.+)', body)
        if dm:
            rv = dm.group(1).strip()
            if rv.startswith('"') and rv.endswith('"'):
                defaults[vname] = rv[1:-1]
            elif re.fullmatch(r"-?\d+", rv):
                defaults[vname] = int(rv)
    return defaults


def build_desired_resources(tf_dir: Path, ctx: dict) -> dict[str, dict]:
    env = ctx["env"]
    combined = "\n".join(p.read_text(encoding="utf-8") for p in sorted(tf_dir.glob("*.tf")))
    desired: dict[str, dict] = {}

    if 'resource "datadog_monitor" "cheetah_order_error"' in combined:
        m_blk = re.search(r'resource\s+"datadog_monitor"\s+"cheetah_order_error"\s*\{(.*?)\n\}', combined, flags=re.DOTALL)
        blk_txt = m_blk.group(1) if m_blk else ""
        has_wh = "@webhook-terra-canyon-${var.env}" in blk_txt
        desired["datadog_monitor.cheetah_order_error"] = {
            "name": f"[TerraMart][{env}][cht] Cheetah 注文受付API確定障害 ({{{{host.name}}}} / {{{{error_code.name}}}})",
            "env": env,
            "sys_code": "cht",
            "warning": int(ctx.get("cht_warning_threshold", 2)),
            "critical": int(ctx.get("cht_critical_threshold", 5)),
            "has_canyon_webhook": has_wh,
        }

    if 'resource "datadog_logs_custom_pipeline" "bison_legacy_pgw"' in combined:
        desired["datadog_logs_custom_pipeline.bison_legacy_pgw"] = {
            "name": f"[TerraMart][{env}][bsn] Bison Legacy Gateway Log Pipeline",
            "filter_query": f"source:legacy-pgw env:{env}",
            "grok_via_file": 'file("${path.module}/grok_rules/bison_pgw.grok")' in combined,
        }

    if 'resource "datadog_webhook" "terra_canyon"' in combined:
        desired["datadog_webhook.terra_canyon"] = {
            "name": f"terra-canyon-{env}",
            "url": ctx["canyon_ingest_url"],
            "api_type": "datadog_webhook",
        }

    if 'resource "datadog_dashboard_json" "zenith_portal_status"' in combined:
        desired["datadog_dashboard_json.zenith_portal_status"] = {
            "title": f"[Zenith Portal] Terra Tenant Integrated Status Dashboard ({env})",
            "default_env": env,
        }

    if 'resource "datadog_monitor" "beaver_metrics"' in combined and "for_each" in combined:
        bvr_specs = [
            ("cpu_high", "CPU高負荷継続", 75, 90),
            ("mem_usable_low", "メモリ使用率逼迫", 80, 92),
            ("queue_backlog", "在庫引当キュー滞留", 100, 300),
        ]
        for key, title, w, c in bvr_specs:
            desired[f'datadog_monitor.beaver_metrics["{key}"]'] = {
                "name": f"[TerraMart][{env}][bvr] Beaver {title} ({{{{host.name}}}})",
                "env": env,
                "sys_code": "bvr",
                "warning": w,
                "critical": c,
            }

    if 'resource "datadog_monitor" "bison_payment_error"' in combined:
        desired["datadog_monitor.bison_payment_error"] = {
            "name": f"[TerraMart][{env}][bsn] Bison 決済GW確定エラー ({{{{host.name}}}} / {{{{error_code.name}}}})",
            "env": env,
            "sys_code": "bsn",
            "warning": int(ctx.get("bsn_warning_threshold", 2)),
            "critical": int(ctx.get("bsn_critical_threshold", 5)),
            "has_canyon_webhook": True,
        }

    return desired


def compute_plan_diff(remote_res: dict[str, dict], desired_res: dict[str, dict]) -> tuple[list[str], int, int, int]:
    lines = []
    to_add = to_change = to_destroy = 0

    all_addrs = sorted(set(remote_res.keys()) | set(desired_res.keys()))
    for addr in all_addrs:
        if addr not in remote_res:
            to_add += 1
            lines.append(f"  + create {addr}")
        elif addr not in desired_res:
            to_destroy += 1
            lines.append(f"  - destroy {addr}")
        elif remote_res[addr] != desired_res[addr]:
            to_change += 1
            lines.append(f"  ~ update in-place {addr} (drift / config diff detected):")
            r_obj, d_obj = remote_res[addr], desired_res[addr]
            for k in sorted(set(r_obj.keys()) | set(d_obj.keys())):
                if r_obj.get(k) != d_obj.get(k):
                    lines.append(f"      ~ {k}: {json.dumps(r_obj.get(k), ensure_ascii=False)} -> {json.dumps(d_obj.get(k), ensure_ascii=False)}")

    return lines, to_add, to_change, to_destroy


def main():
    parser = argparse.ArgumentParser(description="Terraform × Datadog Plan / Apply & GUI Drift Simulator")
    parser.add_argument("--dir", required=True, help="Terraform ディレクトリ (例: iac_work)")
    parser.add_argument("--tfvars", required=True, help="--dir からの .tfvars 相対パス (例: envs/stg.tfvars)")
    parser.add_argument("--remote-state", help="比較・更新対象のリモートステート JSON パス (未指定時は <dir>/tmp_out/<env>.tfstate)")
    parser.add_argument("--action", choices=["plan", "apply"], default="plan")
    parser.add_argument("--assert-no-drift", action="store_true", help="差分が 0 (No changes) であることを検証する")
    args = parser.parse_args()

    tf_dir = Path(args.dir)
    ctx = extract_var_defaults((tf_dir / "variables.tf").read_text(encoding="utf-8"))
    tfv_p = tf_dir / args.tfvars
    if not tfv_p.exists():
        tfv_p = Path(args.tfvars)
    ctx.update(parse_tfvars(tfv_p.read_text(encoding="utf-8")))

    env = ctx["env"]
    if env not in ("dev", "stg", "prd"):
        raise SystemExit(f"❌ env='{env}' は dev / stg / prd のいずれかで指定してください。")

    state_path = Path(args.remote_state) if args.remote_state else (tf_dir / "tmp_out" / f"{env}.tfstate")
    remote_data = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"env": env, "resources": {}}
    remote_res = remote_data.get("resources", {})

    desired_res = build_desired_resources(tf_dir, ctx)
    diff_lines, to_add, to_change, to_destroy = compute_plan_diff(remote_res, desired_res)

    if args.assert_no_drift:
        if diff_lines:
            print(f"❌ ドリフト（未反映差分）が残っています ({state_path}):")
            for dl in diff_lines:
                print(dl)
            raise SystemExit(1)
        print(f"No changes. Your infrastructure matches the configuration. (env={env}, resources={len(desired_res)})")
        return

    if not diff_lines:
        print(f"No changes. Your infrastructure matches the configuration. (env={env}, resources={len(desired_res)})")
        return

    print(f"=== Terraform × Datadog Plan (env={env}, state={state_path}) ===")
    for dl in diff_lines:
        print(dl)
    print(f"\nPlan: {to_add} to add, {to_change} to change, {to_destroy} to destroy.")

    if args.action == "apply":
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps({"env": env, "resources": desired_res}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Apply complete! Resources: {to_add} added, {to_change} changed, {to_destroy} destroyed.")


if __name__ == "__main__":
    main()
