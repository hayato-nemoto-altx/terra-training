#!/usr/bin/env python3
"""Gale (S3 prefix routing -> Tenant SQS + maxReceiveCount=3 DLQ) -> Falcon Lambda -> Canyon/Mesa 実動シミュレータ"""
import argparse
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import os
from pathlib import Path
import threading

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_events"


class LocalMesaVerifyServer:
    def __init__(self, secret: str):
        self.secret = secret.encode("utf-8")
        self.accepted_events: list[dict] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                ua = self.headers.get("User-Agent", "")
                sig = self.headers.get("X-Terra-Signature", "")
                calc = hmac.new(outer.secret, raw, hashlib.sha256).hexdigest()

                if not ua.startswith("Terra-Falcon-Relay/"):
                    self.send_response(403)
                    self.end_headers()
                    return
                if not hmac.compare_digest(sig, calc):
                    self.send_response(401)
                    self.end_headers()
                    return

                payload = json.loads(raw.decode("utf-8"))
                outer.accepted_events.append(payload)
                self.send_response(202)
                self.end_headers()
                self.wfile.write(b'{"accepted":true}')

            def log_message(self, fmt, *args):
                return

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        self.httpd.shutdown()


def load_falcon_module(py_path: Path):
    spec = importlib.util.spec_from_file_location("student_falcon_ingest", str(py_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_pipeline_simulation(lambda_path: Path, test_tenant: str = "shared") -> list[str]:
    if not lambda_path.exists():
        return [f"Lambda ファイルが見つかりません: {lambda_path}"]

    falcon_mod = load_falcon_module(lambda_path)
    secret = "sim-canyon-hmac-2026"
    srv = LocalMesaVerifyServer(secret)
    srv.start()

    old_env = dict(os.environ)
    os.environ["MESA_INGEST_URL"] = f"http://127.0.0.1:{srv.port}/ingest"
    os.environ["FALCON_HMAC_SECRET"] = secret
    os.environ["DEFAULT_API_TYPE"] = "remote_mail"

    issues = []
    dlq_messages = []
    max_receive_count = 3

    try:
        test_objects = [
            ("incoming/vrt/alert_001.eml", (SAMPLE_DIR / "veritasmedia_alert_mail.eml").read_text(encoding="utf-8"), True),
            ("incoming/vrt/corrupt_999.eml", (SAMPLE_DIR / "malformed_corrupt_mail.eml").read_text(encoding="utf-8"), False),
        ]
        if test_tenant in ("atc", "all"):
            test_objects.append(
                ("incoming/atc/freezer_001.json", (SAMPLE_DIR / "atlascargo_freezer_alert.json").read_text(encoding="utf-8"), True)
            )

        for obj_key, content, should_succeed in test_objects:
            sqs_event = {"Records": [{"body": json.dumps({"object_key": obj_key, "raw_content": content})}]}
            attempts = 0
            succeeded = False
            while attempts < max_receive_count:
                attempts += 1
                try:
                    falcon_mod.lambda_handler(sqs_event, None)
                    succeeded = True
                    break
                except Exception as exc:
                    last_err = str(exc)
            if not succeeded:
                dlq_messages.append({"object_key": obj_key, "attempts": attempts, "reason": last_err})

            if should_succeed and not succeeded:
                issues.append(f"正常イベント `{obj_key}` の取込が失敗して DLQ へ落ちてしまいました: {dlq_messages[-1]['reason']}")
            if (not should_succeed) and succeeded:
                issues.append(f"破損イベント `{obj_key}` がエラーにならず素通りしてしまいました。")

        tenants_received = {ev.get("tenant") for ev in srv.accepted_events}
        if "veritasmedia" not in tenants_received:
            issues.append("VeritasMedia (`veritasmedia`) の `.eml` アラートが Mesa 受口に届いていません。")
        if test_tenant in ("atc", "all") and "atlascargo" not in tenants_received:
            issues.append("AtlasCargo (`atlascargo`) の `.json` アラートが Mesa 受口に届いていません。")
        if any(ev.get("api_type") != "remote_mail" for ev in srv.accepted_events):
            issues.append("正規化後の `api_type` が `\"remote_mail\"` に補完されていません。")
        if len(dlq_messages) != 1 or dlq_messages[0]["attempts"] != 3:
            issues.append(f"破損メールの3回リトライ ➔ DLQ 隔離動作が期待通りではありません (dlq={dlq_messages})。")
    finally:
        os.environ.clear()
        os.environ.update(old_env)
        srv.stop()

    if not issues:
        print("=== Gale (S3/SQS+DLQ) ➔ Falcon (Lambda) ➔ Canyon/Mesa 実動シミュレーション ===")
        for ev in srv.accepted_events:
            print(f"  ✅ [Mesa 202 Accepted] tenant={ev['tenant']:14s} | api_type={ev['api_type']} | host={ev['host']} | title={ev['title']}")
        for dm in dlq_messages:
            print(f"  🛡️ [DLQ Isolated]      key={dm['object_key']} after {dm['attempts']} retries -> gal-sqs-dlq01")
        print("\n✅ PASS: 遠隔メール/JSON正規化・Canyon署名通過・破損メッセージのDLQ隔離すべて正常動作しました！")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Simulate Gale S3/SQS/DLQ -> Falcon Lambda -> Mesa Ingest")
    parser.add_argument("--lambda-file", required=True, help="lambda_work/falcon_ingest.py")
    parser.add_argument("--tf-dir", help="Terraform ディレクトリ (オプション)")
    parser.add_argument("--test-tenant", choices=["shared", "vrt", "atc", "all"], default="shared")
    args = parser.parse_args()

    issues = run_pipeline_simulation(Path(args.lambda_file), test_tenant=args.test_tenant)
    if issues:
        print("❌ パイプラインシミュレーション不合格:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
