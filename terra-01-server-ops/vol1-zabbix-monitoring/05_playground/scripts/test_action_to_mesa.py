#!/usr/bin/env python3
"""第4コマ用：Zabbix カスタムアクションスクリプト (send_to_mesa.sh) の4シナリオ実動テストハーネス"""
import argparse
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mock_mesa_receiver import MESA_STORE, STATE_LOCK, make_mesa_handler


def _inject_curl_shim_if_missing(tmp_dir: Path, env: dict) -> dict:
    """curl 未導入の最小コンテナ環境でも標準 curl コマンドを検証できるよう Python urllib シムを補完する"""
    if shutil.which("curl", path=env.get("PATH")):
        return env
    bin_dir = tmp_dir / "_shim_bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    shim = bin_dir / "curl"
    shim.write_text(
        "#!/usr/bin/env python3\n"
        "import sys, urllib.request, urllib.error\n"
        "args = sys.argv[1:]\n"
        "method, headers, data, timeout, fail_on_err, url = 'GET', {}, None, 10.0, False, None\n"
        "i = 0\n"
        "while i < len(args):\n"
        "    a = args[i]\n"
        "    if a in ('-f', '--fail') or (a.startswith('-') and not a.startswith('--') and 'f' in a[1:]):\n"
        "        fail_on_err = True\n"
        "    if a in ('-X', '--request'):\n"
        "        i += 1; method = args[i]\n"
        "    elif a in ('-H', '--header'):\n"
        "        i += 1; k, v = args[i].split(':', 1); headers[k.strip()] = v.strip()\n"
        "    elif a in ('-d', '--data', '--data-raw'):\n"
        "        i += 1; data = args[i].encode('utf-8')\n"
        "        if method == 'GET': method = 'POST'\n"
        "    elif a in ('-m', '--max-time'):\n"
        "        i += 1; timeout = float(args[i])\n"
        "    elif not a.startswith('-'):\n"
        "        url = a\n"
        "    i += 1\n"
        "req = urllib.request.Request(url, data=data, headers=headers, method=method)\n"
        "try:\n"
        "    with urllib.request.urlopen(req, timeout=timeout) as r:\n"
        "        sys.stdout.buffer.write(r.read())\n"
        "except urllib.error.HTTPError as e:\n"
        "    if fail_on_err: sys.exit(22)\n"
        "    sys.stdout.buffer.write(e.read())\n"
        "except Exception:\n"
        "    sys.exit(7)\n",
        encoding="utf-8",
    )
    shim.chmod(0o755)
    new_env = dict(env)
    new_env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    return new_env


