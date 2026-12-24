#!/usr/bin/env python3
"""社内プロキシ等で Terraform CLI が導入できない環境向けのローカル HCL 動作シミュレータ (Python 3 標準ライブラリのみ)"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re


def parse_simple_kv(text: str) -> dict:
    """tfvars や変数デフォルト値からプリミティブ・配列を簡易抽出する"""
    vals = {}
    for m in re.finditer(r'^\s*([a-zA-Z0-9_]+)\s*=\s*(.+?)\s*$', text, flags=re.MULTILINE):
        k, raw_v = m.group(1), m.group(2).strip()
        if raw_v.startswith('"') and raw_v.endswith('"'):
            vals[k] = raw_v[1:-1]
        elif raw_v in ("true", "false"):
            vals[k] = (raw_v == "true")
        elif re.fullmatch(r"-?\d+", raw_v):
            vals[k] = int(raw_v)
        elif raw_v.startswith("[") and raw_v.endswith("]"):
            vals[k] = json.loads(raw_v)
    return vals


def extract_var_defaults(vars_tf_text: str) -> tuple[dict, set]:
    defaults = {}
    sensitive_vars = set()
    blocks = re.findall(r'variable\s+"([a-zA-Z0-9_]+)"\s*\{(.*?)\n\}', vars_tf_text, flags=re.DOTALL)
    for vname, body in blocks:
        if re.search(r'sensitive\s*=\s*true', body):
            sensitive_vars.add(vname)
        dm = re.search(r'default\s*=\s*(.+)', body)
        if dm:
            raw_v = dm.group(1).strip()
            if raw_v.startswith('"') and raw_v.endswith('"'):
                defaults[vname] = raw_v[1:-1]
            elif raw_v in ("true", "false"):
                defaults[vname] = (raw_v == "true")
            elif re.fullmatch(r"-?\d+", raw_v):
                defaults[vname] = int(raw_v)
    return defaults, sensitive_vars


def main():
    parser = argparse.ArgumentParser(description="Offline Terraform Local Simulator (plan / apply / destroy)")
    parser.add_argument("--dir", required=True, help="対象の Terraform ディレクトリパス")
    parser.add_argument("--tfvars", help="読み込む .tfvars ファイル（--dir からの相対パス）")
    parser.add_argument("--action", choices=["plan", "apply", "destroy"], default="plan")
    args = parser.parse_args()

    tf_dir = Path(args.dir)
    main_tf = (tf_dir / "main.tf").read_text(encoding="utf-8")
    vars_tf = (tf_dir / "variables.tf").read_text(encoding="utf-8") if (tf_dir / "variables.tf").exists() else ""

    ctx, sensitive_vars = extract_var_defaults(vars_tf)
    env_tag = "default"
    if args.tfvars:
        tfv_path = tf_dir / args.tfvars
        ctx.update(parse_simple_kv(tfv_path.read_text(encoding="utf-8")))
        env_tag = tfv_path.stem

    for k, v in os.environ.items():
        if k.startswith("TF_VAR_"):
            ctx[k[len("TF_VAR_"):]] = v

    # Validate env / sys_code if present
    if "env" in ctx and ctx["env"] not in ("dev", "stg", "prd"):
        raise SystemExit(f"❌ Validation Error: env='{ctx['env']}' は dev / stg / prd のいずれかで指定してください。")
    if "sys_code" in ctx and not re.fullmatch(r"[a-z]{3}", str(ctx["sys_code"])):
        raise SystemExit(f"❌ Validation Error: sys_code='{ctx['sys_code']}' は小文字3文字で指定してください。")

    tmp_out = tf_dir / "tmp_out"
    tmp_out.mkdir(parents=True, exist_ok=True)
    state_file = tmp_out / f"sim_{env_tag}.tfstate"
    prev_state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else None

    # Determine resource model (step3 terraform_data vs local_file)
    if 'resource "terraform_data" "caldera_db_cluster"' in main_tf:
        res_addr = "terraform_data.caldera_db_cluster"
        replace_keys = {"cluster_identifier": ctx.get("cluster_identifier"), "engine_major_version": ctx.get("engine_major_version")}
        desired = {
            "replace_keys": replace_keys,
            "attributes": {
                "cluster_identifier": ctx.get("cluster_identifier"),
                "engine_major_version": ctx.get("engine_major_version"),
                "cpu_critical_percent": ctx.get("cpu_critical_percent"),
                "backup_retention_days": ctx.get("backup_retention_days"),
                "ha_enabled": ctx.get("ha_enabled"),
            },
            "out_file": None,
        }
    else:
        role = ctx.get("role", "apigw" if ctx.get("sys_code") == "cny" else ("eap" if "mesa_eap" in main_tf else "api"))
        sys_code = ctx.get("sys_code", "msa")
        env_name = ctx.get("env", "dev")
        host_id = f"{sys_code}-{env_name}-{role}01"
        out_json_path = tmp_out / f"{host_id}.json"
        payload = {
            "host_id": host_id,
            "tenant": ctx.get("tenant", "platform"),
            "system": ctx.get("system", "mesa"),
            "sys_code": sys_code,
            "env": env_name,
            "tags": {
                "tenant": ctx.get("tenant", "platform"),
                "system": ctx.get("system", "mesa"),
                "sys_code": sys_code,
                "env": env_name,
                "managed_by": "terraform",
            },
        }
        for opt_k in ("instance_count", "cpu_critical_percent", "ha_replicas", "waf_mode", "allowed_source_cidrs"):
            if opt_k in ctx:
                payload[opt_k] = ctx[opt_k]
        for sk in sensitive_vars:
            if sk in ctx:
                payload["signing_key_sha256_prefix"] = hashlib.sha256(str(ctx[sk]).encode("utf-8")).hexdigest()[:12]
        res_addr = "local_file.managed_manifest"
        desired = {"replace_keys": {"filename": str(out_json_path)}, "attributes": payload, "out_file": str(out_json_path)}

    # Check if physical file was manually deleted while state exists
    file_missing_drift = bool(desired["out_file"] and prev_state and not Path(desired["out_file"]).exists())

    if args.action == "destroy":
        if desired["out_file"] and Path(desired["out_file"]).exists():
            Path(desired["out_file"]).unlink()
        state_file.unlink(missing_ok=True)
        print(f"Plan: 0 to add, 0 to change, 1 to destroy.\nDestroy complete! Resources: 1 destroyed.")
        return

    if prev_state is None or file_missing_drift:
        action_sym, summary = "+ create", "Plan: 1 to add, 0 to change, 0 to destroy."
    elif prev_state["replace_keys"] != desired["replace_keys"]:
        action_sym = "-/+ destroy and then create replacement (# forces replacement)"
        summary = "Plan: 1 to add, 0 to change, 1 to destroy."
    elif prev_state["attributes"] != desired["attributes"]:
        action_sym, summary = "~ update in-place", "Plan: 0 to add, 1 to change, 0 to destroy."
    else:
        print("No changes. Your infrastructure matches the configuration.")
        return

    print(f"Terraform Simulator Plan ({tf_dir}):\n  {action_sym} {res_addr}\n{summary}")
    if args.action == "apply":
        if desired["out_file"]:
            Path(desired["out_file"]).write_text(json.dumps(desired["attributes"], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        state_file.write_text(json.dumps(desired, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("Apply complete!")
        if (tf_dir / "outputs.tf").exists():
            print("\nOutputs:")
            print(f'  identifier = "{desired["attributes"].get("host_id", "cld-prd-db01")}"')
            if sensitive_vars:
                print("  sensitive_output = <sensitive>")


if __name__ == "__main__":
    main()
