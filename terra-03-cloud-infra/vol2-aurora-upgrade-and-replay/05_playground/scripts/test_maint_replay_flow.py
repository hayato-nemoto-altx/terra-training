#!/usr/bin/env python3
"""第3・4・5コマ用：DBメンテ静観制御・Gale S3 退避・api_type 追加＆後方互換補完・Mesa asg-eap 冪等再連携テストハーネス"""
import argparse
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import threading

LEGACY_SAMPLE_PATH = Path(__file__).resolve().parent.parent / "sample_s3_alerts" / "legacy_s3_event_no_apitype.json"
ALLOWED_UA = ("Datadog/", "Terra-Zabbix-Sender/", "Terra-Falcon-Relay/", "AmazonSNS/", "Google-Alerts/")


def load_py_module(mod_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(mod_name, str(file_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_suppression_window(sup_path: Path) -> list[str]:
    if not sup_path.exists():
        return [f"静観設定ファイルが見つかりません: {sup_path}"]
    data = json.loads(sup_path.read_text(encoding="utf-8"))
    issues = []
    tags = set(data.get("suppress_scope_tags", []))
    if "tenant:platform" not in tags or ("sys_code:cld" not in tags and "sys_code:msa" not in tags):
        issues.append(f"[{sup_path}] 静観スコープが広すぎます！`tenant:platform` かつ `sys_code:cld` に限定し、他テナントの本番アラートを巻き添えにしないでください。")
    if data.get("keep_tenant_alert_ingestion_active") is not True:
        issues.append(f"[{sup_path}] `keep_tenant_alert_ingestion_active` を `true` にしてください。")
    if data.get("enable_gale_s3_parking") is not True:
        issues.append(f"[{sup_path}] `enable_gale_s3_parking` を `true` にしてください。")
    if not data.get("start") or not data.get("end"):
        issues.append(f"[{sup_path}] 解除忘れ防止のため `start` と `end` の両方を設定してください。")
    return issues


def run_park_only_test(eap_path: Path, sup_path: Path) -> list[str]:
    issues = check_suppression_window(sup_path)
    if not eap_path.exists():
        return issues + [f"ハンドラが見つかりません: {eap_path}"]
    eap_mod = load_py_module("student_eap_park", eap_path)

    with tempfile.TemporaryDirectory() as tmpd:
        s3_dir = Path(tmpd) / "gale_s3"
        caldera_db: dict[str, dict] = {}
        code, body = eap_mod.handle_incoming_alert(
            {"User-Agent": "Datadog/1.0"},
            {"event_id": "evt-park-001", "tenant": "terramart", "sys_code": "bsn", "env": "prd", "title": "Payment timeout"},
            maint_mode=True,
            caldera_db_online=False,
            s3_park_dir=s3_dir,
            caldera_event_db=caldera_db,
        )
        parked_files = list(s3_dir.rglob("*.json"))
        if code != 202 or body.get("mode") != "parked_to_s3" or len(parked_files) != 1:
            issues.append(f"DBメンテ中 (`maint_mode=True, caldera_db_online=False`) に S3 退避されませんでした (HTTP {code}, files={len(parked_files)})。")
    return issues


def run_api_type_test(eap_path: Path, norm_path: Path) -> list[str]:
    issues = []
    if not eap_path.exists() or not norm_path.exists():
        return [f"必要なモジュールが見つかりません: {eap_path}, {norm_path}"]
    eap_mod = load_py_module("student_eap_v2", eap_path)
    norm_mod = load_py_module("student_norm", norm_path)

    # 1. Producer test: 4 requests without api_type in body -> resolved via User-Agent and persisted to S3 JSON!
    ua_matrix = [
        ("Datadog/Webhook-1.0", "datadog_webhook"),
        ("Terra-Zabbix-Sender/1.0", "zabbix_action"),
        ("Terra-Falcon-Relay/1.0", "remote_mail"),
        ("AmazonSNS/CloudWatch-1.0", "cloud_public_api"),
    ]
    with tempfile.TemporaryDirectory() as tmpd:
        s3_dir = Path(tmpd) / "gale_s3"
        caldera_db: dict[str, dict] = {}
        for idx, (ua, expected_api_type) in enumerate(ua_matrix, 1):
            ev_id = f"evt-ua-{idx}"
            code, _ = eap_mod.handle_incoming_alert(
                {"User-Agent": ua},
                {"event_id": ev_id, "tenant": "terramart", "sys_code": "bsn", "env": "prd", "title": f"Test {idx}"},
                maint_mode=True,
                caldera_db_online=False,
                s3_park_dir=s3_dir,
                caldera_event_db=caldera_db,
            )
            saved_f = s3_dir / f"parked/prd/{ev_id}.json"
            if code != 202 or not saved_f.exists():
                issues.append(f"[S3保存側] User-Agent='{ua}' のイベントが S3 に保存されませんでした。")
                continue
            saved_json = json.loads(saved_f.read_text(encoding="utf-8"))
            if saved_json.get("api_type") != expected_api_type:
                issues.append(f"[S3保存側] User-Agent='{ua}' から `api_type='{expected_api_type}'` が S3 JSON に記録されていません（現在: {saved_json.get('api_type')!r}）。")

    # 2. Consumer backward-compatibility test: legacy v1 objects without api_type
    legacy_dd = json.loads(LEGACY_SAMPLE_PATH.read_text(encoding="utf-8"))
    legacy_cases = [
        (legacy_dd, "parked/prd/dd-1.json", "datadog_webhook"),
        ({"event_id": "zbx-8812", "tenant": "atlascargo", "zabbix_severity": "High", "title": "Host down"}, "parked/prd/zbx.json", "zabbix_action"),
        ({"event_id": "flc-mail-09", "tenant": "veritasmedia", "mail_from": "mon@example.com", "title": "RAID alert"}, "parked/prd/mail.eml", "remote_mail"),
        ({"event_id": "gcp-55", "tenant": "meridiantravel", "cloud_provider": "gcp", "title": "5xx burst"}, "parked/prd/cld.json", "cloud_public_api"),
    ]
    for obj, key, expected_t in legacy_cases:
        out = norm_mod.ensure_s3_alert_api_type(obj, s3_key=key)
        if out.get("api_type") != expected_t:
            issues.append(f"[後方互換補完] 旧形式イベント (event_id={obj['event_id']}) の `api_type` 推論結果が不正です（期待: {expected_t}, 現在: {out.get('api_type')!r}）。")

    return issues


def run_full_replay_test(eap_path: Path, norm_path: Path, replay_path: Path) -> list[str]:
    issues = run_api_type_test(eap_path, norm_path)
    if issues:
        return issues
    if not replay_path.exists():
        return [f"再連携ハンドラが見つかりません: {replay_path}"]

    eap_mod = load_py_module("student_eap_full", eap_path)
    # Add normalizer's directory to sys.path so replay_handler can import s3_alert_normalizer
    import sys
    norm_dir = str(norm_path.resolve().parent)
    if norm_dir not in sys.path:
        sys.path.insert(0, norm_dir)
    replay_mod = load_py_module("student_replay_full", replay_path)

    secret = "e2e-maint-replay-hmac-secret"
    caldera_db: dict[str, dict] = {}

    with tempfile.TemporaryDirectory() as tmpd:
        s3_dir = Path(tmpd) / "gale_s3"

        # Step A: During DB Maintenance (DB offline), park 4 live incoming alerts
        live_arrivals = [
            ("Datadog/1.0", {"event_id": "evt-live-1", "tenant": "terramart", "sys_code": "cht", "env": "prd", "title": "Cheetah deadlock"}),
            ("Terra-Zabbix-Sender/1.0", {"event_id": "evt-live-2", "tenant": "atlascargo", "sys_code": "msa", "env": "prd", "title": "Agent unreachable"}),
            ("Terra-Falcon-Relay/1.0", {"event_id": "evt-live-3", "tenant": "veritasmedia", "sys_code": "flc", "env": "prd", "title": "CMS disk fault"}),
            ("AmazonSNS/CloudWatch-1.0", {"event_id": "evt-live-4", "tenant": "terrapay", "sys_code": "bsn", "env": "prd", "title": "ALB 5xx spike"}),
        ]
        for ua, payload in live_arrivals:
            st_code, _ = eap_mod.handle_incoming_alert(
                {"User-Agent": ua}, payload,
                maint_mode=True, caldera_db_online=False, s3_park_dir=s3_dir, caldera_event_db=caldera_db,
            )
            if st_code != 202:
                return [f"メンテ中 S3 退避に失敗しました (HTTP {st_code})。"]

        # Also place 1 pre-upgrade legacy S3 object (missing api_type) into the parked bucket!
        legacy_file = s3_dir / "parked/prd/dd-legacy-20261225-0091.json"
        legacy_file.write_text(LEGACY_SAMPLE_PATH.read_text(encoding="utf-8"), encoding="utf-8")

        assert len(caldera_db) == 0, "DB should still have 0 rows during maintenance!"

        # Step B: Maintenance finishes! Start Mesa asg-eap HTTP server with Canyon signature guard & DB online
        class MesaAsgEapHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                ua = self.headers.get("User-Agent", "")
                sig = self.headers.get("X-Terra-Signature", "")
                calc = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()

                if not any(ua.startswith(p) for p in ALLOWED_UA):
                    self.send_response(403)
                    self.end_headers()
                    self.wfile.write(b'{"error":"REJECTED_USER_AGENT"}')
                    return
                if not sig or not hmac.compare_digest(sig, calc):
                    self.send_response(401)
                    self.end_headers()
                    self.wfile.write(b'{"error":"INVALID_SIGNATURE"}')
                    return

                payload = json.loads(raw.decode("utf-8"))
                code, res_dict = eap_mod.handle_incoming_alert(
                    dict(self.headers), payload,
                    maint_mode=False, caldera_db_online=True, s3_park_dir=s3_dir, caldera_event_db=caldera_db,
                )
                out_b = json.dumps(res_dict).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(out_b)))
                self.end_headers()
                self.wfile.write(out_b)

            def log_message(self, fmt, *args):
                return

        srv = ThreadingHTTPServer(("127.0.0.1", 0), MesaAsgEapHandler)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        old_env = dict(os.environ)
        os.environ["MESA_ASG_EAP_URL"] = f"http://127.0.0.1:{port}/ingest"
        os.environ["FALCON_HMAC_SECRET"] = secret

        try:
            parked_paths = sorted(s3_dir.rglob("*.json"))
            # Enqueue all 5 parked objects + 2 duplicate SQS messages to test At-Least-Once idempotency!
            sqs_records = []
            for p in parked_paths:
                rel_k = str(p.relative_to(s3_dir))
                sqs_records.append({"body": json.dumps({"s3_key": rel_k, "s3_object": json.loads(p.read_text(encoding="utf-8"))})})
            sqs_records.append(sqs_records[0])
            sqs_records.append(sqs_records[1])

            result = replay_mod.lambda_handler({"Records": sqs_records}, None)
        except Exception as exc:
            return [f"再連携 Lambda 実行エラー: {exc}"]
        finally:
            os.environ.clear()
            os.environ.update(old_env)
            srv.shutdown()

        if len(caldera_db) != 5:
            issues.append(f"再連携後の Caldera DB 格納件数が期待値(5件)と一致しません（現在: {len(caldera_db)}件）。")
        if result.get("replayed") != 5 or result.get("duplicates_skipped") != 2:
            issues.append(f"新規再連携(5件)と重複スキップ(2件)の集計が不正です: {result}")
        for eid, stored_rec in caldera_db.items():
            if stored_rec.get("api_type") not in {"datadog_webhook", "zabbix_action", "remote_mail", "cloud_public_api"}:
                issues.append(f"格納イベント `{eid}` の `api_type` が不正です: {stored_rec.get('api_type')}")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Test Caldera Maintenance S3 Parking, api_type Upgrade & Falcon Replay")
    parser.add_argument("--phase", choices=["park-only", "api-type-check", "full-replay"], required=True)
    parser.add_argument("--eap-handler", required=True, help="mesa_park_work/eap_park_handler.py")
    parser.add_argument("--suppression", help="db_work/maint_suppression_window.json")
    parser.add_argument("--normalizer", help="falcon_work/s3_alert_normalizer.py")
    parser.add_argument("--replay-handler", help="falcon_work/replay_handler.py")
    args = parser.parse_args()

    if args.phase == "park-only":
        issues = run_park_only_test(Path(args.eap_handler), Path(args.suppression))
    elif args.phase == "api-type-check":
        issues = run_api_type_test(Path(args.eap_handler), Path(args.normalizer))
    else:
        issues = run_full_replay_test(Path(args.eap_handler), Path(args.normalizer), Path(args.replay_handler))

    print(f"=== DBメンテ退避 ＆ 再連携パイプライン検証 (phase={args.phase}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の不合格項目があります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    if args.phase == "park-only":
        print("  ✅ 自己監視スコープ限定静観 ＆ DB停止中の Gale S3 無欠損退避 (202 parked_to_s3) OK")
    elif args.phase == "api-type-check":
        print("  ✅ 新規退避時の User-Agent ➔ api_type 自動記録 (v2) ＆ 旧形式4パターンの後方互換補完 OK")
    else:
        print("  ✅ メンテ中退避(4件) ＋ 旧形式(1件) ＝ 全5件の Mesa asg-eap 署名付き一括再連携 OK")
        print("  ✅ SQS 重複配信(2件)に対する event_id 冪等スキップ (二重登録 0件) OK")
    print("\n✅ PASS!")


if __name__ == "__main__":
    main()
