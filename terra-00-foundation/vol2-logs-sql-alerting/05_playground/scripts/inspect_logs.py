#!/usr/bin/env python3
"""構造化JSONLログの全体統計（env / sys_code / level）と条件フィルタ抽出を行うツール"""
import argparse
from collections import Counter
import json
from pathlib import Path

LEVEL_ORDER = {"DEBUG": 0, "INFO": 1, "WARN": 2, "WARNING": 2, "ERROR": 3, "FATAL": 4, "CRITICAL": 4}


def main():
    parser = argparse.ArgumentParser(description="Terra JSONL ログ解剖・抽出ツール")
    parser.add_argument("--log", required=True, help="対象 .jsonl ファイルパス")
    parser.add_argument("--env", help="環境フィルタ（例: prd / stg / dev）")
    parser.add_argument("--sys-code", help="3文字システムコードフィルタ（例: cht / bsn / bvr / otr）")
    parser.add_argument("--min-level", default="DEBUG", help="最低ログレベル（INFO / WARN / ERROR / FATAL）")
    parser.add_argument("--show-records", action="store_true", help="条件に一致したレコード明細を表示")
    args = parser.parse_args()

    log_path = Path(args.log)
    if not log_path.exists():
        raise SystemExit(f"❌ ログファイルが見つかりません: {log_path}")

    min_rank = LEVEL_ORDER.get(args.min_level.upper(), 0)
    records = []
    for idx, line in enumerate(log_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        rec = json.loads(line)
        records.append(rec)

    env_cnt = Counter(r.get("env", "unknown") for r in records)
    sys_cnt = Counter(f"{r.get('sys_code', 'unk')}({r.get('system', '?')})" for r in records)
    lvl_cnt = Counter(r.get("level", "UNKNOWN") for r in records)

    print(f"=== ログ全体統計: {log_path} (総レコード数: {len(records)} 件) ===")
    print("  ・環境別 (env)       :", dict(env_cnt))
    print("  ・システム別         :", dict(sys_cnt))
    print("  ・ログレベル別       :", dict(lvl_cnt))

    filtered = []
    for r in records:
        if args.env and r.get("env") != args.env:
            continue
        if args.sys_code and r.get("sys_code") != args.sys_code:
            continue
        if LEVEL_ORDER.get(str(r.get("level", "")).upper(), 0) < min_rank:
            continue
        filtered.append(r)

    print(f"\n--- フィルタ一致件数: {len(filtered)} 件 (env={args.env or '*'}, sys_code={args.sys_code or '*'}, min_level={args.min_level}) ---")
    if args.show_records:
        for i, r in enumerate(filtered, 1):
            clean = {k: v for k, v in r.items() if not k.startswith("_")}
            print(f"  [{i}] {json.dumps(clean, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
