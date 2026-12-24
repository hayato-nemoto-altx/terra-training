#!/usr/bin/env python3
"""Course 5 / Vol.1 全コマ対応：Mesa / Canyon / Caldera / Raven / Zenith 統合動作・セキュリティ・回帰テストハーネス"""
import argparse
import importlib.util
import io
import json
from pathlib import Path
import re
import sqlite3
import sys
import unittest

MESA_APP_DIR = Path(__file__).resolve().parent.parent / "mesa_app"
sys.path.insert(0, str(MESA_APP_DIR))
from ingest_api import VALID_API_TYPES, create_caldera_sqlite, ingest_raw_event
import judge_engine as default_judge_engine

UNRESOLVED_VAR_RE = re.compile(r"\{\{[^}]+\}\}")


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def render_template_obj(obj, ctx: dict):
    if isinstance(obj, str):
        out = obj
        for k, v in ctx.items():
            out = out.replace("{{" + k + "}}", str(v))
        return out
    if isinstance(obj, list):
        return [render_template_obj(x, ctx) for x in obj]
    if isinstance(obj, dict):
        return {k: render_template_obj(v, ctx) for k, v in obj.items()}
    return obj


def run_explore_demo() -> None:
    conn = create_caldera_sqlite()
    maint = [{"tenant": "meridiantravel", "sys_code": "cny", "host": "cny-prd-apigw01", "start": "2026-12-24T00:00:00Z", "end": "2026-12-24T23:59:59Z"}]

    demo_events = [
        {"event_id": "evt-1", "occurred_at": "2026-12-24T10:00:00Z", "api_type": "datadog_webhook", "tenant": "terramart", "sys_code": "bsn", "env": "prd", "host": "bsn-prd-api01", "severity": "critical", "status": "trigger", "dedup_key": "tmr:bsn:pgw", "title": "Bison PGW 502 spike"},
        {"event_id": "evt-2", "occurred_at": "2026-12-24T10:01:00Z", "api_type": "datadog_webhook", "tenant": "terramart", "sys_code": "bsn", "env": "prd", "host": "bsn-prd-api01", "severity": "critical", "status": "trigger", "dedup_key": "tmr:bsn:pgw", "title": "Bison PGW 502 spike (repeat)"},
        {"event_id": "evt-3", "occurred_at": "2026-12-24T10:02:00Z", "api_type": "cloud_public_api", "tenant": "meridiantravel", "sys_code": "cny", "env": "prd", "host": "cny-prd-apigw01", "severity": "critical", "status": "trigger", "dedup_key": "mrd:cny:maint", "title": "Planned GW maintenance"},
        {"event_id": "evt-4", "occurred_at": "2026-12-24T10:03:00Z", "api_type": "remote_mail", "tenant": "veritasmedia", "sys_code": "flc", "env": "stg", "host": "vrt-stg-nas01", "severity": "critical", "status": "trigger", "dedup_key": "vrt:flc:stg", "title": "Staging NAS test"},
        {"event_id": "evt-5", "occurred_at": "2026-12-24T10:04:00Z", "api_type": "datadog_webhook", "tenant": "terramart", "sys_code": "bsn", "env": "prd", "host": "bsn-prd-api01", "severity": "critical", "status": "resolve", "dedup_key": "tmr:bsn:pgw", "title": "Bison PGW recovered"},
        {"event_id": "evt-6", "occurred_at": "2026-12-24T10:05:00Z", "api_type": "zabbix_action", "tenant": "atlascargo", "sys_code": "flc", "env": "prd", "host": "flc-prd-wrk01", "severity": "warning", "status": "trigger", "dedup_key": "atc:flc:disk", "title": "Disk usage 82%"},
        {"event_id": "evt-7", "occurred_at": "2026-12-24T10:08:00Z", "api_type": "zabbix_action", "tenant": "atlascargo", "sys_code": "flc", "env": "prd", "host": "flc-prd-wrk01", "severity": "critical", "status": "trigger", "dedup_key": "atc:flc:disk", "title": "Disk usage 99% FULL!"},
    ]
    decisions = []
    for ev in demo_events:
        ingest_raw_event(conn, ev)
        decisions.extend(default_judge_engine.process_pending_raw_events(conn, maint))

    print("=== Mesa 4種 api_type ＆ 判定エンジン 動作確認結果 ===")
    for d in decisions:
        print(f"  ・raw_id={d['raw_id']} -> action={d['action']:22s} | incident={str(d.get('incident_id')):18s} | sev={str(d.get('severity'))} | auto_call={d.get('auto_call')}")

    print("\n--- Caldera 第2層 (core_db.incidents) 最終状態 ---")
    for row in conn.execute("SELECT incident_id, tenant, env, api_type, severity, occurrence_count, incident_status, auto_call FROM incidents").fetchall():
        print(f"  {row}")
    conn.close()


