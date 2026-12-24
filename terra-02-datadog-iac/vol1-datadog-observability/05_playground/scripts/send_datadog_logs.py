#!/usr/bin/env python3
"""第3コマ用：Datadog HTTP Log Intake API v2 へのログ送信スクリプト (--offline ローカルスプール対応)"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import urllib.request


def main():
    parser = argparse.ArgumentParser(description="Send sample logs to Datadog HTTP Log Intake v2 (or local offline spool)")
    parser.add_argument("--input", required=True, help="送信するログファイル (.txt または .jsonl)")
    parser.add_argument("--source", default="legacy-pgw", help="ddsource 値 (例: legacy-pgw)")
    parser.add_argument("--service", default="bison", help="service 値 (例: bison)")
    parser.add_argument("--tags", default="tenant:terramart,system:bison,sys_code:bsn,managed_by:script", help="カンマ区切り ddtags")
    parser.add_argument("--offline", action="store_true", help="外部送信せず tmp_out/dd_local_spool/logs_intake.jsonl へ記録する")
    args = parser.parse_args()

    in_path = Path(args.input)
    lines = [l.strip() for l in in_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    batch = []
    for line in lines:
        batch.append({
            "ddsource": args.source,
            "service": args.service,
            "ddtags": args.tags,
            "message": line,
        })

    spool_dir = Path("tmp_out/dd_local_spool")
    spool_dir.mkdir(parents=True, exist_ok=True)
    spool_file = spool_dir / "logs_intake.jsonl"
    with open(spool_file, "a", encoding="utf-8") as sf:
        for item in batch:
            sf.write(json.dumps({"ingested_at": datetime.now(timezone.utc).isoformat(), **item}, ensure_ascii=False) + "\n")

    site = os.environ.get("DD_SITE", "ap1.datadoghq.com").strip()
    api_key = os.environ.get("DD_API_KEY", "").strip()

    if args.offline or api_key.startswith("00000000"):
        print(f"✅ [OFFLINE SPOOL] {len(batch)} 件のログをローカルスプール ({spool_file}) に記録しました (source={args.source})。")
        return

    intake_url = f"https://http-intake.logs.{site}/api/v2/logs"
    req = urllib.request.Request(
        intake_url,
        data=json.dumps(batch).encode("utf-8"),
        headers={"Content-Type": "application/json", "DD-API-KEY": api_key},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        print(f"✅ Datadog Log Intake ({intake_url}) へ {len(batch)} 件送信完了 (HTTP {resp.status})！")


if __name__ == "__main__":
    main()
