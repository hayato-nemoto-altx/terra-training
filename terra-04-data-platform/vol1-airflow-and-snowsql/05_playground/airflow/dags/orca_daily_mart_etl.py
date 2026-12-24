#!/usr/bin/env python3
"""TerraMart データマート基盤 Orca (sys_code: orc) 日次・準リアルタイム ETL パイプライン定義
依存関係:
  extract_cheetah_orders >> extract_bison_payments >> cleanse_via_otter >> load_snowflake_orca_mart >> verify_mart_row_count
"""
from datetime import datetime, timedelta

DAG_SPEC = {
    "dag_id": "orca_daily_mart_etl",
    "schedule_interval": "0 * * * *",
    "sla_minutes": 30,
    "default_args": {
        "owner": "terramart-data-sre",
        "retries": 2,
        "retry_delay_minutes": 3,
    },
    "tags": ["tenant:terramart", "system:orca", "sys_code:orc", "env:prd"],
    "tasks_ordered": [
        "extract_cheetah_orders",
        "extract_bison_payments",
        "cleanse_via_otter",
        "load_snowflake_orca_mart",
        "verify_mart_row_count",
    ],
}

# Airflow 環境が存在する場合は実際の DAG オブジェクトとしてもロード可能にする
try:
    from airflow import DAG
    from airflow.operators.empty import EmptyOperator

    with DAG(
        dag_id=DAG_SPEC["dag_id"],
        start_date=datetime(2026, 12, 1),
        schedule=DAG_SPEC["schedule_interval"],
        catchup=False,
        default_args={
            "owner": DAG_SPEC["default_args"]["owner"],
            "retries": DAG_SPEC["default_args"]["retries"],
            "retry_delay": timedelta(minutes=DAG_SPEC["default_args"]["retry_delay_minutes"]),
            "sla": timedelta(minutes=DAG_SPEC["sla_minutes"]),
        },
        tags=DAG_SPEC["tags"],
    ) as dag:
        prev = None
        for tid in DAG_SPEC["tasks_ordered"]:
            op = EmptyOperator(task_id=tid)
            if prev is not None:
                prev >> op
            prev = op
except ImportError:
    pass
