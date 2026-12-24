#!/usr/bin/env python3
"""Canyon 署名・User-Agent 検問付き Mesa 取込API受口 (:18081) ＆ オフライン用 Zabbix 7.0 JSON-RPC 模擬サーバ (:18080)"""
import argparse
from datetime import datetime, timezone
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import threading
import time

ALLOWED_UA_PREFIXES = ("Terra-Zabbix-Sender/", "Datadog/", "Terra-Falcon-Relay/", "TwilioProxy/")
VALID_API_TYPES = {"zabbix_action", "datadog_webhook", "remote_mail", "cloud_public_api"}

MESA_STORE = {"event_db": [], "core_db": [], "rejected_count": 0}
ZBX_STATE = {
    "tokens": {"zbx70-local-dev-token": "Admin"},
    "groups": [{"groupid": "20", "name": "Terra/Platform/Mesa-Dev"}],
    "hosts": [
        {"hostid": "10601", "host": "msa-dev-eap01", "name": "[dev] Mesa 取込AP 01", "status": "0"},
        {"hostid": "10602", "host": "msa-dev-eng01", "name": "[dev] Mesa 判定エンジン 01", "status": "0"},
        {"hostid": "10603", "host": "cld-dev-db01", "name": "[dev] Caldera 2層DB Primary 01", "status": "0"},
    ],
    "maintenances": [],
}
STATE_LOCK = threading.Lock()


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_mesa_handler(expected_secret: str):
    class MesaReceiverHandler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: dict):
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == "/health":
                self._send(200, {"service": "mock-mesa-receiver", "canyon_guard": "active", "status": "ok"})
            elif self.path == "/events/summary":
                with STATE_LOCK:
                    self._send(200, {
                        "event_db_count": len(MESA_STORE["event_db"]),
                        "core_db_count": len(MESA_STORE["core_db"]),
                        "rejected_count": MESA_STORE["rejected_count"],
                        "events": list(MESA_STORE["event_db"]),
                    })
            else:
                self._send(404, {"error": "not_found"})

        def do_POST(self):
            if self.path != "/ingest":
                self._send(404, {"error": "not_found"})
                return

            length = int(self.headers.get("Content-Length", "0"))
            raw_bytes = self.rfile.read(length)

            # 1. Canyon User-Agent check
            ua = self.headers.get("User-Agent", "")
            if not any(ua.startswith(pref) for pref in ALLOWED_UA_PREFIXES):
                with STATE_LOCK:
                    MESA_STORE["rejected_count"] += 1
                self._send(403, {"accepted": False, "error": "REJECTED_USER_AGENT", "ua": ua})
                return

            # 2. Canyon HMAC-SHA256 X-Terra-Signature check
            provided_sig = self.headers.get("X-Terra-Signature", "").strip().lower()
            calc_sig = hmac.new(expected_secret.encode("utf-8"), raw_bytes, hashlib.sha256).hexdigest().lower()
            if not provided_sig or not hmac.compare_digest(provided_sig, calc_sig):
                with STATE_LOCK:
                    MESA_STORE["rejected_count"] += 1
                self._send(401, {"accepted": False, "error": "INVALID_SIGNATURE"})
                return

            # 3. JSON schema & api_type validation
            try:
                payload = json.loads(raw_bytes.decode("utf-8"))
            except json.JSONDecodeError:
                with STATE_LOCK:
                    MESA_STORE["rejected_count"] += 1
                self._send(400, {"accepted": False, "error": "INVALID_JSON"})
                return

            req_fields = ("event_id", "api_type", "tenant", "system", "sys_code", "env", "host", "severity", "status", "title")
            missing = [k for k in req_fields if not payload.get(k)]
            if missing:
                self._send(400, {"accepted": False, "error": "MISSING_FIELDS", "fields": missing})
                return

            if payload["api_type"] not in VALID_API_TYPES:
                self._send(400, {"accepted": False, "error": "INVALID_API_TYPE"})
                return
            if payload["status"] not in ("trigger", "resolve"):
                self._send(400, {"accepted": False, "error": "INVALID_STATUS"})
                return
            if payload["severity"] not in ("critical", "warning", "info"):
                self._send(400, {"accepted": False, "error": "INVALID_SEVERITY"})
                return

            with STATE_LOCK:
                raw_id = len(MESA_STORE["event_db"]) + 1
                rec = {"raw_id": raw_id, "received_at": now_iso(), **payload}
                MESA_STORE["event_db"].append(rec)
                MESA_STORE["core_db"].append({
                    "incident_id": f"INC-ZBX-{raw_id:04d}",
                    "source_raw_id": raw_id,
                    "tenant": payload["tenant"],
                    "sys_code": payload["sys_code"],
                    "status": payload["status"],
                    "severity": payload["severity"],
                })

            self._send(202, {"accepted": True, "raw_id": raw_id, "status": payload["status"]})

        def log_message(self, fmt, *args):
            return

    return MesaReceiverHandler