def check_catalog(cat_path: Path) -> list[str]:
    if not cat_path.exists():
        return [f"カタログファイルが見つかりません: {cat_path}"]
    data = json.loads(cat_path.read_text(encoding="utf-8"))
    issues = []
    types = {item.get("api_type") for item in data.get("supported_api_types", [])}
    if types != VALID_API_TYPES:
        issues.append(f"`supported_api_types` に4種すべて ({sorted(VALID_API_TYPES)}) が揃っていません（現在: {sorted(types)}）。")
    beh = data.get("core_engine_behaviors", {})
    if beh.get("auto_call_allowed_envs") != ["prd"] or beh.get("maintenance_match_raw_state") != "SUPPRESSED":
        issues.append("`core_engine_behaviors` の仕様記述を確認してください。")
    return issues


def check_guard(guard_path: Path) -> list[str]:
    if not guard_path.exists():
        return [f"検問モジュールが見つかりません: {guard_path}"]
    gmod = load_mod("student_canyon_guard", guard_path)
    issues = []

    secret = "guard-test-hmac-2026"
    tw_tok = "twilio-test-authtoken-999"
    body = b'{"api_type":"datadog_webhook","tenant":"terramart","sys_code":"bsn","title":"Test"}'
    good_sig = gmod.compute_terra_hmac_sha256(secret, body)

    cb_url = "https://cny-prd-apigw01.example.com/callbacks/twilio"
    cb_params = {"CallSid": "CA12345", "CallStatus": "completed", "IncidentId": "INC-0001"}
    good_tw_sig = gmod.compute_twilio_signature(tw_tok, cb_url, cb_params)

    # 1. Positive Ingest
    ok1, c1, _ = gmod.verify_canyon_ingest_request("203.0.113.10", {"User-Agent": "Datadog/1.0", "X-Terra-Signature": good_sig}, body, secret)
    if not ok1 or c1 != 200:
        issues.append("正規の送信元IP・User-Agent・X-Terra-Signature リクエストが拒否されました。")

    # 2. Untrusted IP on Ingest -> 403
    ok2, c2, _ = gmod.verify_canyon_ingest_request("192.0.2.99", {"User-Agent": "Datadog/1.0", "X-Terra-Signature": good_sig}, body, secret)
    if ok2 or c2 != 403:
        issues.append("非許可グローバルIP (`192.0.2.99`) からのリクエストが 403 で遮断されませんでした。")

    # 3. Bad User-Agent on Ingest -> 403
    ok3, c3, _ = gmod.verify_canyon_ingest_request("203.0.113.10", {"User-Agent": "curl/8.4.0", "X-Terra-Signature": good_sig}, body, secret)
    if ok3 or c3 != 403:
        issues.append("非許可 User-Agent (`curl/8.4.0`) が 403 で遮断されませんでした。")

    # 4. Bad HMAC on Ingest -> 401
    ok4, c4, _ = gmod.verify_canyon_ingest_request("203.0.113.10", {"User-Agent": "Datadog/1.0", "X-Terra-Signature": "deadbeef"}, body, secret)
    if ok4 or c4 != 401:
        issues.append("不正な `X-Terra-Signature` が 401 で遮断されませんでした。")

    # 5. Positive Twilio Callback
    ok5, c5, _ = gmod.verify_raven_twilio_callback("198.51.100.20", {"User-Agent": "TwilioProxy/1.1", "X-Twilio-Signature": good_tw_sig}, cb_url, cb_params, tw_tok)
    if not ok5 or c5 != 200 or not good_tw_sig:
        issues.append("正規の `TwilioProxy/` + `X-Twilio-Signature` コールバックが通過できませんでした。")

    # 6. Tampered Twilio param -> 401
    ok6, c6, _ = gmod.verify_raven_twilio_callback("198.51.100.20", {"User-Agent": "TwilioProxy/1.1", "X-Twilio-Signature": good_tw_sig}, cb_url, {**cb_params, "CallStatus": "failed"}, tw_tok)
    if ok6 or c6 != 401:
        issues.append("パラメータ改ざんされた Twilio コールバックが `X-Twilio-Signature` 検証(401)で遮断されませんでした。")

    # 7. Non-Twilio UA on Twilio endpoint -> 403
    ok7, c7, _ = gmod.verify_raven_twilio_callback("198.51.100.20", {"User-Agent": "Datadog/1.0", "X-Twilio-Signature": good_tw_sig}, cb_url, cb_params, tw_tok)
    if ok7 or c7 != 403:
        issues.append("Twilio コールバック受口で `TwilioProxy/` 以外の User-Agent が 403 遮断されませんでした。")

    return issues


