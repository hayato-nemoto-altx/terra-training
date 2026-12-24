#!/usr/bin/env python3
"""第1・4コマ用：Datadog Snowflake custom_queries YAML の認証・省コスト間隔・低カーディナリティ・実SQL位置マッピング検証ツール"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _yaml_and_dwh_sim import parse_datadog_yaml, run_dwh_query

FORBIDDEN_HIGH_CARD_TAGS = {"order_id", "payment_id", "sku_id", "queue_id", "user_id", "customer_id", "session_id", "event_id"}
ALLOWED_METRIC_TYPES = {"gauge", "count", "rate", "monotonic_count"}


def validate_snowflake_conf(conf_path: Path, verbose: bool = True) -> tuple[list[str], set[str], int]:
    if not conf_path.exists():
        return [f"ファイルが見つかりません: {conf_path}"], set(), 0

    try:
        doc = parse_datadog_yaml(conf_path)
    except Exception as exc:
        return [f"[{conf_path}] YAML構文エラー: {exc}"], set(), 0

    issues = []
    emitted_metric_names: set[str] = set()
    instances = doc.get("instances") or []
    if not instances:
        return [f"[{conf_path}] `instances:` が定義されていません。"], set(), 0

    inst = instances[0]

    # 1. Security & Least-Privilege Warehouse / Role check
    if "password" in inst:
        issues.append("`password` によるパスワード認証が残っています！削除して `authenticator: \"SNOWFLAKE_JWT\"` と `private_key_path` を使用してください。")
    if inst.get("authenticator") != "SNOWFLAKE_JWT" or not inst.get("private_key_path"):
        issues.append("RSA キーペア認証 (`authenticator: \"SNOWFLAKE_JWT\"` および `private_key_path`) を設定してください。")
    if inst.get("role") == "ACCOUNTADMIN" or inst.get("role") != "ORCA_DATADOG_MON_ROLE":
        issues.append(f"`role` は最小権限の `\"ORCA_DATADOG_MON_ROLE\"` を指定してください（現在: {inst.get('role')!r}）。")
    if inst.get("warehouse") != "ORC_PRD_MON_WH":
        issues.append(f"`warehouse` は監視専用 XSMALL の `\"ORC_PRD_MON_WH\"` を指定してください（現在: {inst.get('warehouse')!r}）。")

    # 2. Cost protection: min_collection_interval >= 300 (900 recommended)
    interval = int(inst.get("min_collection_interval", 15))
    if interval < 300:
        issues.append(
            f"`min_collection_interval: {interval}` 秒は短すぎます！60秒AUTO_SUSPENDのウェアハウスをスリープさせるため `900`（15分、最低300以上）に設定してください。"
        )

    # 3. Terra mandatory 5 tags
    tags = set(inst.get("tags") or [])
    for req_t in ("tenant:terramart", "system:orca", "sys_code:orc", "env:prd"):
        if req_t not in tags:
            issues.append(f"`tags` に必須共通タグ `{req_t}` が含まれていません。")
    if not any(t.startswith("managed_by:") for t in tags):
        issues.append("`tags` に `managed_by:...` タグを含めてください。")

    # 4. Execute each custom_query against mock Snowflake DWH and validate positional column mapping!
    cqs = inst.get("custom_queries") or []
    if len(cqs) < 2:
        issues.append("`custom_queries` に鮮度監視とステージング滞留監視の2つ以上のクエリを定義してください。")

    preview_lines = []
    for idx, cq in enumerate(cqs, 1):
        prefix = str(cq.get("metric_prefix") or "").strip()
        sql_q = str(cq.get("query") or "").strip()
        cols = cq.get("columns") or []
        if not prefix or not sql_q or not cols:
            issues.append(f"[custom_queries #{idx}] `metric_prefix`, `query`, `columns` はすべて必須です。")
            continue

        # Check forbidden high-cardinality tags
        for c_def in cols:
            cname = str(c_def.get("name", ""))
            ctype = str(c_def.get("type", ""))
            if ctype == "tag" and cname.lower() in FORBIDDEN_HIGH_CARD_TAGS:
                issues.append(f"[custom_queries #{idx}] 高カーディナリティ列 `{cname}` が `type: tag` に指定されておりカスタムメトリクス爆発を起こします！")

        try:
            headers, rows = run_dwh_query(sql_q)
        except Exception as exc:
            issues.append(f"[custom_queries #{idx}] SQL実行エラー: {exc}")
            continue

        if len(headers) != len(cols):
            issues.append(f"[custom_queries #{idx}] SQL返却カラム数 ({len(headers)}: {headers}) と `columns` 定義数 ({len(cols)}) が一致していません！")
            continue

        for r in rows:
            row_tags = []
            row_metrics = []
            for pos, (val, c_def) in enumerate(zip(r, cols)):
                cname = c_def["name"]
                ctype = c_def["type"]
                if ctype == "tag":
                    if isinstance(val, (int, float)):
                        issues.append(
                            f"[custom_queries #{idx}] {pos+1}列目 (`{headers[pos]}`={val!r}) は数値ですが `columns` 側で `type: tag` (`{cname}`) になっています（列の順番ズレを確認してください）！"
                        )
                    row_tags.append(f"{cname}:{val}")
                elif ctype in ALLOWED_METRIC_TYPES:
                    if val is None or isinstance(val, str):
                        issues.append(
                            f"[custom_queries #{idx}] {pos+1}列目 (`{headers[pos]}`={val!r}) が数値ではないため `{ctype}` メトリクス `{prefix}.{cname}` に変換できません！"
                        )
                    else:
                        full_m = f"{prefix}.{cname}"
                        emitted_metric_names.add(full_m)
                        row_metrics.append((full_m, float(val)))
                else:
                    issues.append(f"[custom_queries #{idx}] 未対応の column type `{ctype}` です。")

            for m_name, m_val in row_metrics:
                preview_lines.append(f"  📊 {m_name:44s} = {m_val:7.1f} | tags={row_tags}")

    if verbose:
        print(f"=== Datadog Snowflake custom_queries 検証 ({conf_path}) ===")
        if preview_lines and not issues:
            print("  [変換された Datadog カスタムメトリクス プレビュー]")
            for pl in preview_lines:
                print(pl)
        if issues:
            print(f"\n❌ FAIL ({len(issues)} 件の修正ポイント):")
            for iss in sorted(set(issues)):
                print(f"  ・{iss}")
        else:
            print("\n✅ PASS: custom_queries のセキュリティ・省コスト間隔・低カーディナリティ・SQL列型マッピングすべて合格です！")

    return sorted(set(issues)), emitted_metric_names, interval


def main():
    parser = argparse.ArgumentParser(description="Validate Datadog Snowflake custom_queries YAML & SQL Mapping")
    parser.add_argument("--conf", help="datadog_work/snowflake_conf.yaml")
    parser.add_argument("--self-test", action="store_true", help="エンジンのセルフテスト")
    args = parser.parse_args()

    if args.self_test:
        h, r = run_dwh_query("SELECT warehouse_code, COUNT(*) AS cnt FROM ORC_PRD_DWH.MARTS.DIM_INVENTORY GROUP BY warehouse_code")
        assert len(r) == 3 and len(h) == 2
        print("✅ Custom Queries Validator & Mock Snowflake Engine Ready!")
        return

    if not args.conf:
        raise SystemExit("❌ `--conf <yaml_path>` を指定してください。")

    issues, _, _ = validate_snowflake_conf(Path(args.conf), verbose=True)
    if issues:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
