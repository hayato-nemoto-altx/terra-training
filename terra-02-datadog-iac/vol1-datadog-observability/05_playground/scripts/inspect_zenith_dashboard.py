#!/usr/bin/env python3
"""第7・8コマ用：Zenith (znt) 埋め込み用 Datadog Dashboard JSON の設計検査リンター"""
import argparse
import json
from pathlib import Path


def validate_dashboard_dict(data: dict) -> list[str]:
    issues = []
    if not data.get("title") or "Zenith" not in data.get("title", ""):
        issues.append("`title` に `Zenith` ポータル向けであることがわかる名称を設定してください。")
    if data.get("layout_type") not in ("ordered", "free"):
        issues.append("`layout_type` は `\"ordered\"` または `\"free\"` を指定してください。")

    tv_names = {tv.get("name") for tv in data.get("template_variables", [])}
    for req_tv in ("tenant", "env"):
        if req_tv not in tv_names:
            issues.append(f"`template_variables` に動的切り替え用の変数 `{req_tv}` を定義してください。")

    widgets = data.get("widgets", [])
    if len(widgets) < 3:
        issues.append(f"`widgets` に timeseries / query_value / event_stream の3ウィジェット以上を配置してください（現在: {len(widgets)}個）。")

    w_types = {w.get("definition", {}).get("type") for w in widgets}
    for req_wt in ("timeseries", "query_value", "event_stream"):
        if req_wt not in w_types:
            issues.append(f"必須ウィジェット種別 `{req_wt}` が含まれていません。")

    raw_dump = json.dumps(data, ensure_ascii=False)
    for req_ref in ("$tenant", "$env", "terra.mesa.unprocessed_events", "terra.robin.sync_latency_ms", "sys_code:rbn"):
        if req_ref not in raw_dump:
            issues.append(f"ダッシュボード定義内に `{req_ref}` の参照が含まれていません。")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Zenith Embedded Datadog Dashboard Validator")
    parser.add_argument("--dashboard", required=True, help="dashboards/zenith_terramart_status.json")
    args = parser.parse_args()

    p = Path(args.dashboard)
    if not p.exists():
        raise SystemExit(f"❌ ファイルが見つかりません: {p}")
    data = json.loads(p.read_text(encoding="utf-8"))
    issues = validate_dashboard_dict(data)

    print(f"=== Zenith 埋め込み用 Dashboard 設計検査 ({p}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の修正ポイントがあります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ テンプレート変数 ($tenant / $env) によるマルチテナント動的切替 OK")
    print("  ✅ Mesa 未処理キュー ＆ Robin レイテンシ カスタムメトリクス可視化 OK")
    print("  ✅ Robin (sys_code:rbn) Custom Events オーバーレイ＆ストリーム連携 OK")
    print("\n✅ PASS (Zenith ポータル埋め込み基準を満たす統合ダッシュボード定義です！)")


if __name__ == "__main__":
    main()
