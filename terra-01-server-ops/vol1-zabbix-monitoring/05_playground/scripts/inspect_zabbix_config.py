#!/usr/bin/env python3
"""Course 1 / Vol.1 全コマ＆総仕上げ演習共通：Zabbix 構成定義・APIスクリプト・Mesa連携 E2E セルフチェッカー"""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_action_to_mesa import run_action_tests

HOST_ID_RE = re.compile(r"^[a-z]{3}-(dev|stg|prd)-[a-z0-9]+$")
SECRET_LEAK_RE = re.compile(r"(local-dev-zabbix-canyon-hmac|zbx70-[0-9a-f]{12,})", re.IGNORECASE)


def load_json_clean(path: Path) -> tuple[dict | None, list[str]]:
    if not path.exists():
        return None, [f"ファイルが見つかりません: {path}"]
    raw = path.read_text(encoding="utf-8")
    if SECRET_LEAK_RE.search(raw):
        return None, [f"[{path}] シークレット値または生APIトークンがファイル内に混入しています！"]
    try:
        return json.loads(raw), []
    except json.JSONDecodeError as exc:
        return None, [f"[{path}] JSON構文エラー: {exc}"]


def check_cluster(path: Path) -> list[str]:
    data, errs = load_json_clean(path)
    if errs:
        return errs
    issues = []
    pp = data.get("ports_policy", {})
    if pp.get("zabbix_server_trapper_tcp") != 10051 or pp.get("zabbix_agent_passive_tcp") != 10050:
        issues.append("`ports_policy` の Server(10051) / Agent(10050) ポート番号を確認してください。")
    if pp.get("expose_db_port_to_host") is not False:
        issues.append("セキュリティ原則に従い `expose_db_port_to_host` は `false` にしてください。")
    if pp.get("bind_address") != "127.0.0.1":
        issues.append("ローカル検証ポートの外部露出を防ぐため `bind_address` は `\"127.0.0.1\"` にしてください。")
    return issues


def check_hosts(path: Path) -> list[str]:
    data, errs = load_json_clean(path)
    if errs:
        return errs
    issues = []
    hosts = data.get("hosts", [])
    by_name = {h.get("host"): h for h in hosts}
    for req_h in ("msa-dev-eap01", "msa-dev-eng01", "cld-dev-db01"):
        if req_h not in by_name:
            issues.append(f"監視対象ホスト `{req_h}` が登録されていません。")
            continue
        h = by_name[req_h]
        iface = h.get("agent_interface", {})
        if iface.get("port") != 10050:
            issues.append(f"[{req_h}] Agent パッシブ待受ポートは `10050` を指定してください（現在: {iface.get('port')}）。")
        if "tmpl_linux_terra_base" not in h.get("templates", []):
            issues.append(f"[{req_h}] 共通テンプレート `tmpl_linux_terra_base` をリンクしてください。")
        tags = h.get("tags", {})
        for tk in ("tenant", "system", "sys_code", "env"):
            if not tags.get(tk):
                issues.append(f"[{req_h}] 必須タグ `{tk}` が不足しています。")
        if len(h.get("items", [])) < 3:
            issues.append(f"[{req_h}] 死活・リソース・役割別の3つ以上のアイテムを設定してください。")
    return issues


def check_template(path: Path) -> list[str]:
    data, errs = load_json_clean(path)
    if errs:
        return errs
    issues = []
    if data.get("template_name") != "tmpl_linux_terra_base":
        issues.append("`template_name` は `\"tmpl_linux_terra_base\"` にしてください。")
    triggers = data.get("triggers", [])
    if len(triggers) < 3:
        issues.append("CPU継続高負荷・ディスク逼迫・agent.ping途絶(nodata)の3トリガー以上を定義してください。")
    all_p = " ".join(t.get("problem_expression", "") for t in triggers)
    if "last(" in all_p:
        issues.append("単発スパイク誤報の原因となる `last()` が残っています（`avg(...,5m)` 等を使用してください）。")
    if "nodata(" not in all_p:
        issues.append("エージェント途絶を検知する `nodata()` トリガーが含まれていません。")
    for t in triggers:
        if not str(t.get("recovery_expression", "")).strip():
            issues.append(f"トリガー `{t.get('name')}` に `recovery_expression` が設定されていません。")
    return issues


