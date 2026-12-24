#!/usr/bin/env python3
"""Python 3 標準ライブラリのみで動作する、複数行リテラル `query: |` 対応 YAML パーサ ＆ 擬似 Snowflake DWH 実行エンジン"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import sqlite3

SIM_NOW_UTC = datetime(2026, 12, 24, 9, 0, 0, tzinfo=timezone.utc)


def fmt_ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _strip_comment(line: str) -> str:
    in_s, in_d = False, False
    for i, ch in enumerate(line):
        if ch == "'" and not in_d:
            in_s = not in_s
        elif ch == '"' and not in_s:
            in_d = not in_d
        elif ch == "#" and not in_s and not in_d:
            if i == 0 or line[i - 1].isspace():
                return line[:i].rstrip()
    return line.rstrip()


def _parse_scalar(val: str):
    val = val.strip()
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        return val[1:-1]
    low = val.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "~"):
        return None
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    if re.fullmatch(r"-?\d+\.\d+", val):
        return float(val)
    return val


def _split_kv(text: str) -> tuple[str, str | None]:
    in_s, in_d = False, False
    for i, ch in enumerate(text):
        if ch == "'" and not in_d:
            in_s = not in_s
        elif ch == '"' and not in_s:
            in_d = not in_d
        elif ch == ":" and not in_s and not in_d:
            if i + 1 == len(text) or text[i + 1].isspace():
                k = text[:i].strip().strip('"').strip("'")
                rest = text[i + 1:].strip()
                return k, (rest if rest != "" else None)
    raise ValueError(f"YAML キー・値区切り不正: {text}")


def parse_datadog_yaml(yaml_path: Path):
    """ブロックリテラル (`|` / `|-`) を完全サポートした純粋 Python YAML パーサ"""
    raw_lines = yaml_path.read_text(encoding="utf-8").splitlines()
    for lno, rl in enumerate(raw_lines, 1):
        if "\t" in rl:
            raise ValueError(f"[{yaml_path}:{lno}] YAML でタブ文字(Tab)は禁止です。半角スペースで揃えてください。")

    n_raw = len(raw_lines)

    def next_nonempty(i: int) -> int:
        while i < n_raw:
            s = _strip_comment(raw_lines[i]).strip()
            if s and s not in ("---", "..."):
                return i
            i += 1
        return n_raw

    def read_block_scalar(start_i: int, parent_indent: int) -> tuple[str, int]:
        collected = []
        block_indent = None
        i = start_i
        while i < n_raw:
            raw_l = raw_lines[i]
            if raw_l.strip() == "":
                if block_indent is not None:
                    collected.append("")
                i += 1
                continue
            cur_ind = len(raw_l) - len(raw_l.lstrip(" "))
            if cur_ind <= parent_indent:
                break
            if block_indent is None:
                block_indent = cur_ind
            collected.append(raw_l[block_indent:])
            i += 1
        return "\n".join(collected).strip() + "\n", i

    def parse_node(i: int):
        i = next_nonempty(i)
        if i >= n_raw:
            return None, i
        cleaned = _strip_comment(raw_lines[i])
        ind = len(cleaned) - len(cleaned.lstrip(" "))
        txt = cleaned.strip()
        if txt.startswith("- ") or txt == "-":
            return parse_seq(i, ind)
        return parse_map(i, ind)

    def parse_seq(i: int, seq_ind: int):
        arr = []
        while True:
            i = next_nonempty(i)
            if i >= n_raw:
                break
            cleaned = _strip_comment(raw_lines[i])
            ind = len(cleaned) - len(cleaned.lstrip(" "))
            txt = cleaned.strip()
            if ind < seq_ind or not (txt.startswith("- ") or txt == "-"):
                break
            if ind != seq_ind:
                raise ValueError(f"[{yaml_path}:{i+1}] リストのインデント({ind})が不正です（期待: {seq_ind}）。")

            after = txt[2:].strip() if txt.startswith("- ") else ""
            i += 1
            if not after:
                nxt = next_nonempty(i)
                if nxt < n_raw and (len(_strip_comment(raw_lines[nxt])) - len(_strip_comment(raw_lines[nxt]).lstrip(" "))) > seq_ind:
                    child, i = parse_node(nxt)
                    arr.append(child)
                else:
                    arr.append(None)
                continue

            is_kv = False
            try:
                k, v_rest = _split_kv(after)
                is_kv = True
            except ValueError:
                is_kv = False

            if is_kv:
                item = {}
                if v_rest in ("|", "|-", ">", ">-"):
                    b_txt, i = read_block_scalar(i, seq_ind)
                    item[k] = b_txt
                elif v_rest is not None:
                    item[k] = _parse_scalar(v_rest)
                else:
                    nxt = next_nonempty(i)
                    if nxt < n_raw and (len(_strip_comment(raw_lines[nxt])) - len(_strip_comment(raw_lines[nxt]).lstrip(" "))) > seq_ind:
                        child, i = parse_node(nxt)
                        item[k] = child
                    else:
                        item[k] = None

                nxt = next_nonempty(i)
                if nxt < n_raw:
                    nxt_c = _strip_comment(raw_lines[nxt])
                    nxt_ind = len(nxt_c) - len(nxt_c.lstrip(" "))
                    if nxt_ind > seq_ind and not nxt_c.strip().startswith("- "):
                        rest_map, i = parse_map(nxt, nxt_ind)
                        item.update(rest_map)
                arr.append(item)
            else:
                arr.append(_parse_scalar(after))
        return arr, i

    def parse_map(i: int, map_ind: int):
        mp = {}
        while True:
            i = next_nonempty(i)
            if i >= n_raw:
                break
            cleaned = _strip_comment(raw_lines[i])
            ind = len(cleaned) - len(cleaned.lstrip(" "))
            txt = cleaned.strip()
            if ind < map_ind or txt.startswith("- ") or txt == "-":
                break
            if ind != map_ind:
                raise ValueError(f"[{yaml_path}:{i+1}] マップのインデント({ind})が揃っていません（期待: {map_ind}）: {txt}")
            k, v_rest = _split_kv(txt)
            i += 1
            if v_rest in ("|", "|-", ">", ">-"):
                b_txt, i = read_block_scalar(i, map_ind)
                mp[k] = b_txt
            elif v_rest is not None:
                mp[k] = _parse_scalar(v_rest)
            else:
                nxt = next_nonempty(i)
                if nxt < n_raw and (len(_strip_comment(raw_lines[nxt])) - len(_strip_comment(raw_lines[nxt]).lstrip(" "))) > map_ind:
                    child, i = parse_node(nxt)
                    mp[k] = child
                else:
                    mp[k] = None
        return mp, i

    doc, _ = parse_node(0)
    return doc or {}


def create_orca_dwh_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")

    def sf_tsdiff_min(a: str | None, b: str | None) -> int | None:
        if not a or not b:
            return None
        t1 = datetime.strptime(a[:19].replace("T", " "), "%Y-%m-%d %H:%M:%S")
        t2 = datetime.strptime(b[:19].replace("T", " "), "%Y-%m-%d %H:%M:%S")
        return int((t2 - t1).total_seconds() // 60)

    conn.create_function("SF_TSDIFF_MIN", 2, sf_tsdiff_min)
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE marts__fact_orders (order_id TEXT PRIMARY KEY, total_amount REAL, loaded_at TEXT);
        CREATE TABLE marts__fact_payments (payment_id TEXT PRIMARY KEY, amount REAL, loaded_at TEXT);
        CREATE TABLE marts__dim_inventory (
            warehouse_code TEXT NOT NULL,
            category TEXT NOT NULL,
            sku_id TEXT NOT NULL,
            stock_qty INTEGER NOT NULL,
            loaded_at TEXT NOT NULL
        );
        CREATE TABLE staging__raw_order_ingest_queue (
            queue_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL,
            source_sys_code TEXT NOT NULL,
            ingest_status TEXT NOT NULL,
            enqueued_at TEXT NOT NULL
        );
    """)

    t_stale = fmt_ts(SIM_NOW_UTC - timedelta(minutes=195))
    t_pay = fmt_ts(SIM_NOW_UTC - timedelta(minutes=12))
    t_inv = fmt_ts(SIM_NOW_UTC - timedelta(minutes=14))

    for i in range(1, 6):
        cur.execute("INSERT INTO marts__fact_orders VALUES (?, ?, ?)", (f"ORD-10{i}", 4200.0, t_stale))
    for i in range(1, 7):
        cur.execute("INSERT INTO marts__fact_payments VALUES (?, ?, ?)", (f"PAY-20{i}", 4200.0, t_pay))

    # Realistic multi-warehouse SKU inventory:
    # - TYO-WH01 / beverages: 6 SKUs at 0 (CRITICAL >= 5!), 4 SKUs in stock
    # - OSA-WH01 / snacks:    3 SKUs at 0 (WARNING >= 3!),  5 SKUs in stock
    # - FUK-WH01 / daily:     0 SKUs at 0 (OK),             6 SKUs in stock
    inv_rows = []
    for i in range(10):
        inv_rows.append(("TYO-WH01", "beverages", f"SKU-BEV-{i:03d}", 0 if i < 6 else 40, t_inv))
    for i in range(8):
        inv_rows.append(("OSA-WH01", "snacks", f"SKU-SNK-{i:03d}", 0 if i < 3 else 25, t_inv))
    for i in range(6):
        inv_rows.append(("FUK-WH01", "daily", f"SKU-DLY-{i:03d}", 50, t_inv))
    cur.executemany("INSERT INTO marts__dim_inventory VALUES (?, ?, ?, ?, ?)", inv_rows)

    t_cht_old = fmt_ts(SIM_NOW_UTC - timedelta(minutes=185))
    t_bsn_rec = fmt_ts(SIM_NOW_UTC - timedelta(minutes=4))
    for i in range(48):
        cur.execute("INSERT INTO staging__raw_order_ingest_queue VALUES (?, ?, 'cht', 'PENDING', ?)", (f"Q-C-{i}", f"ORD-9{i}", t_cht_old))
    for i in range(3):
        cur.execute("INSERT INTO staging__raw_order_ingest_queue VALUES (?, ?, 'bsn', 'PENDING', ?)", (f"Q-B-{i}", f"ORD-8{i}", t_bsn_rec))

    conn.commit()
    return conn