def check_templates(routing_path: Path, require_terrastay: bool = False) -> list[str]:
    if not routing_path.exists():
        return [f"ルーティング定義が見つかりません: {routing_path}"]
    rdata = json.loads(routing_path.read_text(encoding="utf-8"))
    tenants = rdata.get("tenants", {})
    issues = []

    req_tenants = [("atlascargo", "redmine"), ("meridiantravel", "backlog")]
    if require_terrastay:
        req_tenants.append(("terrastay", "backlog"))

    base_dir = routing_path.resolve().parent.parent
    for t_name, expected_itsm in req_tenants:
        if t_name not in tenants:
            issues.append(f"`raven_tenant_routing.json` にテナント `{t_name}` が登録されていません。")
            continue
        t_cfg = tenants[t_name]
        if t_cfg.get("ticket_system") != expected_itsm:
            issues.append(f"[{t_name}] `ticket_system` は `\"{expected_itsm}\"` を指定してください。")
        rel_tf = t_cfg.get("template_file") or ""
        tf_path = Path(rel_tf) if Path(rel_tf).exists() else (base_dir / rel_tf)
        if not tf_path.exists():
            issues.append(f"[{t_name}] テンプレートファイルが見つかりません: {rel_tf}")
            continue

        tmpl = json.loads(tf_path.read_text(encoding="utf-8"))
        sample_ctx = {
            "incident_id": "INC-20261224-0077",
            "occurred_at": "2026-12-24T11:00:00Z",
            "tenant": t_name,
            "system": "falcon" if t_name != "terrastay" else "cheetah",
            "sys_code": t_cfg.get("tenant_code", "flc"),
            "env": "prd",
            "host": f"{t_cfg.get('tenant_code', 'app')}-prd-api01",
            "severity": "critical",
            "api_type": "datadog_webhook",
            "title": "Service health check failed",
            "message": "HTTP 503 returned from upstream worker.",
        }
        rendered = render_template_obj(tmpl["issue_payload_template"], sample_ctx)
        dumped = json.dumps(rendered, ensure_ascii=False)
        if UNRESOLVED_VAR_RE.search(dumped) or "TODO_" in dumped:
            issues.append(f"[{tf_path}] 展開後に未解決のプレースホルダーまたは `TODO_` が残っています: {dumped}")

        if expected_itsm == "redmine":
            if tmpl.get("priority_id_map", {}).get("critical") != 5 or not rendered.get("project_id") or not rendered.get("subject"):
                issues.append(f"[{tf_path}] Redmine テンプレートの必須項目 (`project_id`, `subject`, `priority_id_map.critical=5`) を確認してください。")
        else:
            if tmpl.get("priority_name_map", {}).get("critical") != "高" or not rendered.get("projectKey") or not rendered.get("summary"):
                issues.append(f"[{tf_path}] Backlog テンプレートの必須項目 (`projectKey`, `summary`, `priority_name_map.critical='高'`) を確認してください。")
            if t_name == "terrastay" and rendered.get("projectKey") != "TST_SRE":
                issues.append(f"[{tf_path}] TerraStay の Backlog `projectKey` は `\"TST_SRE\"` を指定してください。")

    return issues


def check_zenith_ingestor(zenith_path: Path) -> list[str]:
    if not zenith_path.exists():
        return [f"ファイルが見つかりません: {zenith_path}"]
    zmod = load_mod("student_zenith_ing", zenith_path)
    conn = sqlite3.connect(":memory:")
    slack_box: list[dict] = []

    mails = [
        "From: ops@example.com\nSubject: [障害報][REP-2026-041][terramart] 決済サービスの一部遅延発生\n\n現在調査中です。",
        "From: ops@example.com\nSubject: [続報][REP-2026-041][terramart] 決済サービスの一部遅延（原因特定）\n\n接続プール切り替えを実施中です。",
        "From: ops@example.com\nSubject: [復旧報][REP-2026-041][terramart] 決済サービス遅延の復旧完了\n\nすべて正常復旧しました。",
    ]
    issues = []
    try:
        for m in mails:
            zmod.ingest_incident_report_mail(m, conn, slack_box)
        rows = conn.execute("SELECT report_code, tenant, report_status, update_count FROM zenith_incident_reports").fetchall()
    except Exception as exc:
        conn.close()
        return [f"Zenith 障害報処理エラー: {exc}"]
    conn.close()

    if len(rows) != 1:
        issues.append(f"同一管理番号 (`REP-2026-041`) の3通で重複レコードが {len(rows)} 行作られています（Upsert で1行に集約してください）。")
    else:
        code, ten, st, ucnt = rows[0]
        if code != "REP-2026-041" or ten != "terramart" or st != "RESOLVED" or ucnt != 3:
            issues.append(f"復旧報受信後の DB レコード状態が不正です: {rows[0]} (期待: ('REP-2026-041', 'terramart', 'RESOLVED', 3))")
    if len(slack_box) != 3 or any(s.get("channel") != "#service-status-notice" for s in slack_box):
        issues.append(f"運用 Slack (`#service-status-notice`) への通知が3通揃っていません (count={len(slack_box)})。")
    return issues


