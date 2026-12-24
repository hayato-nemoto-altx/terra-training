#!/usr/bin/env python3
"""Course 3 / Vol.3 総仕上げ演習（第6コマ）用：GCP 基礎・GKE・Public APIモジュール・Strata Dev/Prd 環境再現・実動テスト一括チェッカー"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_gcp_strata_hcl import (
    check_compute_sql,
    check_gke_and_k8s,
    check_public_api_module,
    check_strata_env,
    load_tf_dir,
)
from simulate_gcp_public_api import run_public_api_simulation


def check_report(rep_path: Path) -> list[str]:
    if not rep_path.exists():
        return [f"レポートが見つかりません: {rep_path}"]
    txt = rep_path.read_text(encoding="utf-8")
    issues = []
    if "TODO:" in txt or "TODO：" in txt:
        issues.append(f"[{rep_path}] 未記入の `TODO:` が残っています。")
    for sec in ("## 1.", "## 2.", "## 3."):
        if sec not in txt:
            issues.append(f"[{rep_path}] 必須セクション `{sec}` が不足しています。")
    for kw in ("ZONAL", "REGIONAL", "secretKeyRef"):
        if kw not in txt:
            issues.append(f"[{rep_path}] 環境差分・セキュリティの重要キーワード `{kw}` についての説明を含めてください。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 3 / Vol.3 Capstone Submission Self-Checker")
    parser.add_argument("--base-dir", required=True)
    parser.add_argument("--k8s-manifest", required=True)
    parser.add_argument("--module-dir", required=True)
    parser.add_argument("--dev-dir", required=True)
    parser.add_argument("--prd-dir", required=True)
    parser.add_argument("--function-file", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()

    all_issues = []

    _, base_c, b_err = load_tf_dir(Path(args.base_dir))
    all_issues.extend(b_err or (check_compute_sql(base_c) + check_gke_and_k8s(base_c, Path(args.k8s_manifest))))

    mod_p = Path(args.module_dir)
    _, mod_c, m_err = load_tf_dir(mod_p)
    all_issues.extend(m_err or check_public_api_module(mod_p, mod_c))

    dev_p = Path(args.dev_dir)
    _, dev_c, d_err = load_tf_dir(dev_p)
    all_issues.extend(d_err or check_strata_env(dev_p, dev_c, "dev"))

    prd_p = Path(args.prd_dir)
    _, prd_c, p_err = load_tf_dir(prd_p)
    all_issues.extend(p_err or check_strata_env(prd_p, prd_c, "prd"))

    # Check non-overlapping subnet CIDRs between strata_dev and strata_prd
    import re
    dev_cidrs = set(re.findall(r'ip_cidr_range\s*=\s*"([^"]+)"', dev_c))
    prd_cidrs = set(re.findall(r'ip_cidr_range\s*=\s*"([^"]+)"', prd_c))
    if dev_cidrs & prd_cidrs:
        all_issues.append(f"`strata_dev` と `strata_prd` のサブネット CIDR が重複しています: {dev_cidrs & prd_cidrs}")

    all_issues.extend(run_public_api_simulation(Path(args.function_file), target_env="prd", env_tf_dir=prd_p))
    all_issues.extend(check_report(Path(args.report)))

    print("=== Course 3 / Vol.3 総仕上げ演習 セルフチェック結果 ===")
    if all_issues:
        print(f"\n❌ {len(all_issues)} 件の修正ポイントが見つかりました:")
        for iss in all_issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ [1/4] GCP コア基盤 (カスタムVPC・IAP限定SSH・専用SA内部GCE・非公開強制GCS・環境連動Cloud SQL) OK")
    print("  ✅ [2/4] GKE Autopilot プライベートクラスタ ＆ Datadog Agent Pod (secretKeyRef / resources / 5共通ラベル) OK")
    print("  ✅ [3/4] Public API 汎用モジュール (APIGW ➔ Functions Gen2 ➔ Pub/Sub+DLQ) ＆ Cloud Functions 実動検問 OK")
    print("  ✅ [4/4] 次世代基盤 Strata Dev (ZONAL) / Prd (REGIONAL HA + PITR + 削除保護) 環境再現 ＆ レポート OK")
    print("\n🎉 Course 3 / Vol.3 総仕上げ演習（および Course 3 全18コマ）の全検査項目をクリアしました！")


if __name__ == "__main__":
    main()