def run_dwh_query(sql_query: str) -> tuple[list[str], list[tuple]]:
    clean = "\n".join(l for l in sql_query.splitlines() if not l.strip().startswith("--")).strip().rstrip(";")
    now_lit = f"'{fmt_ts(SIM_NOW_UTC)}'"
    q = re.sub(r"CURRENT_TIMESTAMP\s*\(\s*\)", now_lit, clean, flags=re.IGNORECASE)
    q = re.sub(r"TIMESTAMPDIFF\s*\(\s*MINUTE\s*,\s*([^,]+?)\s*,\s*([^)]+?)\s*\)", r"SF_TSDIFF_MIN(\1, \2)", q, flags=re.IGNORECASE)
    q = re.sub(r"\b[A-Za-z0-9_]+\.MARTS\.([A-Za-z0-9_]+)\b", lambda m: f"marts__{m.group(1).lower()}", q, flags=re.IGNORECASE)
    q = re.sub(r"\b[A-Za-z0-9_]+\.STAGING\.([A-Za-z0-9_]+)\b", lambda m: f"staging__{m.group(1).lower()}", q, flags=re.IGNORECASE)

    conn = create_orca_dwh_conn()
    try:
        cur = conn.execute(q)
        headers = [d[0].lower() for d in (cur.description or [])]
        rows = cur.fetchall()
        return headers, rows
    finally:
        conn.close()