def check_engine_and_regression(engine_path: Path, test_path: Path) -> list[str]:
    if not engine_path.exists() or not test_path.exists():
        return [f"ファイルが見つかりません: {engine_path}, {test_path}"]
    emod = load_mod("student_judge_engine", engine_path)
    issues = []

    # 1. Verify MESA-ENG-142 behavior directly on student's judge_engine
    conn = create_caldera_sqlite()
    base = {"api_type": "zabbix_action", "tenant": "atlascargo", "sys_code": "flc", "env": "prd", "host": "flc-prd-wrk01", "dedup_key": "k1", "title": "Disk"}
    ingest_raw_event(conn, {**base, "severity": "warning"})
    d1 = emod.process_pending_raw_events(conn)[0]
    conn.execute("UPDATE incidents SET notify_state = 'SENT' WHERE incident_id = ?", (d1["incident_id"],))
    conn.commit()

    ingest_raw_event(conn, {**base, "severity": "critical"})
    d2 = emod.process_pending_raw_events(conn)[0]
    if d2.get("action") != "ESCALATED_RETRIGGER" or d2.get("severity") != "critical" or not d2.get("auto_call"):
        issues.append(f"`warning -> critical` 悪化時に `ESCALATED_RETRIGGER` (auto_call=True) へ昇格していません: {d2}")

    ingest_raw_event(conn, {**base, "severity": "warning"})
    d3 = emod.process_pending_raw_events(conn)[0]
    row = conn.execute("SELECT severity, notify_state, occurrence_count FROM incidents WHERE incident_id = ?", (d1["incident_id"],)).fetchone()
    conn.close()
    if d3.get("action") != "DEDUP_SUPPRESSED" or row[0] != "critical" or row[2] != 3:
        issues.append(f"`critical` 昇格後に `warning` が届いた際の格下げ防止またはカウントが不正です: decision={d3}, row={row}")

    # 2. Run student's unittest suite
    engine_dir = str(engine_path.resolve().parent)
    if engine_dir not in sys.path:
        sys.path.insert(0, engine_dir)
    if "judge_engine" in sys.modules:
        sys.modules["judge_engine"] = emod

    loader = unittest.TestLoader()
    suite = loader.discover(start_dir=str(test_path.parent), pattern=test_path.name)
    if suite.countTestCases() < 2:
        issues.append(f"[{test_path}] 回帰テストメソッドを2件以上実装してください。")
    stream_buf = io.StringIO()
    res = unittest.TextTestRunner(stream=stream_buf).run(suite)
    if not res.wasSuccessful():
        issues.append(f"[{test_path}] `unittest` 自動回帰テストに失敗ケースがあります (failures={len(res.failures)}, errors={len(res.errors)})。")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 5 / Vol.1 Mesa Integrated Test Harness")
    parser.add_argument("--mode", choices=["smoke", "explore", "verify-catalog", "guard", "templates", "zenith", "engine"], required=True)
    parser.add_argument("--catalog", help="configs/mesa_feature_matrix.json")
    parser.add_argument("--guard-file", help="mesa_work/canyon_guard.py")
    parser.add_argument("--routing", help="configs/raven_tenant_routing.json")
    parser.add_argument("--zenith-file", help="mesa_work/zenith_report_ingestor.py")
    parser.add_argument("--engine-file", help="mesa_work/judge_engine.py")
    parser.add_argument("--test-file", help="mesa_work/test_judge_regression.py")
    args = parser.parse_args()

    if args.mode == "smoke":
        conn = create_caldera_sqlite()
        rid = ingest_raw_event(conn, {"api_type": "datadog_webhook", "tenant": "terramart", "sys_code": "bsn", "title": "Smoke"})
        assert rid == 1
        conn.close()
        print("✅ Mesa Platform Smoke Test Passed!")
        return

    if args.mode == "explore":
        run_explore_demo()
        return

    if args.mode == "verify-catalog":
        issues = check_catalog(Path(args.catalog))
    elif args.mode == "guard":
        issues = check_guard(Path(args.guard_file))
    elif args.mode == "templates":
        issues = check_templates(Path(args.routing), require_terrastay=False)
    elif args.mode == "zenith":
        issues = check_zenith_ingestor(Path(args.zenith_file))
    else:
        issues = check_engine_and_regression(Path(args.engine_file), Path(args.test_file))

    print(f"=== Mesa プラットフォーム検証 (mode={args.mode}) ===")
    if issues:
        print(f"\n❌ FAIL ({len(issues)} 件の不合格項目):")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)
    print("✅ PASS!")


if __name__ == "__main__":
    main()
