#!/usr/bin/env python3
"""ミニチュア Mesa (取込AP) / Caldera (2層DB模擬) / External Sink (Datadog & Slack模擬) サーバ
Docker Compose の各コンテナとしても、Docker未導入環境でのローカル一括デーモンとしても動作します。
"""
import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

ALLOWED_UA_PREFIXES = ("Datadog/", "Terra-Zabbix-Sender/", "Terra-Falcon-Relay/", "TwilioProxy/", "Terra-HealthCheck/")

CALDERA_STORE = {"event_db": [], "core_db": []}
SINK_STORE = {"datadog_events": [], "slack_messages": []}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def post_json(url: str, payload: dict, timeout: float = 3.0) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def get_json(url: str, timeout: float = 2.0) -> tuple[int, dict]:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def make_caldera_handler():
    class CalderaHandler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: dict):
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == "/health":
                self._send(200, {"service": "cld-dev-db01", "status": "ok"})
            elif self.path == "/db/summary":
                self._send(200, {
                    "service": "cld-dev-db01",
                    "event_db_count": len(CALDERA_STORE["event_db"]),
                    "core_db_incidents_count": len(CALDERA_STORE["core_db"]),
                    "latest_events": CALDERA_STORE["event_db"][-5:],
                    "latest_incidents": CALDERA_STORE["core_db"][-5:],
                })
            else:
                self._send(404, {"error": "not_found"})

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            if self.path == "/db/write":
                raw_id = len(CALDERA_STORE["event_db"]) + 1
                raw_rec = {
                    "raw_id": raw_id,
                    "event_id": payload.get("event_id", f"evt-{raw_id:05d}"),
                    "api_type": payload.get("api_type", "unknown"),
                    "tenant": payload.get("tenant", "unknown"),
                    "sys_code": payload.get("sys_code", "unk"),
                    "env": payload.get("env", "dev"),
                    "severity": payload.get("severity", "info"),
                    "ingest_state": "PROCESSED",
                    "received_at": now_iso(),
                }
                CALDERA_STORE["event_db"].append(raw_rec)
                inc_id = f"INC-{raw_id:04d}"
                CALDERA_STORE["core_db"].append({
                    "incident_id": inc_id,
                    "source_raw_id": raw_id,
                    "tenant": raw_rec["tenant"],
                    "sys_code": raw_rec["sys_code"],
                    "severity": raw_rec["severity"],
                    "title": payload.get("title", "(no title)"),
                    "notify_state": "PENDING",
                    "created_at": now_iso(),
                })
                print(f"[cld-dev-db01] Stored raw_id={raw_id} -> incident_id={inc_id}", flush=True)
                self._send(201, {"stored": True, "raw_id": raw_id, "incident_id": inc_id})
            else:
                self._send(404, {"error": "not_found"})

        def log_message(self, fmt, *args):
            return

    return CalderaHandler


def make_eap_handler(caldera_url: str):
    class MesaEapHandler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: dict):
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == "/health":
                reachable = False
                try:
                    st, _ = get_json(f"{caldera_url}/health")
                    reachable = (st == 200)
                except Exception:
                    reachable = False
                self._send(200, {
                    "service": "msa-dev-eap01",
                    "sys_code": "msa",
                    "status": "ok" if reachable else "degraded",
                    "caldera_db_url": caldera_url,
                    "caldera_reachable": reachable,
                    "checked_at": now_iso(),
                })
            else:
                self._send(404, {"error": "not_found"})

        def do_POST(self):
            if self.path != "/ingest":
                self._send(404, {"error": "not_found"})
                return

            ua = self.headers.get("User-Agent", "")
            if not any(ua.startswith(pref) for pref in ALLOWED_UA_PREFIXES):
                print(f"[msa-dev-eap01] WARN REJECTED_USER_AGENT ua='{ua}'", flush=True)
                self._send(403, {
                    "accepted": False,
                    "error": "REJECTED_USER_AGENT",
                    "detail": f"User-Agent '{ua}' is not permitted by Canyon/Mesa policy.",
                })
                return

            length = int(self.headers.get("Content-Length", "0"))
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            except json.JSONDecodeError:
                self._send(400, {"accepted": False, "error": "INVALID_JSON"})
                return

            for req_key in ("api_type", "tenant", "sys_code"):
                if not payload.get(req_key):
                    self._send(400, {"accepted": False, "error": f"MISSING_FIELD:{req_key}"})
                    return

            try:
                _, db_res = post_json(f"{caldera_url}/db/write", payload)
            except Exception as exc:
                print(f"[msa-dev-eap01] ERROR CALDERA_WRITE_FAILED err={exc}", flush=True)
                self._send(502, {"accepted": False, "error": "CALDERA_UNREACHABLE"})
                return

            print(
                f"[msa-dev-eap01] INFO ACCEPTED api_type={payload['api_type']} "
                f"tenant={payload['tenant']} sys_code={payload['sys_code']} incident={db_res.get('incident_id')}",
                flush=True,
            )
            self._send(202, {
                "accepted": True,
                "ingested_by": "msa-dev-eap01",
                "caldera_result": db_res,
            })

        def log_message(self, fmt, *args):
            return

    return MesaEapHandler


