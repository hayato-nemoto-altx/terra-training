#!/usr/bin/env python3
"""Course 5 / Vol.2 全コマ＆グランドフィナーレ総合演習 一括セルフチェッカー"""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from query_prod_dump import open_prod_dump_conn
from test_self_watchdog import verify_watchdog

EXPECTED_FAILED_IDS = ["INC-20261224-0103", "INC-20261224-0105", "INC-20261224-0108", "INC-20261224-0111"]
EXPECTED_OPEN_IDS = ["INC-20261224-0108", "INC-20261224-0111"]


def check_triage_sql_and_evidence(sql_path: Path, ev_path: Path) -> list[str]:
    issues = []
    if not sql_path.exists():
        return [f"SQLファイルが見つかりません: {sql_path}"]
    if not ev_path.exists():
        return [f"エビデンスJSONが見つかりません: {ev_path}"]

    sql_txt = sql_path.read_text(encoding="utf-8")
    if re.search(r"\bSELECT\s+\*", sql_txt, flags=re.IGNORECASE):
        issues.append(f"[{sql_path}] `SELECT *` ではなく必要な調査カラムを明示してください。")
    if "core_db.incidents" not in sql_txt.lower() or "event_db.raw_events" not in sql_txt.lower():
        issues.append(f"[{sql_path}] `core_db.incidents` と `event_db.raw_events` の2層を JOIN して抽出してください。")

    conn = open_prod_dump_conn()
    try:
        rows = conn.execute(sql_txt).fetchall()
    except Exception as exc:
        conn.close()
        return [f"[{sql_path}] SQL実行エラー: {exc}"]
    conn.close()

    if len(rows) != 4:
        issues.append(f"[{sql_path}] 抽出された失敗インシデント行数が期待値(4件)と一致しません（現在: {len(rows)}件）。")

    ev = json.loads(ev_path.read_text(encoding="utf-8"))
    if ev.get("affected_tenant") != "atlascargo":
        issues.append(f"[{ev_path}] `affected_tenant` が `'atlascargo'` になっていません。")
    if ev.get("http_error_status") != 401 or ev.get("error_code") != "REDMINE_API_KEY_EXPIRED":
        issues.append(f"[{ev_path}] HTTP ステータス (`401`) とエラーコード (`REDMINE_API_KEY_EXPIRED`) を正確に記録してください。")
    if ev.get("failed_incident_count") != 4 or ev.get("total_aggregated_occurrences") != 19:
        issues.append(f"[{ev_path}] `failed_incident_count` (4) または `total_aggregated_occurrences` (19) が一致しません。")
    if sorted(ev.get("failed_incident_ids", [])) != EXPECTED_FAILED_IDS:
        issues.append(f"[{ev_path}] `failed_incident_ids` が4件すべて一致していません。")
    if sorted(ev.get("currently_open_incident_ids", [])) != EXPECTED_OPEN_IDS:
        issues.append(f"[{ev_path}] `currently_open_incident_ids` (継続中OPENの2件) が一致していません。")
    if ev.get("twilio_auto_call_succeeded_for_critical") is not True:
        issues.append(f"[{ev_path}] `twilio_auto_call_succeeded_for_critical` は `true`（架電は正常成功）であることを確認してください。")
    return issues


def check_backlog_report(doc_path: Path) -> list[str]:
    if not doc_path.exists():
        return [f"Backlog 報告書が見つかりません: {doc_path}"]
    txt = doc_path.read_text(encoding="utf-8")
    issues = []
    if "TODO:" in txt or "TODO：" in txt:
        issues.append(f"[{doc_path}] 未記入の `TODO:` が残っています。")
    for sec in ("## 1.", "## 2.", "## 3.", "## 4.", "## 5."):
        if sec not in txt:
            issues.append(f"[{doc_path}] 必須セクション `{sec}` が不足しています。")

    for inc_id in EXPECTED_FAILED_IDS:
        if inc_id not in txt:
            issues.append(f"[{doc_path}] 未起票インシデントID `{inc_id}` が記載されていません。")
    for kw in ("401", "REDMINE_API_KEY_EXPIRED", "19", "Twilio"):
        if kw.lower() not in txt.lower():
            issues.append(f"[{doc_path}] 重要エビデンス `{kw}` に関する記載が不足しています。")

    sec5 = txt.split("## 5.", 1)[-1] if "## 5." in txt else ""
    if len(sec5.strip()) < 80 or ("OPEN" not in sec5 and "4件" not in sec5):
        issues.append(f"[{doc_path}] セクション5の確認依頼事項に、APIキー再発行依頼と過去4件（またはOPEN中2件）の再起票スコープ確認を明記してください。")
    return issues


