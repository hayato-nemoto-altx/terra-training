#!/usr/bin/env python3
"""ログ監視ルールJSONをイベントログ(.jsonl)に対して評価し、誤報(False Positive)と検知漏れ(Missed)を採点するツール"""
import argparse
import json
from pathlib import Path


def matches_rule(rule: dict, rec: dict) -> bool:
    if rule.get("tenant") and rule["tenant"] != "*" and rec.get("tenant") != rule["tenant"]:
        return False
    if rule.get("sys_code") and rule["sys_code"] != "*" and rec.get("sys_code") != rule["sys_code"]:
        return False
    target_env = rule.get("target_env", "*")
    if target_env and target_env != "*" and rec.get("env") != target_env:
        return False

    inc_levels = [lv.upper() for lv in rule.get("include_levels", [])]
    if inc_levels and str(rec.get("level", "")).upper() not in inc_levels:
        return False

    if rule.get("require_final_attempt", False) and not rec.get("is_final_attempt", False):
        return False

    err_code = rec.get("error_code") or ""
    inc_codes = rule.get("include_error_codes") or []
    if inc_codes and err_code not in inc_codes:
        return False

    exc_codes = rule.get("exclude_error_codes") or []
    if exc_codes and err_code in exc_codes:
        return False

    return True


def evaluate_monitor(rule_path: Path, log_path: Path, verbose: bool = True) -> tuple[int, int, int]:
    rule = json.loads(rule_path.read_text(encoding="utf-8"))
    records = [json.loads(l) for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]

    tp_list, fp_list, fn_list = [], [], []
    for rec in records:
        fired = matches_rule(rule, rec)
        is_truth = bool(rec.get("_is_true_incident", False))
        if fired and is_truth:
            tp_list.append(rec)
        elif fired and not is_truth:
            fp_list.append(rec)
        elif (not fired) and is_truth:
            fn_list.append(rec)

    if verbose:
        total_truth = len(tp_list) + len(fn_list)
        print(f"=== ログ監視ルール評価結果: {rule.get('monitor_name', rule_path.name)} ===")
        print(f"  ・総発報回数             : {len(tp_list) + len(fp_list)} 回")
        print(f"  ・真の障害検知 (TP)      : {len(tp_list)} / {total_truth} 件")
        print(f"  ・誤報・ノイズ発報 (FP)  : {len(fp_list)} 件")
        print(f"  ・検知漏れ・見逃し (FN)  : {len(fn_list)} 件")

        if fp_list:
            print("\n⚠️ 【誤報 (False Positives) の明細】:")
            for r in fp_list:
                print(f"  - env={r['env']} level={r['level']} final={r['is_final_attempt']} code={r['error_code']} | {r['message']}")
        if fn_list:
            print("\n🚨 【検知漏れ (Missed Incidents) の明細】:")
            for r in fn_list:
                print(f"  - env={r['env']} level={r['level']} final={r['is_final_attempt']} code={r['error_code']} | {r['message']}")

        if not fp_list and not fn_list and len(tp_list) > 0:
            print("\n✅ PASS (誤報ゼロ・検知漏れゼロの高精度ルールです！)")
        else:
            print("\n❌ FAIL (誤報または検知漏れが残っています。ルール条件を見直してください)")

    return len(tp_list), len(fp_list), len(fn_list)


def main():
    parser = argparse.ArgumentParser(description="ログ監視ルール評価シミュレータ")
    parser.add_argument("--rule", required=True, help="監視ルール .json パス")
    parser.add_argument("--log", required=True, help="評価対象ログ .jsonl パス")
    args = parser.parse_args()

    tp, fp, fn = evaluate_monitor(Path(args.rule), Path(args.log), verbose=True)
    if fp > 0 or fn > 0 or tp == 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
