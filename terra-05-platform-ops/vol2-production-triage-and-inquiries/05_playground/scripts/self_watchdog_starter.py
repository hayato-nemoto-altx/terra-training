#!/usr/bin/env python3
"""⚠️ 第1コマ改修用スターター：Web status しか見ておらず、しかも通知先が Mesa /ingest（循環依存！）になっています"""
import json
import os
import urllib.request


def evaluate_platform_health(metrics_snapshot: dict) -> list[str]:
    # ❌ engine_heartbeat_age_sec / caldera_replica_lag_sec / gale_dlq_messages / raven_failed_incidents が未検査！
    if metrics_snapshot.get("web_ui_status") != "ok":
        return ["Web UI down"]
    return []


def run_watchdog_check(metrics_snapshot: dict) -> dict:
    anomalies = evaluate_platform_health(metrics_snapshot)
    if not anomalies:
        return {"healthy": True, "anomalies": [], "notified": False}

    # ❌ 監視基盤自身が壊れているときに Mesa 自身の /ingest へ送ろうとする循環依存バグ！
    bad_url = os.environ.get("MESA_SELF_INGEST_URL", "http://localhost:18081/ingest")
    req = urllib.request.Request(bad_url, data=json.dumps({"anomalies": anomalies}).encode("utf-8"), method="POST")
    urllib.request.urlopen(req, timeout=3)
    return {"healthy": False, "anomalies": anomalies, "notified": True}