def check_inquiry_replies(doc_path: Path) -> list[str]:
    if not doc_path.exists():
        return [f"問い合わせ回答書が見つかりません: {doc_path}"]
    txt = doc_path.read_text(encoding="utf-8")
    issues = []
    if "TODO:" in txt or "TODO：" in txt:
        issues.append(f"[{doc_path}] 未記入の `TODO:` が残っています。")

    # Split into 3 reply sections and verify each specific factual evidence!
    for hdr in ("## 回答①", "## 回答②", "## 回答③"):
        if hdr not in txt:
            issues.append(f"[{doc_path}] セクション `{hdr}` が見つかりません。")
    if issues:
        return issues

    part1 = txt.split("## 回答①", 1)[1].split("## 回答②", 1)[0]
    part2 = txt.split("## 回答②", 1)[1].split("## 回答③", 1)[0]
    part3 = txt.split("## 回答③", 1)[1]

    for kw1 in ("stg", "bsn-stg-api01", "prd"):
        if kw1 not in part1:
            issues.append(f"[回答①: TerraPay架電不発] 裏取り事実 `{kw1}`（送信イベントが `env: stg` であり自動架電は `prd` 限定仕様であること）を明記してください。")
    if "202" not in part1 and "INC-20261224-0106" not in part1:
        issues.append("[回答①: TerraPay架電不発] 裏取りしたレコードID (`raw_id=202` または `INC-20261224-0106`) を添えてください。")

    for kw2 in ("MW-MRD-20261224", "SUPPRESSED"):
        if kw2 not in part2:
            issues.append(f"[回答②: MeridianTravel画面未表示] 裏取り事実 `{kw2}`（計画メンテ静観により `event_db` で `SUPPRESSED` になったこと）を明記してください。")

    for kw3 in ("remote_mail", "Gale", "Falcon", "TST_SRE"):
        if kw3.lower() not in part3.lower():
            issues.append(f"[回答③: TerraStay閉域機器相談] 推奨構成キーワード `{kw3}` を含めて案内してください。")

    return issues


