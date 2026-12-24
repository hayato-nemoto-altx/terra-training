#!/usr/bin/env python3
"""第7コマ用：Robin (rbn) から Datadog Custom Events (/api/v1/events) ＆ Custom Metrics (/api/v2/series) を送信するスクリプト"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
import urllib.request


def main():
    parser = argparse.ArgumentParser(description="Send Robin Custom Events & Metrics for Zenith Dashboard")
    parser.add_argument("--tenant", default="terramart", help="対象テナント (例: terramart)")
    parser.add_argument("--env", default="prd", help="環境コード (prd / stg / dev)")
    parser.add_argument("--unprocessed-count", type=int, default=3, help="Mesa 未処理イベント件数メトリクス値")
    parser.add_argument("--sync-latency-ms", type=float, default=128.5, help="Robin 同期レイテンシ(ms)")
    parser.add_argument("--offline", action="store_true", help="外部送信せずローカルスプールへ記録する")
    args = parser.parse_args()

    now_ts = int(time.time())
    common_tags = [
        f"tenant:{args.tenant}",
        "system:robin",
        "sys_code:rbn",
        f"env:{args.env}",
        "managed_by:robin_cron",
    ]

    event_payload = {
        "title": f"[Robin] Mesa 定期ステータス連携完了 (tenant:{args.tenant}, env:{args.env})",
        "text": f"Mesa unprocessed queue={args.unprocessed_count}, Robin sync latency={args.sync_latency_ms}ms -> Zenith portal updated.",
        "alert_type": "info",
        "source_type_name": "my_apps",
        "tags": common_tags,
    }

    series_payload = {
        "series": [
            {
                "metric": "terra.mesa.unprocessed_events",
                "type": 3,  # gauge
                "points": [{"timestamp": now_ts, "value": float(args.unprocessed_count)}],
                "tags": [f"tenant:{args.tenant}", "system:mesa", "sys_code:msa", f"env:{args.env}"],
            },
            {
                "metric": "terra.robin.sync_latency_ms",
                "type": 3,  # gauge
                "points": [{"timestamp": now_ts, "value": float(args.sync_latency_ms)}],
                "tags": common_tags,
            },
        ]
    }

    spool_dir = Path("tmp_out/dd_local_spool")
    spool_dir.mkdir(parents=True, exist_ok=True)
    spool_file = spool_dir / "robin_events_and_metrics.jsonl"
    with open(spool_file, "a", encoding="utf-8") as sf:
        sf.write(json.dumps({"sent_at": datetime.now(timezone.utc).isoformat(), "event": event_payload, "metrics": series_payload}, ensure_ascii=False) + "\n")

    site = os.environ.get("DD_SITE", "ap1.datadoghq.com").strip()
    api_key = os.environ.get("DD_API_KEY", "").strip()

    if args.offline or api_key.startswith("00000000"):
        print(f"✅ [OFFLINE SPOOL] Robin Custom Event ＆ Custom Metrics 2種をローカルスプール ({spool_file}) に記録しました！")
        return

    for endpoint, body in (
        (f"https://api.{site}/api/v1/events", event_payload),
        (f"https://api.{site}/api/v2/series", series_payload),
    ):
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "DD-API-KEY": api_key},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            print(f"✅ Sent to {endpoint} -> HTTP {resp.status}")


if __name__ == "__main__":
    main()
