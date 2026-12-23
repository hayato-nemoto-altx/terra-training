#!/usr/bin/env python3
"""Course 0 / Vol.1 総仕上げ演習（第6コマ）用：JSON定義・死活監視スクリプト実動・レポート・機密未混入の一括セルフチェッカー"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time

CONFLICT_RE = re.compile(r"^(<{7}|={7}|>{7})", re.MULTILINE)
TOKEN_RE = re.compile(r"ghp_[A-Za-z0-9]{20,}")



def _inject_curl_shim_if_missing(tmp_dir: Path, env: dict) -> dict:
    """curl 未導入の最小コンテナ環境でも標準の curl スクリプトを検証できるよう Python urllib ラッパーを補完する"""
    import shutil as _shutil
    if _shutil.which("curl", path=env.get("PATH")):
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


class MockHealthAndSlackServer:
    def __init__(self):
        self.mesa_healthy = True
        self.health_hits = 0
        self.slack_messages = []
        self._lock = threading.Lock()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/health":
                    with outer._lock:
                        outer.health_hits += 1
                    if outer.mesa_healthy:
                        self.send_response(200)
                        self.end_headers()
                        self.wfile.write(b'{"service":"msa-prd-eap01","status":"ok"}')
                    else:
                        self.send_response(503)
                        self.end_headers()
                        self.wfile.write(b'{"service":"msa-prd-eap01","status":"down"}')
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8") or "{}"
                try:
                    body = json.loads(raw)
                except json.JSONDecodeError:
                    body = {"text": raw}
                if self.path.startswith("/slack/"):
                    with outer._lock:
                        outer.slack_messages.append(body)
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b'{"ok":true}')
                else:
                    self.send_response(404)
                    self.end_headers()

            def log_message(self, fmt, *args):
                return

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        self.httpd.shutdown()

    def reset(self, healthy: bool = True):
        with self._lock:
            self.mesa_healthy = healthy
            self.health_hits = 0
            self.slack_messages.clear()


def check_config(cfg_path: Path) -> list[str]:
    if not cfg_path.exists():
        return [f"設定ファイルが見つかりません: {cfg_path}"]
    raw = cfg_path.read_text(encoding="utf-8")
    if CONFLICT_RE.search(raw):
        return [f"[{cfg_path}] コンフリクトマーカーが残っています。"]
    if TOKEN_RE.search(raw):
        return [f"[{cfg_path}] GitHubトークン文字列の混入が疑われます！"]

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return [f"[{cfg_path}] JSON構文エラー: {exc}"]

    issues = []
    expected = {
        "tenant": "terrapay",
        "tenant_code": "tpy",
        "system": "bison",
        "sys_code": "bsn",
        "env": "prd",
    }
    for k, v in expected.items():
        if data.get(k) != v:
            issues.append(f"[{cfg_path}] `{k}` は `\"{v}\"` を設定してください（現在: {data.get(k)!r}）。")

    warn = data.get("cpu_warning_percent")
    crit = data.get("cpu_critical_percent")
    if not isinstance(warn, (int, float)) or not isinstance(crit, (int, float)) or not (0 < warn < crit <= 100):
        issues.append(f"[{cfg_path}] `cpu_warning_percent` ({warn}) < `cpu_critical_percent` ({crit}) の数値関係を確認してください。")
    if not str(data.get("notify_channel", "")).startswith("#"):
        issues.append(f"[{cfg_path}] `notify_channel` に `#` 始まりのチャンネル名を指定してください。")
    return issues


def check_health_script(sh_path: Path) -> list[str]:
    if not sh_path.exists():
        return [f"スクリプトが見つかりません: {sh_path}"]
    raw_bytes = sh_path.read_bytes()
    if b"\r\n" in raw_bytes:
        return [f"[{sh_path}] 改行コードが CRLF になっています。LF に変換してください。"]

    txt = raw_bytes.decode("utf-8")
    issues = []
    if "set -euo pipefail" not in txt:
        issues.append(f"[{sh_path}] `set -euo pipefail` を記述してください。")
    if "flock" not in txt:
        issues.append(f"[{sh_path}] `flock` による多重起動防止を実装してください。")
    if TOKEN_RE.search(txt):
        issues.append(f"[{sh_path}] GitHubトークン文字列の混入が疑われます！")

    syn = subprocess.run(["bash", "-n", str(sh_path)], capture_output=True, text=True)
    if syn.returncode != 0:
        return issues + [f"[{sh_path}] Bash構文エラー: {syn.stderr.strip()}"]

    srv = MockHealthAndSlackServer()
    srv.start()
    health_url = f"http://127.0.0.1:{srv.port}/health"
    slack_url = f"http://127.0.0.1:{srv.port}/slack/monitoring-alert"

    try:
        with tempfile.TemporaryDirectory() as tmpd:
            lock_f = str(Path(tmpd) / "hc.lock")
            env = {
                **os.environ,
                "MESA_HEALTH_URL": health_url,
                "SLACK_WEBHOOK_URL": slack_url,
                "HC_LOCK_FILE": lock_f,
            }
            env = _inject_curl_shim_if_missing(Path(tmpd), env)

            # 1. Healthy check
            srv.reset(healthy=True)
            r_ok = subprocess.run(["bash", str(sh_path)], env={**env, "SIMULATE_HOLD_SEC": "0"}, capture_output=True, text=True, timeout=8)
            if r_ok.returncode != 0 or srv.health_hits != 1 or len(srv.slack_messages) != 0:
                issues.append(f"[{sh_path}] 正常稼働時のテストに失敗しました (exit={r_ok.returncode}, hits={srv.health_hits}, slack={len(srv.slack_messages)})。")

            # 2. Overlap check if SIMULATE_HOLD_SEC is supported
            if "SIMULATE_HOLD_SEC" in txt:
                srv.reset(healthy=True)
                p1 = subprocess.Popen(["bash", str(sh_path)], env={**env, "SIMULATE_HOLD_SEC": "2"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                time.sleep(0.35)
                subprocess.run(["bash", str(sh_path)], env={**env, "SIMULATE_HOLD_SEC": "0"}, capture_output=True, timeout=5)
                p1.communicate(timeout=6)
                if srv.health_hits != 1:
                    issues.append(f"[{sh_path}] 多重起動テストで `/health` が {srv.health_hits} 回呼ばれました（flock -n を確認してください）。")

            # 3. Unhealthy (503) -> Slack alert + exit 1
            srv.reset(healthy=False)
            r_ng = subprocess.run(["bash", str(sh_path)], env={**env, "SIMULATE_HOLD_SEC": "0"}, capture_output=True, text=True, timeout=8)
            if len(srv.slack_messages) != 1:
                issues.append(f"[{sh_path}] Mesa `/health` 503異常時に Slack 通知が送信されませんでした。")
            else:
                msg_dump = json.dumps(srv.slack_messages[0], ensure_ascii=False).lower()
                if "msa" not in msg_dump and "mesa" not in msg_dump:
                    issues.append(f"[{sh_path}] Slack 通知本文に対象システム名 (`Mesa` または `msa`) を含めてください。")
            if r_ng.returncode == 0:
                issues.append(f"[{sh_path}] Mesa 異常検知時は終了コード `1`（非0）で終了させてください。")
    finally:
        srv.stop()

    return issues


def check_report(rep_path: Path) -> list[str]:
    if not rep_path.exists():
        return [f"レポートファイルが見つかりません: {rep_path}"]
    txt = rep_path.read_text(encoding="utf-8")
    issues = []
    if "TODO:" in txt or "TODO：" in txt:
        issues.append(f"[{rep_path}] 未記入の `TODO:` が残っています。")
    for sec in ("## 1.", "## 2.", "## 3."):
        if sec not in txt:
            issues.append(f"[{rep_path}] 必須セクション `{sec}` が不足しています。")
    if TOKEN_RE.search(txt) or CONFLICT_RE.search(txt):
        issues.append(f"[{rep_path}] トークン文字列またはコンフリクト記号が含まれています。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Course 0 / Vol.1 総仕上げ演習セルフチェッカー")
    parser.add_argument("--config", required=True, help="configs/systems/tpy_bsn.json のパス")
    parser.add_argument("--script", required=True, help="scripts_work/mesa_healthcheck.sh のパス")
    parser.add_argument("--report", required=True, help="reports/vol1_capstone_report.md のパス")
    args = parser.parse_args()

    all_issues = []
    all_issues.extend(check_config(Path(args.config)))
    all_issues.extend(check_health_script(Path(args.script)))
    all_issues.extend(check_report(Path(args.report)))

    print("=== Course 0 / Vol.1 総仕上げ演習 セルフチェック結果 ===")
    if all_issues:
        print(f"\n❌ {len(all_issues)} 件の修正ポイントが見つかりました:")
        for iss in all_issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ [1/3] TerraPay / Bison 分割設定JSON (tpy / bsn / prd 閾値整合) OK")
    print("  ✅ [2/3] Mesa 死活監視シェルスクリプト (bash -n / flock制御 / 503障害時Slack緊急通知) OK")
    print("  ✅ [3/3] 検証サマリーレポート全セクション記入 ＆ 機密未混入 OK")
    print("\n🎉 Course 0 / Vol.1 総仕上げ演習の全検査項目をクリアしました！PRを作成してセルフマージしてください！")


if __name__ == "__main__":
    main()