def check_capstone_code(cap_dir: Path) -> list[str]:
    issues = []
    tf_p = cap_dir / "terraform" / "flc_pay_infra.tf"
    ans_p = cap_dir / "ansible" / "harden_flc_pay.yml"
    mon_p = cap_dir / "monitors" / "raven_failed_notify_monitor.json"

    for p in (tf_p, ans_p, mon_p):
        if not p.exists():
            issues.append(f"総合演習コードが見つかりません: {p}")
    if issues:
        return issues

    # 1. Terraform check
    tf_raw = tf_p.read_text(encoding="utf-8")
    tf_clean = "\n".join(l for l in tf_raw.splitlines() if not l.lstrip().startswith("#"))
    if tf_clean.count("{") != tf_clean.count("}"):
        issues.append(f"[{tf_p}] HCL の波括弧バランスが不正です。")
    for ing in re.findall(r"ingress\s*\{(.*?)\}", tf_clean, flags=re.DOTALL):
        if '"0.0.0.0/0"' in ing:
            issues.append(f"[{tf_p}] Security Group の `ingress` に `0.0.0.0/0` フルオープンが含まれています（信頼済みCIDRに限定してください）。")
        if re.search(r"\b(22|3306)\b", ing):
            issues.append(f"[{tf_p}] Security Group の `ingress` に SSH(22) または DB(3306) の開放が含まれています。")
    if "redrive_policy" not in tf_clean or not re.search(r"visibility_timeout_seconds\s*=\s*(1[89]\d|[2-9]\d\d)", tf_clean):
        issues.append(f"[{tf_p}] 専用 SQS キューに `visibility_timeout_seconds >= 180` と DLQ `redrive_policy` を設定してください。")
    for req_t in ('"terrapay"', '"falcon"', '"flc"', '"prd"', '"terraform"'):
        if req_t not in tf_clean:
            issues.append(f"[{tf_p}] Terra 必須5共通タグの値 {req_t} が不足しています。")

    # 2. Ansible Playbook check
    ans_txt = ans_p.read_text(encoding="utf-8")
    if "\t" in ans_txt:
        issues.append(f"[{ans_p}] YAML にタブ文字が含まれています。")
    if re.search(r"\b(ansible\.builtin\.)?(shell|command)\s*:", ans_txt):
        issues.append(f"[{ans_p}] 非冪等な `shell:` / `command:` モジュールは使用せず宣言型モジュールで記述してください。")
    if "lookup('env', 'DD_API_KEY')" not in ans_txt and 'lookup("env", "DD_API_KEY")' not in ans_txt:
        issues.append(f"[{ans_p}] `DD_API_KEY` は `lookup('env', 'DD_API_KEY')` で注入してください。")
    if "no_log: true" not in ans_txt or "handlers:" not in ans_txt:
        issues.append(f"[{ans_p}] `no_log: true` と `handlers:` を実装してください。")
    if "default: deny" not in ans_txt or 'src: "203.0.113.10/32"' not in ans_txt or 'src: "10.10.0.0/16"' not in ans_txt or "state: enabled" not in ans_txt:
        issues.append(f"[{ans_p}] UFW の最小権限設定 (`default: deny`, `22`->`203.0.113.10/32`, `10050`->`10.10.0.0/16`, `state: enabled`) を確認してください。")

    # 3. Raven self-monitoring JSON check
    mon = json.loads(mon_p.read_text(encoding="utf-8"))
    if "by {tenant}" not in str(mon.get("query", "")) or "terra.raven.failed_notifications" not in str(mon.get("query", "")):
        issues.append(f"[{mon_p}] `terra.raven.failed_notifications` の `by {{tenant}}` Multi Alert クエリを設定してください。")
    if "/ingest" in json.dumps(mon) or "@webhook-terra-canyon" in json.dumps(mon):
        issues.append(f"[{mon_p}] Raven 自身の障害監視を Raven/Mesa Webhook 経由にすると循環依存になります！`#monitoring-alert` 直送にしてください。")
    tags = set(mon.get("tags", []))
    for rt in ("tenant:platform", "system:raven", "sys_code:rvn", "env:prd"):
        if rt not in tags:
            issues.append(f"[{mon_p}] 必須タグ `{rt}` が不足しています。")

    return issues