def make_sink_handler():
    class ExternalSinkHandler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: dict):
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == "/health":
                self._send(200, {"service": "mock-external-sink", "status": "ok"})
            elif self.path == "/sink/summary":
                self._send(200, SINK_STORE)
            else:
                self._send(404, {"error": "not_found"})

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            if self.path == "/api/v1/events":
                SINK_STORE["datadog_events"].append(payload)
                print(f"[mock-external-sink] Datadog event received: {payload.get('title')}", flush=True)
                self._send(202, {"status": "ok", "received": "datadog_custom_event"})
            elif self.path.startswith("/slack/"):
                SINK_STORE["slack_messages"].append(payload)
                print(f"[mock-external-sink] Slack message received: {payload.get('text')}", flush=True)
                self._send(200, {"ok": True, "received": "slack_webhook"})
            else:
                self._send(404, {"error": "not_found"})

        def log_message(self, fmt, *args):
            return

    return ExternalSinkHandler


def run_local_all(pid_file: Path):
    servers = [
        ThreadingHTTPServer(("127.0.0.1", 18082), make_caldera_handler()),
        ThreadingHTTPServer(("127.0.0.1", 18083), make_sink_handler()),
        ThreadingHTTPServer(("127.0.0.1", 18081), make_eap_handler("http://127.0.0.1:18082")),
    ]
    for srv in servers:
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
    pid_file.parent.mkdir(parents=True, exist_ok=True)
    pid_file.write_text(str(os.getpid()), encoding="utf-8")
    print("[local-all] Started miniature Mesa stack on localhost:18081(eap), 18082(caldera), 18083(sink)", flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for srv in servers:
            srv.shutdown()


def main():
    parser = argparse.ArgumentParser(description="Miniature Mesa / Caldera / Sink HTTP Simulator")
    parser.add_argument("--role", choices=["eap", "caldera", "sink", "local-all"], default="local-all")
    parser.add_argument("--port", type=int, default=8081)
    parser.add_argument("--daemon", action="store_true", help="local-all をバックグラウンド起動します")
    parser.add_argument("--stop-daemon", action="store_true", help="バックグラウンドの local-all を停止します")
    args = parser.parse_args()

    runtime_dir = Path("tmp_out/mini_mesa")
    pid_file = runtime_dir / "mesa_stack.pid"
    log_file = runtime_dir / "mesa_stack.log"

    if args.stop_daemon:
        if pid_file.exists():
            pid = int(pid_file.read_text(encoding="utf-8").strip())
            try:
                os.kill(pid, signal.SIGTERM)
                print(f"Stopped local miniature Mesa daemon (PID={pid}).")
            except ProcessLookupError:
                print("Daemon process was already stopped.")
            pid_file.unlink(missing_ok=True)
        else:
            print("No running local miniature Mesa daemon found.")
        return

    if args.role == "local-all":
        if args.daemon:
            runtime_dir.mkdir(parents=True, exist_ok=True)
            log_fh = open(log_file, "a", encoding="utf-8")
            proc = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), "--role", "local-all"],
                stdout=log_fh,
                stderr=log_fh,
                start_new_session=True,
            )
            time.sleep(0.8)
            print(f"✅ ローカルモードでミニチュア Mesa を起動しました (PID={proc.pid}, Log={log_file})")
            return
        run_local_all(pid_file)
        return

    if args.role == "caldera":
        srv = ThreadingHTTPServer(("0.0.0.0", args.port), make_caldera_handler())
    elif args.role == "sink":
        srv = ThreadingHTTPServer(("0.0.0.0", args.port), make_sink_handler())
    else:
        caldera_url = os.environ.get("CALDERA_DB_URL", "http://127.0.0.1:18082")
        srv = ThreadingHTTPServer(("0.0.0.0", args.port), make_eap_handler(caldera_url))

    print(f"[{args.role}] Listening on 0.0.0.0:{args.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
