#!/usr/bin/env python3
"""第5コマ改修用スターター：Zabbix API (JSON-RPC 2.0) によるホスト検索＆計画メンテナンス自動登録 CLI
⚠️ 注意: call_zabbix_rpc() が旧式(Zabbix 5.x/6.0)の `"auth": token` ボディパラメータを使っており、
Zabbix 7.0 ではエラーになります！HTTP ヘッダ `Authorization: Bearer <token>` 方式へ改修してください。
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
import urllib.request


def call_zabbix_rpc(api_url: str, method: str, params: dict, token: str | None = None) -> object:
    # TODO(第5コマ Step 2): JSONボディの "auth" キーを削除し、HTTPヘッダ Authorization: Bearer <token> に修正してください！
    payload = {
        "jsonrpc": "2.0",
        "method": method,
        "params": params,
        "id": 1,
    }
    if token:
        payload["auth"] = token  # ❌ Zabbix 7.0 では廃止！

    headers = {"Content-Type": "application/json-rpc"}
    req = urllib.request.Request(api_url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=5) as resp:
        res_body = json.loads(resp.read().decode("utf-8"))
    if "error" in res_body:
        err = res_body["error"]
        raise RuntimeError(f"Zabbix API Error ({err.get('code')}): {err.get('message')} {err.get('data', '')}")
    return res_body["result"]


def main():
    parser = argparse.ArgumentParser(description="Zabbix 7.0 Planned Maintenance Automation CLI")
    parser.add_argument("--target-host", required=True, help="メンテナンス対象ホスト名 (例: cld-dev-db01)")
    parser.add_argument("--duration-minutes", type=int, default=60, help="メンテナンス時間(分)")
    parser.add_argument("--output", required=True, help="登録結果サマリーJSONの出力先")
    args = parser.parse_args()

    api_url = os.environ.get("ZABBIX_API_URL", "http://localhost:18080/api_jsonrpc.php")
    token = os.environ.get("ZABBIX_API_TOKEN")
    if not token:
        user = os.environ.get("ZABBIX_USER", "Admin")
        pwd = os.environ.get("ZABBIX_PASSWORD", "zabbix")
        token = call_zabbix_rpc(api_url, "user.login", {"username": user, "password": pwd})

    # 1. 登録ホスト一覧から対象ホストを検索（Docker初期状態で未登録なら自動作成）
    hosts = call_zabbix_rpc(api_url, "host.get", {"output": ["hostid", "host", "name"], "filter": {"host": [args.target_host]}}, token=token)
    if not hosts:
        groups = call_zabbix_rpc(api_url, "hostgroup.get", {"output": ["groupid", "name"]}, token=token)
        gid = groups[0]["groupid"] if groups else "2"
        created = call_zabbix_rpc(api_url, "host.create", {
            "host": args.target_host,
            "groups": [{"groupid": gid}],
            "interfaces": [{"type": 1, "main": 1, "useip": 0, "ip": "", "dns": args.target_host, "port": "10050"}],
        }, token=token)
        host_id = created["hostids"][0]
    else:
        host_id = hosts[0]["hostid"]

    # 2. 計画メンテナンス期間を登録 (maintenance.create)
    now_ts = int(time.time())
    duration_sec = args.duration_minutes * 60
    maint_name = f"Terra Planned Maint: {args.target_host} ({now_ts})"
    res = call_zabbix_rpc(api_url, "maintenance.create", {
        "name": maint_name,
        "active_since": now_ts,
        "active_till": now_ts + duration_sec,
        "hosts": [{"hostid": host_id}],
        "timeperiods": [{"timeperiod_type": 0, "period": duration_sec}],
    }, token=token)

    summary = {
        "zabbix_api_version": call_zabbix_rpc(api_url, "apiinfo.version", {}),
        "auth_method": "http_bearer_header",
        "target_host": args.target_host,
        "hostid": str(host_id),
        "maintenanceid": str(res["maintenanceids"][0]),
        "maintenance_name": maint_name,
        "duration_minutes": args.duration_minutes,
        "registered_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    out_p = Path(args.output)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"✅ 計画メンテナンス登録完了: host={args.target_host} (hostid={host_id}) -> maintenanceid={summary['maintenanceid']}")


if __name__ == "__main__":
    main()