def check_final_runbook(rb_path: Path) -> list[str]:
    if not rb_path.exists():
        return [f"本番リリース Runbook が見つかりません: {rb_path}"]
    txt = rb_path.read_text(encoding="utf-8")
    issues = []
    if "TODO:" in txt or "TODO：" in txt:
        issues.append(f"[{rb_path}] 未記入の `TODO:` が残っています。")
    for sec in ("## 1.", "## 2.", "## 3.", "## 4.", "## 5."):
        if sec not in txt:
            issues.append(f"[{rb_path}] 必須セクション `{sec}` が不足しています。")

    for kw in ("203.0.113.88", "shodan", "0 to destroy", "changed=0", "revert"):
        if kw.lower() not in txt.lower():
            issues.append(f"[{rb_path}] 本番リリース手順書の重要確認キーワード `{kw}` が含まれていません。")

    sec5 = txt.split("## 5.", 1)[-1] if "## 5." in txt else ""
    if not re.search(r"\d+\s*(件|%|秒|分)", sec5):
        issues.append(f"[{rb_path}] 第5章の切り戻し判断基準に定量的な数値条件（例: `1件以上` / `1%以上` 等）を明記してください。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 5 / Vol.2 & Grand Finale Self-Checker")
    parser.add_argument("--mode", choices=["triage-sql", "backlog-report", "inquiries", "capstone-code", "grand-finale"], required=True)
    parser.add_argument("--watchdog", help="watchdog_work/mesa_self_watchdog.py")
    parser.add_argument("--sql", help="triage_work/prod_failure_impact.sql")
    parser.add_argument("--evidence", help="triage_work/prod_investigation_evidence.json")
    parser.add_argument("--backlog-doc", help="reports/backlog_INC_investigation_report.md")
    parser.add_argument("--inquiry-doc", help="reports/platform_ops_inquiry_replies.md")
    parser.add_argument("--capstone-dir", help="capstone_work")
    parser.add_argument("--runbook", help="reports/final_capstone_release_runbook.md")
    args = parser.parse_args()

    issues = []
    if args.mode == "triage-sql":
        issues.extend(check_triage_sql_and_evidence(Path(args.sql), Path(args.evidence)))
    elif args.mode == "backlog-report":
        issues.extend(check_backlog_report(Path(args.backlog_doc)))
    elif args.mode == "inquiries":
        issues.extend(check_inquiry_replies(Path(args.inquiry_doc)))
    elif args.mode == "capstone-code":
        issues.extend(check_capstone_code(Path(args.capstone_dir)))
    else:
        issues.extend(verify_watchdog(Path(args.watchdog)))
        issues.extend(check_triage_sql_and_evidence(Path(args.sql), Path(args.evidence)))
        issues.extend(check_backlog_report(Path(args.backlog_doc)))
        issues.extend(check_inquiry_replies(Path(args.inquiry_doc)))
        issues.extend(check_capstone_code(Path(args.capstone_dir)))
        issues.extend(check_final_runbook(Path(args.runbook)))

    print(f"=== Course 5 / Vol.2 セルフチェック結果 (mode={args.mode}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の修正ポイントがあります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    if args.mode == "triage-sql":
        print("✅ PASS: 商用エラーの真因・影響件数(4件/19回)・架電成否の裏取りがすべて正確です！")
    elif args.mode == "backlog-report":
        print("✅ PASS: Backlog 障害調査報告の定量エビデンス・対策・確認依頼事項すべて実務基準を満たしています！")
    elif args.mode == "inquiries":
        print("✅ PASS: @platform-ops 問い合わせ3件すべてについて正確な裏取りエビデンスと次アクションが提示されています！")
    elif args.mode == "capstone-code":
        print("✅ PASS: 総合演習・前編（Terraform / Ansible / 自己監視モニター）の実装がすべて基準をクリアしました！")
    else:
        print("  ✅ [1/6] 監視基盤 自己監視 Watchdog (Engine死活 / Replica遅延 / DLQ滞留 / Raven失敗 独立通知) OK")
        print("  ✅ [2/6] 商用エラー横断調査 (Caldera 2層JOIN SQL ＆ AtlasCargo Redmine 401 キー期限切れ特定) OK")
        print("  ✅ [3/6] Backlog 障害調査報告 (全4件/19回明細・Twilio架電成否・顧客への再起票スコープ確認依頼) OK")
        print("  ✅ [4/6] @platform-ops 問い合わせ3件の裏取り回答 (env:stg仕様・計画メンテSUPPRESSED・remote_mail設計) OK")
        print("  ✅ [5/6] 総合演習コード一式 (TerraPay SG/SQS+DLQ Terraform・冪等UFW Ansible・Raven失敗モニター) OK")
        print("  ✅ [6/6] 本番変更リリース Runbook (Shodan 203.0.113.88 露出ゼロ監査・定量的切り戻し基準・git revert) OK")
        print("\n🏆 GRAND FINALE PASSED: Terra Training Ecosystem 全6コース・83コマの最終総合検査をすべてクリアしました！")


if __name__ == "__main__":
    main()