def make_zabbix_rpc_handler():
    """Zabbix 7.0 LTS 互換 JSON-RPC 2.0 エミュレータ (Bearer認証強制・旧authキー拒否)"""
    class ZabbixRpcHandler(BaseHTTPRequestHandler):
        def _rpc_ok(self, req_id, result):
            body = json.dumps({"jsonrpc": "2.0", "result": result, "id": req_id}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _rpc_err(self, req_id, code: int, msg: str, data: str):
            body = json.dumps({"jsonrpc": "2.0", "error": {"code": code, "message": msg, "data": data}, "id": req_id}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if not self.path.startswith("/api_jsonrpc.php"):
                self.send_response(404)
                self.end_headers()
                return

            length = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            req_id = req.get("id", 1)
            method = req.get("method", "")
            params = req.get("params", {})

            # Zabbix 7.0 strictly rejects deprecated "auth" top-level property
            if "auth" in req:
                self._rpc_err(req_id, -32602, "Invalid params.", 'Unexpected parameter "auth" (Zabbix 7.0 requires Authorization: Bearer header!)')
                return

            if method == "apiinfo.version":
                self._rpc_ok(req_id, "7.0.6")
                return

            if method == "user.login":
                username = params.get("username") or params.get("user")
                if not username or not params.get("password"):
                    self._rpc_err(req_id, -32500, "Login failed.", "Missing username or password.")
                    return
                tok = "zbx70-" + secrets.token_hex(12)
                with STATE_LOCK:
                    ZBX_STATE["tokens"][tok] = username
                self._rpc_ok(req_id, tok)
                return

            # All other methods require Authorization: Bearer <token>
            auth_hdr = self.headers.get("Authorization", "")
            if not auth_hdr.startswith("Bearer "):
                self._rpc_err(req_id, -32602, "Not authorized.", "Missing Authorization: Bearer <token> header.")
                return
            token = auth_hdr[len("Bearer "):].strip()
            with STATE_LOCK:
                valid_tok = token in ZBX_STATE["tokens"]
            if not valid_tok:
                self._rpc_err(req_id, -32500, "Session terminated.", "Invalid Bearer token.")
                return

            if method == "host.get":
                flt = params.get("filter", {})
                target_hosts = flt.get("host")
                if isinstance(target_hosts, str):
                    target_hosts = [target_hosts]
                with STATE_LOCK:
                    hosts = list(ZBX_STATE["hosts"])
                if target_hosts:
                    hosts = [h for h in hosts if h["host"] in target_hosts]
                self._rpc_ok(req_id, hosts)
                return

            if method == "hostgroup.get":
                with STATE_LOCK:
                    self._rpc_ok(req_id, list(ZBX_STATE["groups"]))
                return

            if method == "host.create":
                with STATE_LOCK:
                    new_id = str(10610 + len(ZBX_STATE["hosts"]))
                    ZBX_STATE["hosts"].append({
                        "hostid": new_id,
                        "host": params.get("host", f"host-{new_id}"),
                        "name": params.get("name", params.get("host", "")),
                        "status": "0",
                    })
                self._rpc_ok(req_id, {"hostids": [new_id]})
                return

            if method == "maintenance.create":
                name = params.get("name")
                hosts_p = params.get("hosts") or []
                tperiods = params.get("timeperiods") or []
                if not name or not hosts_p or not tperiods:
                    self._rpc_err(req_id, -32602, "Invalid params.", "maintenance.create requires name, hosts, and timeperiods.")
                    return
                with STATE_LOCK:
                    mid = str(500 + len(ZBX_STATE["maintenances"]) + 1)
                    ZBX_STATE["maintenances"].append({
                        "maintenanceid": mid,
                        "name": name,
                        "active_since": params.get("active_since"),
                        "active_till": params.get("active_till"),
                        "hosts": hosts_p,
                        "timeperiods": tperiods,
                    })
                self._rpc_ok(req_id, {"maintenanceids": [mid]})
                return

            if method == "maintenance.get":
                with STATE_LOCK:
                    self._rpc_ok(req_id, list(ZBX_STATE["maintenances"]))
                return

            self._rpc_err(req_id, -32601, "Method not found.", f"Unsupported method: {method}")

        def log_message(self, fmt, *args):
            return

    return ZabbixRpcHandler


def main():
    parser = argparse.ArgumentParser(description="Mock Mesa Receiver & Zabbix 7.0 JSON-RPC Emulator")
    parser.add_argument("--port", type=int, default=18081, help="Mesa Ingest API port (default: 18081)")
    parser.add_argument("--zbx-port", type=int, default=18080, help="Mock Zabbix JSON-RPC port (default: 18080)")
    parser.add_argument("--with-mock-zabbix-api", action="store_true", help="Zabbix 7.0 JSON-RPC 模擬サーバも同時起動する")
    parser.add_argument("--daemon", action="store_true", help="バックグラウンド起動")
    parser.add_argument("--stop-daemon", action="store_true", help="バックグラウンド停止")
    args = parser.parse_args()

    runtime_dir = Path("tmp_out/zbx_mock")
    pid_file = runtime_dir / "mock_receiver.pid"
    log_file = runtime_dir / "mock_receiver.log"

    if args.stop_daemon:
        if pid_file.exists():
            pid = int(pid_file.read_text(encoding="utf-8").strip())
            try:
                os.kill(pid, signal.SIGTERM)
                print(f"Stopped local mock Zabbix/Mesa daemon (PID={pid}).")
            except ProcessLookupError:
                print("Daemon already stopped.")
            pid_file.unlink(missing_ok=True)
        else:
            print("No running local mock daemon found.")
        return

    if args.daemon:
        runtime_dir.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, str(Path(__file__).resolve()), "--port", str(args.port), "--zbx-port", str(args.zbx_port)]
        if args.with_mock_zabbix_api:
            cmd.append("--with-mock-zabbix-api")
        log_fh = open(log_file, "a", encoding="utf-8")
        proc = subprocess.Popen(cmd, stdout=log_fh, stderr=log_fh, start_new_session=True)
        pid_file.write_text(str(proc.pid), encoding="utf-8")
        time.sleep(0.6)
        print(f"✅ ローカル模擬デーモン起動完了 (PID={proc.pid}, Mesa=127.0.0.1:{args.port}, ZabbixAPI={args.with_mock_zabbix_api})")
        return

    secret = os.environ.get("ZABBIX_WEBHOOK_SECRET", "local-dev-zabbix-canyon-hmac-2026")
    servers = []
    bind_host = "0.0.0.0" if args.port == 8081 else "127.0.0.1"
    mesa_srv = ThreadingHTTPServer((bind_host, args.port), make_mesa_handler(secret))
    servers.append(mesa_srv)

    if args.with_mock_zabbix_api:
        zbx_srv = ThreadingHTTPServer(("127.0.0.1", args.zbx_port), make_zabbix_rpc_handler())
        servers.append(zbx_srv)

    for s in servers:
        threading.Thread(target=s.serve_forever, daemon=True).start()

    print(f"[mock_mesa_receiver] Mesa={bind_host}:{args.port}, MockZabbix={args.with_mock_zabbix_api}(:{args.zbx_port})", flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for s in servers:
            s.shutdown()


if __name__ == "__main__":
    main()
