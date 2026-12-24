#!/usr/bin/env python3
"""第2・4コマ用：Orca カスタムメトリクスの収集間隔と Terraform Monitor 評価ウィンドウ・Multi Alert・Canyon Webhook 整合リンター"""
import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_custom_queries import validate_snowflake_conf

WINDOW_TO_MINUTES = {"last_1m": 1, "last_5m": 5, "last_10m": 10, "last_15m": 15, "last_30m": 30, "last_1h": 60, "last_2h": 120, "last_4h": 240}


def inspect_orca_tf(tf_dir: Path, conf_path: Path, require_stockout: bool = False) -> list[str]:
    issues, emitted_metrics, interval_sec = validate_snowflake_conf(conf_path, verbose=False)
    if issues:
        return [f"[snowflake_conf.yaml 側の不備] {i}" for i in issues]

    if not tf_dir.exists():
        return [f"Terraform ディレクトリが見つかりません: {tf_dir}"]

    combined = ""
    for p in sorted(tf_dir.glob("*.tf")):
        raw = p.read_text(encoding="utf-8")
        cleaned = "\n".join(l for l in raw.splitlines() if not l.lstrip().startswith("#"))
        if cleaned.count("{") != cleaned.count("}"):
            issues.append(f"[{p}] 波括弧 `{{` と `}}` の数が一致していません。")
        combined += "\n" + cleaned

    interval_min = max(1, interval_sec // 60)
    min_required_window_min = interval_min * 2

    req_monitors = ["orca_mart_freshness_delay", "orca_staging_queue_backlog"]
    if require_stockout:
        req_monitors.append("orca_warehouse_stockout")

    for m_name in req_monitors:
        m = re.search(rf'resource\s+"datadog_monitor"\s+"{m_name}"\s*\{{(.*?)\n\}}', combined, flags=re.DOTALL)
        if not m:
            issues.append(f"必須 Terraform Monitor `datadog_monitor.{m_name}` が定義されていません。")
            continue
        body = m.group(1)

        # Check evaluation window vs collection interval!
        wm = re.search(r"\((last_[0-9]+[mh])\):", body)
        if not wm:
            issues.append(f"[{m_name}] クエリに評価ウィンドウ (`last_30m` 等) が見つかりません。")
        else:
            win_tok = wm.group(1)
            win_min = WINDOW_TO_MINUTES.get(win_tok, 0)
            if win_min < min_required_window_min:
                issues.append(
                    f"[{m_name}] 評価ウィンドウ `{win_tok}` ({win_min}分) が収集間隔 ({interval_min}分) に対して短すぎるためデータポイント欠損を起こします！`last_30m` 以上を指定してください。"
                )

        # Check referenced metric actually exists in snowflake_conf.yaml custom_queries!
        mm = re.search(r":(terra\.orca\.[a-zA-Z0-9_.]+)\{", body)
        if not mm:
            issues.append(f"[{m_name}] クエリ内に `terra.orca.*` メトリクス参照が見つかりません。")
        elif mm.group(1) not in emitted_metrics:
            issues.append(f"[{m_name}] クエリが参照している `{mm.group(1)}` は `snowflake_conf.yaml` が生成するメトリクス一覧 {sorted(emitted_metrics)} に存在しません！")

        if "by {" not in body:
            issues.append(f"[{m_name}] `by {{...}}` による Multi Alert グループ化を指定してください。")
        if not re.search(r"require_full_window\s*=\s*false", body):
            issues.append(f"[{m_name}] 疎な DWH メトリクスを即座に評価できるよう `require_full_window = false` を設定してください。")
        if "@webhook-terra-canyon-${var.env}" not in body or "{{#is_alert}}" not in body:
            issues.append(f"[{m_name}] `{{#is_alert}}` 分岐と `@webhook-terra-canyon-${{var.env}}` 通知を設定してください。")
        for req_tag in ("tenant:terramart", "system:orca", "sys_code:orc", "env:${var.env}", "managed_by:terraform"):
            if req_tag not in body:
                issues.append(f"[{m_name}] 必須共通タグ `{req_tag}` が不足しています。")

    if require_stockout and "by {warehouse_code,category}" not in combined:
        issues.append("[orca_warehouse_stockout] `by {warehouse_code,category}` で倉庫×カテゴリ単位の Multi Alert にしてください。")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Inspect Orca DWH Custom Metric Terraform Monitors")
    parser.add_argument("--tf-dir", required=True, help="tf_work ディレクトリ")
    parser.add_argument("--conf", required=True, help="datadog_work/snowflake_conf.yaml")
    parser.add_argument("--require-stockout", action="store_true", help="第4コマの倉庫別欠品モニターも必須検査する")
    args = parser.parse_args()

    issues = inspect_orca_tf(Path(args.tf_dir), Path(args.conf), require_stockout=args.require_stockout)
    print(f"=== Orca DWH Terraform Monitor 整合性検査 ({args.tf_dir}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の修正ポイントがあります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ custom_queries 出力メトリクス名 ⇔ Terraform クエリ完全一致 OK")
    print("  ✅ 15分収集間隔に対する評価ウィンドウ (last_30m >= 2x interval) & require_full_window=false OK")
    print("  ✅ Multi Alert・Canyon/Mesa Webhook 連携・Terra 必須5共通タグ OK")
    print("\n✅ PASS!")


if __name__ == "__main__":
    main()
