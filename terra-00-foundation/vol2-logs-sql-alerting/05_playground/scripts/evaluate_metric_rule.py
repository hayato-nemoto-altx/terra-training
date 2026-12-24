#!/usr/bin/env python3
"""時系列メトリクス(.jsonl)に対してウィンドウ平均・Warning/Critical/Recovery遷移を検証するツール"""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="メトリクス段階閾値・スパイク耐性シミュレータ")
    parser.add_argument("--rule", required=True, help="メトリクス監視ルール .json パス")
    parser.add_argument("--metrics", required=True, help="時系列メトリクス .jsonl パス")
    args = parser.parse_args()

    rule = json.loads(Path(args.rule).read_text(encoding="utf-8"))
    points = [json.loads(l) for l in Path(args.metrics).read_text(encoding="utf-8").splitlines() if l.strip()]

    win = int(rule.get("window_minutes", 1))
    warn_th = float(rule["warning_threshold"])
    crit_th = float(rule["critical_threshold"])
    rec_th = float(rule["recovery_threshold"])

    state = "OK"
    transitions = []
    early_false_alarms = 0

    for i in range(len(points)):
        if i + 1 < win:
            continue
        window_vals = [float(points[j]["value"]) for j in range(i + 1 - win, i + 1)]
        avg_val = round(sum(window_vals) / win, 2)
        ts = points[i]["timestamp"]

        prev = state
        if state in ("OK", "WARNING") and avg_val >= crit_th:
            state = "CRITICAL"
        elif state == "OK" and avg_val >= warn_th:
            state = "WARNING"
        elif state == "CRITICAL" and avg_val <= rec_th:
            state = "OK"
        elif state == "WARNING" and avg_val < warn_th:
            state = "OK"

        if state != prev:
            transitions.append((ts, prev, state, avg_val))
            # Minutes 00..09 contain only 1-minute transient spikes
            if i < 10 and state in ("WARNING", "CRITICAL"):
                early_false_alarms += 1

    print(f"=== メトリクス閾値シミュレーション: {rule.get('rule_name')} ===")
    print(f"  設定: window={win}分平均 | Warning>={warn_th} | Critical>={crit_th} | Recovery<={rec_th}\n")
    for ts, prev, nxt, val in transitions:
        print(f"  [{ts}] {prev:8s} ➔ {nxt:8s} (直近{win}分平均 = {val}%)")

    issues = []
    if win < 3:
        issues.append(f"評価ウィンドウ (`window_minutes={win}`) が短すぎます（瞬間スパイク誤報を防ぐため 5分 推奨）。")
    if not (warn_th < crit_th):
        issues.append("`warning_threshold` は `critical_threshold` より小さい値にしてください。")
    if rec_th >= crit_th:
        issues.append("フラッピング防止のため `recovery_threshold` は `critical_threshold` より低い値（マージン付き）にしてください。")
    if early_false_alarms > 0:
        issues.append(f"前半の1分間単発スパイク時間帯（04:00〜04:09）に {early_false_alarms} 回の誤発報が発生しています！")
    if not any(nxt == "CRITICAL" for _, _, nxt, _ in transitions):
        issues.append("後半のCPU高負荷張り付き障害（04:10以降）で CRITICAL が一度も発報していません！")

    if issues:
        print("\n❌ FAIL:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("\n✅ PASS (単発スパイク誤報ゼロ・高負荷張り付き検知・復旧ヒステリシスすべて適切です！)")


if __name__ == "__main__":
    main()