def run_action_tests(script_path: Path) -> list[str]:
    if not script_path.exists():
        return [f"スクリプトが見つかりません: {script_path}"]
    if b"\r\n" in script_path.read_bytes():
        return [f"[{script_path}] 改行コードが CRLF です。LF に変換してください。"]

    syn = subprocess.run(["bash", "-n", str(script_path)], capture_output=True, text=True)
    if syn.returncode != 0:
        return [f"[{script_path}] Bash構文エラー: {syn.stderr.strip()}"]

    test_secret = "unit-test-canyon-hmac-secret-999"
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_mesa_handler(test_secret))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    issues = []
    try:
        with tempfile.TemporaryDirectory() as tmpd:
            base_env = _inject_curl_shim_if_missing(Path(tmpd), {
                **os.environ,
                "MESA_INGEST_URL": f"http://127.0.0.1:{port}/ingest",
                "ZABBIX_WEBHOOK_SECRET": test_secret,
            })

            with STATE_LOCK:
                MESA_STORE["event_db"].clear()
                MESA_STORE["core_db"].clear()
                MESA_STORE["rejected_count"] = 0

            # Scenario 1: PROBLEM (High) -> trigger & critical
            r1 = subprocess.run(
                ["bash", str(script_path), "1001", "PROBLEM", "platform", "mesa", "msa", "dev", "msa-dev-eap01", "High", "HTTP port 8081 down"],
                env=base_env, capture_output=True, text=True, timeout=8,
            )
            with STATE_LOCK:
                ev_cnt_1 = len(MESA_STORE["event_db"])
                last_ev_1 = MESA_STORE["event_db"][-1] if ev_cnt_1 else None

            if r1.returncode != 0 or ev_cnt_1 != 1:
                issues.append(f"[シナリオ1: 障害発報] Mesa 受口に受理されませんでした (exit={r1.returncode})。User-Agent と X-Terra-Signature を確認してください。")
            elif last_ev_1["api_type"] != "zabbix_action" or last_ev_1["status"] != "trigger" or last_ev_1["severity"] != "critical":
                issues.append(f"[シナリオ1: 障害発報] ペイロード変換不正 (api_type={last_ev_1.get('api_type')}, status={last_ev_1.get('status')}, severity={last_ev_1.get('severity')})。")

            # Scenario 2: RESOLVED (Warning) -> resolve & warning
            r2 = subprocess.run(
                ["bash", str(script_path), "1001", "RESOLVED", "platform", "mesa", "msa", "dev", "msa-dev-eap01", "Warning", "Disk usage recovered"],
                env=base_env, capture_output=True, text=True, timeout=8,
            )
            with STATE_LOCK:
                ev_cnt_2 = len(MESA_STORE["event_db"])
                last_ev_2 = MESA_STORE["event_db"][-1] if ev_cnt_2 >= 2 else None

            if r2.returncode != 0 or not last_ev_2 or last_ev_2.get("status") != "resolve" or last_ev_2.get("severity") != "warning":
                issues.append("[シナリオ2: 復旧連携] RESOLVED 時に `status: \"resolve\"` および Warning ➔ `severity: \"warning\"` へ正しく変換されていません。")

            # Scenario 3: Special quotes in TRIGGER_TITLE (JSON injection/corruption safety)
            tricky_title = 'Process "python3" crashed on host!'
            r3 = subprocess.run(
                ["bash", str(script_path), "1002", "PROBLEM", "atlascargo", "falcon", "flc", "prd", "flc-prd-wrk01", "Disaster", tricky_title],
                env=base_env, capture_output=True, text=True, timeout=8,
            )
            with STATE_LOCK:
                ev_cnt_3 = len(MESA_STORE["event_db"])
            if r3.returncode != 0 or ev_cnt_3 != 3:
                issues.append("[シナリオ3: JSONエスケープ安全性] トリガー名にダブルクォート `\"` が含まれると JSON が破損しています（Python `json.dumps` 等を使用してください）。")

            # Scenario 4: Wrong secret must be rejected (401) and script must exit non-zero (--fail)
            bad_env = {**base_env, "ZABBIX_WEBHOOK_SECRET": "wrong-attacker-secret"}
            r4 = subprocess.run(
                ["bash", str(script_path), "1003", "PROBLEM", "platform", "mesa", "msa", "dev", "msa-dev-eap01", "High", "Tampered alert"],
                env=bad_env, capture_output=True, text=True, timeout=8,
            )
            if r4.returncode == 0:
                issues.append("[シナリオ4: 署名不一致検知] 誤った署名で 401 が返った際にスクリプトが `exit 0` で成功扱いになっています（`curl --fail` を指定してください）。")
    finally:
        srv.shutdown()

    return issues


def main():
    parser = argparse.ArgumentParser(description="Zabbix ➔ Mesa アクションスクリプト自動テストハーネス")
    parser.add_argument("--script", required=True, help="action_work/send_to_mesa.sh")
    args = parser.parse_args()

    issues = run_action_tests(Path(args.script))
    print(f"=== Zabbix ➔ Mesa アクションスクリプト検証 ({args.script}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の不合格項目があります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ シナリオ1（障害発報）：User-Agent ＆ HMAC-SHA256 署名通過・trigger/critical 変換 PASS")
    print("  ✅ シナリオ2（復旧通知）：RESOLVED ➔ status='resolve' / Warning ➔ 'warning' 変換 PASS")
    print("  ✅ シナリオ3（特殊文字耐性）：ダブルクォート入りトリガー名の安全な JSON シリアライズ PASS")
    print("  ✅ シナリオ4（改ざん検知）：不正シークレット時の 401 遮断と非ゼロ終了コード返却 PASS")
    print("\n🎉 全4シナリオ合格！Zabbix Server の alertscripts に安全に配備できます！")


if __name__ == "__main__":
    main()
