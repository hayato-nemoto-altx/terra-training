#!/usr/bin/env python3
"""第1コマ用：Orca Airflow DAG (orca_daily_mart_etl) の3日間稼働シナリオに対する監視ルール検証シミュレータ"""
import argparse
import importlib.util
import json
from pathlib import Path


def load_dag_spec(dag_path: Path) -> dict:
    spec = importlib.util.spec_from_file_location("orca_dag_mod", str(dag_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.DAG_SPEC


def main():
    parser = argparse.ArgumentParser(description="Simulate Airflow Task States & Scheduler Stall for Orca ETL")
    parser.add_argument("--dag", required=True, help="05_playground/airflow/dags/orca_daily_mart_etl.py")
    parser.add_argument("--rule", required=True, help="configs/orca_airflow_alert_rule.json")
    args = parser.parse_args()

    dag_spec = load_dag_spec(Path(args.dag))
    rule = json.loads(Path(args.rule).read_text(encoding="utf-8"))
    tasks = dag_spec["tasks_ordered"]

    alert_states = set(rule.get("alert_on_task_states", []))
    sla_enabled = bool(rule.get("enable_sla_and_scheduler_heartbeat_alert", False))
    hb_gap_limit = int(rule.get("max_scheduler_heartbeat_gap_seconds", 600))
    sla_limit = int(rule.get("dag_sla_minutes", 180))

    # Day 1: extract_cheetah_orders experiences 2 transient timeouts (up_for_retry) then succeeds on try 3!
    day1_events = [
        {"task_id": tasks[0], "try_number": 1, "state": "up_for_retry"},
        {"task_id": tasks[0], "try_number": 2, "state": "up_for_retry"},
        {"task_id": tasks[0], "try_number": 3, "state": "success"},
        *[{"task_id": t, "try_number": 1, "state": "success"} for t in tasks[1:]],
    ]
    day1_alerts = [e for e in day1_events if e["state"] in alert_states]

    # Day 2: extract_bison_payments exhausts retries -> terminal `failed`, cascading `upstream_failed` to remaining 3 tasks!
    day2_events = [
        {"task_id": tasks[0], "try_number": 1, "state": "success"},
        {"task_id": tasks[1], "try_number": 1, "state": "up_for_retry"},
        {"task_id": tasks[1], "try_number": 2, "state": "up_for_retry"},
        {"task_id": tasks[1], "try_number": 3, "state": "failed"},
        *[{"task_id": t, "try_number": 0, "state": "upstream_failed"} for t in tasks[2:]],
    ]
    day2_alerts = [e for e in day2_events if e["state"] in alert_states]

    # Day 3: Airflow Scheduler daemon hangs! 0 task events emitted; scheduler heartbeat gap = 240s, DagRun delayed > 45m
    day3_detected = sla_enabled and (hb_gap_limit <= 120) and (sla_limit <= 45)

    print(f"=== Orca Airflow バッチ監視シミュレーション (DAG: {dag_spec['dag_id']}) ===")
    print(f"  ・Day 1 (一時瞬断➔3回目で自動回復) : 発報 {len(day1_alerts)} 件 (期待: 0件)")
    print(f"  ・Day 2 (決済抽出タスク確定失敗)   : 発報 {len(day2_alerts)} 件 {[a['task_id']+':'+a['state'] for a in day2_alerts]} (期待: 真因1件のみ)")
    print(f"  ・Day 3 (Schedulerハング停止)      : 検知={'YES (1件発報)' if day3_detected else 'NO (サイレント見逃し!)'}")

    issues = []
    if rule.get("target_env") != "prd":
        issues.append("`target_env` を `\"prd\"` に設定して非本番環境ノイズを分離してください。")
    if len(day1_alerts) > 0:
        issues.append(f"Day 1 でリトライ途中 (`up_for_retry`) による誤報が {len(day1_alerts)} 件発生しました。")
    if len(day2_alerts) != 1 or day2_alerts[0]["state"] != "failed":
        issues.append(f"Day 2 の発報が真因タスク1件 (`extract_bison_payments:failed`) に絞られていません（現在 {len(day2_alerts)} 件発報）。`upstream_failed` と `up_for_retry` を除外してください。")
    if not day3_detected:
        issues.append("Day 3 の Scheduler 停止（サイレント障害）を検知できませんでした（`enable_sla_and_scheduler_heartbeat_alert: true`, `max_scheduler_heartbeat_gap_seconds <= 120`, `dag_sla_minutes <= 45` を設定してください）。")

    tags = rule.get("tags", {})
    for req_k, req_v in (("tenant", "terramart"), ("system", "orca"), ("sys_code", "orc"), ("env", "prd")):
        if tags.get(req_k) != req_v:
            issues.append(f"`tags.{req_k}` は `\"{req_v}\"` を設定してください。")
    if not tags.get("managed_by"):
        issues.append("`tags.managed_by` を設定してください。")
    if "@webhook-terra-canyon-prd" not in str(rule.get("notify_target", "")):
        issues.append("`notify_target` に `@webhook-terra-canyon-prd` を含めて統合監視基盤 Mesa へ連携してください。")

    if issues:
        print(f"\n❌ FAIL ({len(issues)} 件の設計不備):")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("\n✅ PASS (リトライ誤報ゼロ・下流連鎖嵐ゼロ・スケジューラ停止検知すべて合格です！)")


if __name__ == "__main__":
    main()
