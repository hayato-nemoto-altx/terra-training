#!/usr/bin/env python3
"""第3コマ用：Zabbix テンプレートJSONのトリガー条件式 (avg/min/max/last/nodata) と復旧ヒステリシスを時系列評価するツール"""
import argparse
import json
from pathlib import Path
import re


def eval_zbx_expr(expr: str, history: list[dict]) -> bool:
    """代表的な Zabbix 7.0 トリガー式 func(/tmpl/key[,Nm]) op threshold を評価する"""
    expr = expr.strip()
    if not expr:
        return False

    # nodata(/tmpl/agent.ping,3m) = 1 or 0
    m_nd = re.match(r"nodata\(/[^/]+/([^,)]+),\s*(\d+)m\)\s*=\s*([01])", expr)
    if m_nd:
        win = int(m_nd.group(2))
        target_flag = int(m_nd.group(3))
        if len(history) < win:
            return False
        recent = [h.get("agent_ping") for h in history[-win:]]
        is_nodata = 1 if all(v is None for v in recent) else 0
        return is_nodata == target_flag

    m_fn = re.match(r"(last|avg|min|max)\(/[^/]+/([a-zA-Z0-9_.\-]+(?:\[[^\]]*\])?)(?:,\s*(\d+)m)?\)\s*(>=|<=|>|<|=)\s*([0-9.]+)", expr)
    if not m_fn:
        raise ValueError(f"未対応または構文不正のトリガー式です: {expr}")

    fn_name, key, win_str, op, th_str = m_fn.groups()
    win = int(win_str) if win_str else 1
    th = float(th_str)

    field_map = {"system.cpu.util": "cpu_util", "vfs.fs.size[/,pused]": "disk_pused", "agent.ping": "agent_ping"}
    field = field_map.get(key, "cpu_util")

    vals = [float(h[field]) for h in history[-win:] if h.get(field) is not None]
    if not vals or (fn_name != "last" and len(vals) < win):
        return False

    if fn_name == "last":
        agg = vals[-1]
    elif fn_name == "avg":
        agg = sum(vals) / len(vals)
    elif fn_name == "min":
        agg = min(vals)
    else:
        agg = max(vals)

    if op == ">=":
        return agg >= th
    if op == "<=":
        return agg <= th
    if op == ">":
        return agg > th
    if op == "<":
        return agg < th
    return agg == th


def main():
    parser = argparse.ArgumentParser(description="Zabbix テンプレート トリガー時系列評価シミュレータ")
    parser.add_argument("--template", required=True, help="templates/tmpl_linux_terra_base.json")
    parser.add_argument("--metrics", required=True, help="時系列メトリクス .jsonl")
    args = parser.parse_args()

    tmpl = json.loads(Path(args.template).read_text(encoding="utf-8"))
    points = [json.loads(l) for l in Path(args.metrics).read_text(encoding="utf-8").splitlines() if l.strip()]
    triggers = tmpl.get("triggers", [])

    states = {t["name"]: "OK" for t in triggers}
    events = []
    early_spike_false_positives = 0
    sustained_cpu_detected = False
    nodata_detected = False

    history = []
    for pt in points:
        history.append(pt)
        minute = pt["minute"]
        for t in triggers:
            tname = t["name"]
            p_expr = t.get("problem_expression", "")
            r_expr = t.get("recovery_expression", "").strip()

            cur = states[tname]
            if cur == "OK":
                if eval_zbx_expr(p_expr, history):
                    states[tname] = "PROBLEM"
                    events.append((pt["timestamp"], "PROBLEM", t["severity"], tname))
                    if minute < 8 and "cpu" in p_expr:
                        early_spike_false_positives += 1
                    if 8 <= minute <= 16 and "cpu" in p_expr:
                        sustained_cpu_detected = True
                    if minute >= 19 and "nodata" in p_expr:
                        nodata_detected = True
            else:
                resolved = eval_zbx_expr(r_expr, history) if r_expr else (not eval_zbx_expr(p_expr, history))
                if resolved:
                    states[tname] = "OK"
                    events.append((pt["timestamp"], "RESOLVED", t["severity"], tname))

    print(f"=== Zabbix トリガー時系列シミュレーション: {tmpl.get('template_name')} ===")
    for ts, st, sev, nm in events:
        print(f"  [{ts}] {st:8s} ({sev:8s}) | {nm}")

    issues = []
    if early_spike_false_positives > 0:
        issues.append(f"前半の1分間単発スパイク時間帯に {early_spike_false_positives} 回の誤報が発生しました（`last()` ではなく `avg(...,5m)` を使用してください）。")
    if not sustained_cpu_detected:
        issues.append("中盤の継続CPU高負荷（06:08〜06:14）を検知できませんでした。")
    if not nodata_detected:
        issues.append("後半のエージェント途絶（06:19以降の通信断）を検知できませんでした（`nodata(/.../agent.ping,3m) = 1` を追加してください）。")
    for t in triggers:
        if not str(t.get("recovery_expression", "")).strip():
            issues.append(f"トリガー `{t['name']}` に `recovery_expression`（復旧条件式）が設定されていません。")

    if issues:
        print(f"\n❌ FAIL ({len(issues)} 件の改善ポイント):")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("\n✅ PASS (単発スパイク誤報0・継続高負荷＆ヒステリシス復旧・nodata通信断検知すべて合格です！)")


if __name__ == "__main__":
    main()
