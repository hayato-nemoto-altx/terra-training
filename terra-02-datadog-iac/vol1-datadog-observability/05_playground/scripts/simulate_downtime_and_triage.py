#!/usr/bin/env python3
"""第6コマ用：Log Explorer ファセット切り分け ＆ Downtime 爆風半径（巻き添えミュート事故）検証シミュレータ"""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path


def parse_iso_utc(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def matches_downtime_scope(scope_tags: list[str], rec: dict) -> bool:
    rec_tags = {
        f"env:{rec.get('env')}",
        f"tenant:{rec.get('tenant')}",
        f"sys_code:{rec.get('sys_code')}",
        f"host:{rec.get('host')}",
    }
    return all(st in rec_tags for st in scope_tags)


def main():
    parser = argparse.ArgumentParser(description="Log Explorer Triage & Scoped Downtime Blast-Radius Simulator")
    parser.add_argument("--logs", required=True, help="explorer_incident_trace.jsonl")
    parser.add_argument("--triage-only", action="store_true", help="ホスト×エラーコード別の集計のみ表示する")
    parser.add_argument("--downtime", help="configs/scoped_downtime_bsn02.json")
    args = parser.parse_args()

    records = [json.loads(l) for l in Path(args.logs).read_text(encoding="utf-8").splitlines() if l.strip()]

    counts = Counter((r["host"], r["sys_code"], r["status"], r["error_code"]) for r in records)
    print("=== Log Explorer ファセット集計 (host × sys_code × status × error_code) ===")
    for (host, sc, st, code), cnt in sorted(counts.items()):
        marker = "🚨" if st == "error" else "🟢"
        print(f"  {marker} host={host:16s} | sys_code={sc} | status={st:5s} | error_code={code:18s} : {cnt:2d} 件")

    if args.triage_only:
        return

    if not args.downtime:
        raise SystemExit("❌ `--triage-only` または `--downtime <file.json>` を指定してください。")

    dt = json.loads(Path(args.downtime).read_text(encoding="utf-8"))
    scope = dt.get("scope", [])
    issues = []

    if not dt.get("end"):
        issues.append("`end`（終了時刻）が `null`（無期限）になっています！解除忘れによる監視死蔵を防ぐため必ず終了時刻を指定してください。")
    else:
        dur_hours = (parse_iso_utc(dt["end"]) - parse_iso_utc(dt["start"])).total_seconds() / 3600.0
        if not (0 < dur_hours <= 12):
            issues.append(f"Downtime 期間 ({dur_hours:.1f}時間) が不適切です（メンテ時間に合わせて 0〜12時間以内で設定してください）。")

    error_hosts = sorted({r["host"] for r in records if r["status"] == "error"})
    muted_error_hosts = sorted({r["host"] for r in records if r["status"] == "error" and matches_downtime_scope(scope, r)})

    print(f"\n--- Downtime スコープ影響シミュレーション (scope={scope}) ---")
    for h in error_hosts:
        state_str = "🔕 MUTED (通知静観)" if h in muted_error_hosts else "🔔 ACTIVE (通常発報維持)"
        print(f"  ・{h:16s} -> {state_str}")

    if "cht-prd-api01" in muted_error_hosts:
        issues.append("🚨 CRITICAL ACCIDENT: scope が広すぎるため、無関係な注文API `cht-prd-api01` の本番 DB_DEADLOCK 障害まで巻き添えで黙殺されました！")
    if "bsn-prd-api02" not in muted_error_hosts:
        issues.append("メンテナンス対象である `bsn-prd-api02` が Downtime スコープにマッチしていません。")
    if not all(prefix in " ".join(scope) for prefix in ("env:prd", "sys_code:bsn", "host:bsn-prd-api02")):
        issues.append("最小権限原則に従い `scope` には `env:prd`, `sys_code:bsn`, `host:bsn-prd-api02` の3条件すべてを指定してください。")

    tc = dt.get("triage_conclusion", {})
    if tc.get("isolated_faulty_host") != "bsn-prd-api02" or tc.get("unaffected_active_incident_host") != "cht-prd-api01":
        issues.append("`triage_conclusion` の切り分け結果 (`isolated_faulty_host` / `unaffected_active_incident_host`) を正しく記録してください。")

    if issues:
        print(f"\n❌ FAIL ({len(issues)} 件の設計リスク):")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("\n✅ PASS (対象号機 bsn-prd-api02 のみを精密静観し、他システムの本番障害発報を100%維持できています！)")


if __name__ == "__main__":
    main()
