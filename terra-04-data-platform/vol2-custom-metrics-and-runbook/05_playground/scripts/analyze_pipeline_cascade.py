#!/usr/bin/env python3
"""第3コマ用：3層データパイプライン (Airflow -> Otter -> Snowflake Orca) 波及障害タイムライン集約＆切り分け検証ツール"""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Analyze Airflow -> Otter -> Snowflake Cascade Failure")
    parser.add_argument("--dump-dir", required=True, help="05_playground/incident_cascade")
    parser.add_argument("--verify-triage", help="triage_work/cascade_root_cause.json")
    args = parser.parse_args()

    d_dir = Path(args.dump_dir)
    sf_status = json.loads((d_dir / "snowflake_mart_status.json").read_text(encoding="utf-8"))
    otter_logs = [json.loads(l) for l in (d_dir / "otter_s3_output.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    afw_lines = [l.strip() for l in (d_dir / "airflow_scheduler_host.log").read_text(encoding="utf-8").splitlines() if l.strip()]

    print("=== データパイプライン 3層横断スナップショット診断 ===")
    print("\n[下流層: Snowflake ORC_PRD_DWH]")
    print(f"  ・Warehouse 状態           : {sf_status['warehouse_status']}")
    print(f"  ・06:00以降の COPY クエリ数: {sf_status['copy_queries_received_since_0600']} 件 (COPYエラー: {len(sf_status['information_schema_copy_errors_since_0600'])} 件)")
    for m in sf_status["marts_freshness"]:
        print(f"  ・{m['mart_table']:14s} : last_loaded={m['last_loaded_at_utc']} (delay={m['freshness_delay_minutes']}m -> {m['alert_state']})")

    print("\n[中流層: Otter (otr) S3 ログクレンジング出力]")
    for ol in otter_logs:
        print(f"  ・[{ol['timestamp']}] {ol['level']:5s} {ol['host']}: {ol['msg']}")

    print("\n[上流層: Airflow オーケストレータ (orc-prd-afw01)]")
    for al in afw_lines:
        print(f"  ・{al}")

    if not args.verify_triage:
        return

    t_path = Path(args.verify_triage)
    if not t_path.exists():
        raise SystemExit(f"❌ ファイルが見つかりません: {t_path}")
    tdata = json.loads(t_path.read_text(encoding="utf-8"))
    issues = []

    rc = tdata.get("root_cause_layer", {})
    if rc.get("host") != "orc-prd-afw01":
        issues.append("`root_cause_layer.host` が最上流ホスト `\"orc-prd-afw01\"` になっていません。")
    if rc.get("component") != "airflow-scheduler":
        issues.append("`root_cause_layer.component` は `\"airflow-scheduler\"` を特定してください。")
    if rc.get("error_code") != "ENOSPC":
        issues.append("`root_cause_layer.error_code` はディスク枯渇エラー `\"ENOSPC\"` を特定してください。")

    sym = tdata.get("symptom_layer", {})
    if set(sym.get("affected_tables", [])) != {"FACT_ORDERS", "FACT_PAYMENTS", "DIM_INVENTORY"}:
        issues.append("`symptom_layer.affected_tables` に影響を受けた全3マートテーブルを記載してください。")
    if sym.get("snowflake_copy_errors_since_0600") != 0:
        issues.append("`snowflake_copy_errors_since_0600` は `0`（Snowflake 自体は無実）であることを記録してください。")

    rec = tdata.get("recovery_actions", {})
    if not rec.get("immediate") or not rec.get("permanent"):
        issues.append("`recovery_actions` に暫定復旧 (`immediate`) と恒久対策 (`permanent`) の両方を記載してください。")

    if issues:
        print("\n❌ 切り分け結論エラー:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("\n✅ PASS: 波及障害の最上流真因（orc-prd-afw01 ENOSPC による Scheduler 停止）と復旧手順が正確に特定されました！")


if __name__ == "__main__":
    main()