def check_maintenance(path: Path, script_path: Path | None) -> list[str]:
    data, errs = load_json_clean(path)
    if errs:
        return errs
    issues = []
    if data.get("target_host") != "cld-dev-db01" or not data.get("maintenanceid"):
        issues.append("`cld-dev-db01` に対する `maintenanceid` が記録されていません。")
    if script_path:
        if not script_path.exists():
            issues.append(f"スクリプトが見つかりません: {script_path}")
        else:
            stxt = script_path.read_text(encoding="utf-8")
            code_no_doc = re.sub(r'"""[\s\S]*?"""', "", stxt)
            code_lines = "\n".join(line.split("#", 1)[0] for line in code_no_doc.splitlines())
            if 'payload["auth"]' in code_lines or "payload['auth']" in code_lines or re.search(r'["\']auth["\']\s*:', code_lines):
                issues.append(f"[{script_path}] 廃止された `auth` ボディパラメータが残っています。")
            if "Bearer " not in stxt:
                issues.append(f"[{script_path}] `Authorization: Bearer <token>` ヘッダ実装が見つかりません。")
    return issues


def check_capstone(host_file: Path, action_script: Path, report_file: Path) -> list[str]:
    issues = []
    data, errs = load_json_clean(host_file)
    if errs:
        issues.extend(errs)
    else:
        if data.get("host") != "flc-prd-wrk01" or not HOST_ID_RE.match(data.get("host", "")):
            issues.append(f"[{host_file}] `host` は `\"flc-prd-wrk01\"` を指定してください。")
        iface = data.get("agent_interface", {})
        if iface.get("port") != 10050:
            issues.append(f"[{host_file}] `agent_interface.port` は `10050` にしてください。")
        if "tmpl_linux_terra_base" not in data.get("templates", []):
            issues.append(f"[{host_file}] `templates` に `\"tmpl_linux_terra_base\"` を含めてください。")
        req_items = {"agent.ping", "system.cpu.util", "vfs.fs.size[/,pused]", "proc.num[falcon-relay]"}
        missing_items = req_items - set(data.get("items", []))
        if missing_items:
            issues.append(f"[{host_file}] 必須アイテムが不足しています: {sorted(missing_items)}")
        expected_tags = {"tenant": "atlascargo", "system": "falcon", "sys_code": "flc", "env": "prd", "managed_by": "zabbix"}
        tags = data.get("tags", {})
        for k, v in expected_tags.items():
            if tags.get(k) != v:
                issues.append(f"[{host_file}] `tags.{k}` は `\"{v}\"` を指定してください（現在: {tags.get(k)!r}）。")

    if action_script.exists() and SECRET_LEAK_RE.search(action_script.read_text(encoding="utf-8")):
        issues.append(f"[{action_script}] スクリプト内にシークレット値がハードコードされています！")
    issues.extend(run_action_tests(action_script))

    if not report_file.exists():
        issues.append(f"レポートが見つかりません: {report_file}")
    else:
        rtxt = report_file.read_text(encoding="utf-8")
        if "TODO:" in rtxt or "TODO：" in rtxt:
            issues.append(f"[{report_file}] 未記入の `TODO:` が残っています。")
        for sec in ("## 1.", "## 2.", "## 3."):
            if sec not in rtxt:
                issues.append(f"[{report_file}] セクション `{sec}` が不足しています。")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 1 / Vol.1 Zabbix 構成＆連携セルフチェッカー")
    parser.add_argument("--mode", choices=["cluster", "hosts", "template", "maintenance", "capstone"], required=True)
    parser.add_argument("--file", required=True, help="検査対象JSONファイル")
    parser.add_argument("--script", help="第5コマのPythonスクリプトパス")
    parser.add_argument("--action-script", help="第6コマの send_to_mesa.sh パス")
    parser.add_argument("--report", help="第6コマのレポートパス")
    args = parser.parse_args()

    p = Path(args.file)
    if args.mode == "cluster":
        issues = check_cluster(p)
    elif args.mode == "hosts":
        issues = check_hosts(p)
    elif args.mode == "template":
        issues = check_template(p)
    elif args.mode == "maintenance":
        issues = check_maintenance(p, Path(args.script) if args.script else None)
    else:
        issues = check_capstone(p, Path(args.action_script), Path(args.report))

    print(f"=== Zabbix 構成・連携セルフチェック (mode={args.mode}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の修正ポイントがあります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    if args.mode == "capstone":
        print("  ✅ [1/3] AtlasCargo Falcon ワーカー (flc-prd-wrk01) ホスト・アイテム・必須5共通タグ OK")
        print("  ✅ [2/3] Zabbix ➔ Canyon/Mesa 署名付きアクション連携 (発報・復旧・エスケープ・改ざん拒否) OK")
        print("  ✅ [3/3] 検証サマリーレポート全セクション記入 ＆ 機密未混入 OK")
        print("\n🎉 Course 1 / Vol.1 総仕上げ演習の全検査項目をクリアしました！PRを作成してセルフマージしてください！")
    else:
        print("✅ PASS (すべての設計・セキュリティ基準を満たしています！)")


if __name__ == "__main__":
    main()
