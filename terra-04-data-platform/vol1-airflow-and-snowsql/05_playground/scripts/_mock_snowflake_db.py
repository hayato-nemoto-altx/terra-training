#!/usr/bin/env python3
"""内蔵 SQLite 上で Snowflake (ORC_PRD_DWH.MARTS / STAGING / INFORMATION_SCHEMA / ACCOUNT_USAGE) を再現する擬似DWHエンジン
SnowSQL の `&変数` 置換、`TABLE(db.INFORMATION_SCHEMA.COPY_HISTORY(...))`、`TIMESTAMPDIFF(MINUTE, a, b)`、`DATEADD` に対応。
"""
from datetime import datetime, timedelta, timezone
import re
import sqlite3

# Fixed simulated "CURRENT_TIMESTAMP()" so freshness & backlog numbers are deterministic and crystal clear!
SIM_NOW_UTC = datetime(2026, 12, 24, 9, 0, 0, tzinfo=timezone.utc)


def fmt_ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def build_mock_snowflake_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")

    def sf_timestampdiff_min(start_ts: str | None, end_ts: str | None) -> int | None:
        if not start_ts or not end_ts:
            return None
        t1 = datetime.strptime(start_ts[:19].replace("T", " "), "%Y-%m-%d %H:%M:%S")
        t2 = datetime.strptime(end_ts[:19].replace("T", " "), "%Y-%m-%d %H:%M:%S")
        return int((t2 - t1).total_seconds() // 60)

    conn.create_function("SF_TSDIFF_MIN", 2, sf_timestampdiff_min)

    cur = conn.cursor()
    # MARTS tables
    cur.executescript(f"""
        CREATE TABLE marts__fact_orders (
            order_id TEXT PRIMARY KEY,
            total_amount REAL,
            loaded_at TEXT NOT NULL
        );
        CREATE TABLE marts__fact_payments (
            payment_id TEXT PRIMARY KEY,
            amount REAL,
            loaded_at TEXT NOT NULL
        );
        CREATE TABLE marts__dim_inventory (
            warehouse_code TEXT,
            sku_id TEXT,
            stock_qty INTEGER,
            loaded_at TEXT NOT NULL
        );
        CREATE TABLE staging__raw_order_ingest_queue (
            queue_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL,
            source_sys_code TEXT NOT NULL,
            ingest_status TEXT NOT NULL,
            enqueued_at TEXT NOT NULL
        );
        CREATE TABLE info_schema__copy_history (
            table_catalog_name TEXT,
            table_schema_name TEXT,
            table_name TEXT,
            file_name TEXT,
            status TEXT,
            row_count INTEGER,
            row_parsed INTEGER,
            error_count INTEGER,
            first_error_message TEXT,
            last_load_time TEXT
        );
        CREATE TABLE account_usage__copy_history (
            table_catalog_name TEXT,
            table_schema_name TEXT,
            table_name TEXT,
            file_name TEXT,
            status TEXT,
            row_count INTEGER,
            row_parsed INTEGER,
            error_count INTEGER,
            first_error_message TEXT,
            last_load_time TEXT
        );
    """)

    # Populate MARTS:
    # - FACT_ORDERS stopped updating 195 minutes ago due to corrupt parquet load error!
    # - FACT_PAYMENTS updated 12 minutes ago (healthy)
    # - DIM_INVENTORY updated 14 minutes ago (healthy)
    t_orders_stale = fmt_ts(SIM_NOW_UTC - timedelta(minutes=195))
    t_pay_fresh = fmt_ts(SIM_NOW_UTC - timedelta(minutes=12))
    t_inv_fresh = fmt_ts(SIM_NOW_UTC - timedelta(minutes=14))

    for i in range(1, 6):
        cur.execute("INSERT INTO marts__fact_orders VALUES (?, ?, ?)", (f"ORD-100{i}", 4800.0 + i * 100, t_orders_stale))
    for i in range(1, 7):
        cur.execute("INSERT INTO marts__fact_payments VALUES (?, ?, ?)", (f"PAY-200{i}", 5000.0, t_pay_fresh))
    for i in range(1, 5):
        cur.execute("INSERT INTO marts__dim_inventory VALUES (?, ?, ?, ?)", ("TYO-WH01", f"SKU-0{i}", 45, t_inv_fresh))

    # Populate STAGING queue: cht has 48 pending rows (oldest 185 min ago), bsn has 3 pending rows (oldest 4 min ago)
    t_cht_old = fmt_ts(SIM_NOW_UTC - timedelta(minutes=185))
    t_cht_recent = fmt_ts(SIM_NOW_UTC - timedelta(minutes=25))
    t_bsn_recent = fmt_ts(SIM_NOW_UTC - timedelta(minutes=4))
    for i in range(48):
        ts = t_cht_old if i == 0 else t_cht_recent
        cur.execute("INSERT INTO staging__raw_order_ingest_queue VALUES (?, ?, 'cht', 'PENDING', ?)", (f"Q-CHT-{i:03d}", f"ORD-9{i:04d}", ts))
    for i in range(3):
        cur.execute("INSERT INTO staging__raw_order_ingest_queue VALUES (?, ?, 'bsn', 'PENDING', ?)", (f"Q-BSN-{i:03d}", f"ORD-8{i:04d}", t_bsn_recent))
    cur.execute("INSERT INTO staging__raw_order_ingest_queue VALUES ('Q-DONE-001', 'ORD-70001', 'cht', 'LOADED', ?)", (t_orders_stale,))

    # Populate realtime INFORMATION_SCHEMA.COPY_HISTORY (contains the recent 15-min-ago load failures!)
    # whereas SNOWFLAKE.ACCOUNT_USAGE.COPY_HISTORY only has older (>3h ago) successful rows due to metadata latency!
    t_15m_ago = fmt_ts(SIM_NOW_UTC - timedelta(minutes=15))
    t_20m_ago = fmt_ts(SIM_NOW_UTC - timedelta(minutes=20))
    t_4h_ago = fmt_ts(SIM_NOW_UTC - timedelta(hours=4))

    rows_info = [
        ("ORC_PRD_DWH", "MARTS", "FACT_ORDERS", "s3://tmr-prd-otter-clean/orders/2026-12-24/part_01_ok.parquet", "LOADED", 1250, 1250, 0, None, t_4h_ago),
        ("ORC_PRD_DWH", "MARTS", "FACT_ORDERS", "s3://tmr-prd-otter-clean/orders/2026-12-24/part_04_partial.parquet", "PARTIALLY_LOADED", 897, 900, 3, "Timestamp 'INVALID_TS' is not recognized", t_20m_ago),
        ("ORC_PRD_DWH", "MARTS", "FACT_ORDERS", "s3://tmr-prd-otter-clean/orders/2026-12-24/part_03_corrupt.parquet", "LOAD_FAILED", 0, 142, 142, "Numeric value 'N/A' is not recognized in column TOTAL_AMOUNT", t_15m_ago),
    ]
    cur.executemany("INSERT INTO info_schema__copy_history VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows_info)
    # ACCOUNT_USAGE lags by ~2-3 hours so only has the 4h-ago LOADED row!
    cur.execute("INSERT INTO account_usage__copy_history VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows_info[0])

    conn.commit()
    return conn


def substitute_snowsql_vars(sql_text: str, defines: dict[str, str]) -> str:
    out = sql_text
    # Sort longest variable names first to avoid partial prefix replacement
    for k in sorted(defines.keys(), key=len, reverse=True):
        out = out.replace(f"&{k}", str(defines[k]))
    unresolved = re.findall(r"&([A-Za-z_][A-Za-z0-9_]*)", out)
    if unresolved:
        raise ValueError(f"未定義の SnowSQL 置換変数があります: {['&'+u for u in sorted(set(unresolved))]} (`-D 変数名=値` を指定してください)")
    return out


def translate_snowflake_to_sqlite(stmt: str) -> str | None:
    """Snowflake 固有の DDL や関数呼び出しを内蔵 SQLite クエリへ変換する（DDL は構文検査のうえスキップ通知）"""
    s = stmt.strip()
    if not s:
        return None
    upper = s.upper()
    if upper.startswith(("USE ", "CREATE RESOURCE MONITOR", "CREATE WAREHOUSE", "CREATE ROLE", "GRANT ", "CREATE USER", "ALTER USER")):
        return "__DDL_STATEMENT__"

    now_lit = f"'{fmt_ts(SIM_NOW_UTC)}'"
    out = re.sub(r"CURRENT_TIMESTAMP\s*\(\s*\)", now_lit, s, flags=re.IGNORECASE)

    # TABLE(<DB>.INFORMATION_SCHEMA.COPY_HISTORY(...)) -> info_schema__copy_history
    out = re.sub(
        r"TABLE\s*\(\s*[A-Za-z0-9_]+\.INFORMATION_SCHEMA\.COPY_HISTORY\s*\((?:[^()]+|\((?:[^()]+|\([^()]*\))*\))*\)\s*\)",
        "info_schema__copy_history",
        out,
        flags=re.IGNORECASE | re.DOTALL,
    )
    out = re.sub(r"SNOWFLAKE\.ACCOUNT_USAGE\.COPY_HISTORY", "account_usage__copy_history", out, flags=re.IGNORECASE)

    # TIMESTAMPDIFF(MINUTE, exprA, exprB) -> SF_TSDIFF_MIN(exprA, exprB)
    out = re.sub(
        r"TIMESTAMPDIFF\s*\(\s*MINUTE\s*,\s*([^,]+?)\s*,\s*([^)]+?)\s*\)",
        r"SF_TSDIFF_MIN(\1, \2)",
        out,
        flags=re.IGNORECASE,
    )

    # <DB>.MARTS.<TBL> and <DB>.STAGING.<TBL>
    out = re.sub(r"\b[A-Za-z0-9_]+\.MARTS\.([A-Za-z0-9_]+)\b", lambda m: f"marts__{m.group(1).lower()}", out, flags=re.IGNORECASE)
    out = re.sub(r"\b[A-Za-z0-9_]+\.STAGING\.([A-Za-z0-9_]+)\b", lambda m: f"staging__{m.group(1).lower()}", out, flags=re.IGNORECASE)
    return out


def execute_snowsql_statements(raw_sql: str, defines: dict[str, str]) -> list[tuple[list[str], list[tuple]]]:
    clean_lines = [l for l in raw_sql.splitlines() if not l.strip().startswith("--")]
    substituted = substitute_snowsql_vars("\n".join(clean_lines), defines)
    raw_stmts = [st.strip() for st in substituted.split(";") if st.strip()]

    conn = build_mock_snowflake_conn()
    results = []
    try:
        for st in raw_stmts:
            translated = translate_snowflake_to_sqlite(st)
            if translated is None:
                continue
            if translated == "__DDL_STATEMENT__":
                verb = " ".join(st.split()[:3]).upper()
                results.append((["status"], [(f"Statement executed successfully ({verb} ...).",)]))
                continue
            cur = conn.execute(translated)
            headers = [d[0].upper() for d in (cur.description or [])]
            rows = cur.fetchall()
            results.append((headers, rows))
    finally:
        conn.close()
    return results
