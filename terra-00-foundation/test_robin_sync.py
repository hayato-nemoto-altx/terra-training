#!/usr/bin/env python3
"""第5コマ用：Robin 定期連携スクリプト (robin_sync.sh) の3シナリオ自動テストハーネス"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time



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


class MockRobinServer:
    def __init__(self):
        self.dd_fail_mode = False
        self.dd_events = []
        self.slack_alerts = []
        self._lock = threading.Lock()

        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8") or "{}"
                try:
                    body = json.loads(raw)
                except json.JSONDecodeError:
                    body = {"_raw": raw}

                if self.path == "/api/v1/events":
                    if outer.dd_fail_mode:
                        self.send_response(503)
                        self.end_headers()
                        self.wfile.write(b'{"error":"Datadog API Service Unavailable"}')
                        return
                    with outer._lock:
                        outer.dd_events.append(body)
                    self.send_response(202)
                    self.end_headers()
                    self.wfile.write(b'{"status":"ok"}')
                elif self.path == "/slack/monitoring-alert":
                    with outer._lock:
                        outer.slack_alerts.append(body)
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

    def reset(self, dd_fail: bool = False):
        with self._lock:
            self.dd_fail_mode = dd_fail
            self.dd_events.clear()
            self.slack_alerts.clear()


def test_robin_script(script_path: Path) -> list[str]:
    if not script_path.exists():
        return [f"スクリプトが見つかりません: {script_path}"]

    syn = subprocess.run(["bash", "-n", str(script_path)], capture_output=True, text=True)
    if syn.returncode != 0:
        return [f"Bash構文エラー (bash -n): {syn.stderr.strip()}"]

    txt = script_path.read_text(encoding="utf-8")
    issues = []
    if "set -euo pipefail" not in txt:
        issues.append("先頭に `set -euo pipefail` が記述されていません。")
    if "flock" not in txt:
        issues.append("`flock` による多重起動防止ロックが実装されていません。")

    srv = MockRobinServer()
    srv.start()
    dd_url = f"http://127.0.0.1:{srv.port}/api/v1/events"
    slack_url = f"http://127.0.0.1:{srv.port}/slack/monitoring-alert"

    try:
        with tempfile.TemporaryDirectory() as tmpd:
            lock_file = str(Path(tmpd) / "robin_test.lock")
            base_env = {
                **os.environ,
                "DD_EVENTS_URL": dd_url,
                "SLACK_WEBHOOK_URL": slack_url,
                "ROBIN_LOCK_FILE": lock_file,
                "TARGET_TENANT": "terramart",
                "TARGET_ENV": "prd",
            }
            base_env = _inject_curl_shim_if_missing(Path(tmpd), base_env)

            # Scenario 1: Normal sync
            srv.reset(dd_fail=False)
            r1 = subprocess.run(["bash", str(script_path)], env={**base_env, "SIMULATE_HOLD_SEC": "0"}, capture_output=True, text=True, timeout=10)
            if r1.returncode != 0 or len(srv.dd_events) != 1 or len(srv.slack_alerts) != 0:
                issues.append(
                    f"[シナリオ1: 正常系] 期待通りに送信されませんでした (exit={r1.returncode}, dd_events={len(srv.dd_events)}, slack={len(srv.slack_alerts)})"
                )
            else:
                tags = srv.dd_events[0].get("tags", [])
                if "sys_code:rbn" not in tags:
                    issues.append(f"[シナリオ1: 正常系] 送信イベントの tags に `sys_code:rbn` が含まれていません (tags={tags})。")

            # Scenario 2: Concurrent launch (flock -n test)
            srv.reset(dd_fail=False)
            p_first = subprocess.Popen(["bash", str(script_path)], env={**base_env, "SIMULATE_HOLD_SEC": "2"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            time.sleep(0.35)
            r_second = subprocess.run(["bash", str(script_path)], env={**base_env, "SIMULATE_HOLD_SEC": "0"}, capture_output=True, text=True, timeout=5)
            p_first.communicate(timeout=6)
            if len(srv.dd_events) != 1:
                issues.append(
                    f"[シナリオ2: 多重起動防止] 同時起動時にイベントが {len(srv.dd_events)} 回送信されました（`flock -n` で1回のみ送信・2個目はスキップさせてください）。"
                )

            # Scenario 3: Datadog API 503 failure -> Slack fallback + non-zero exit
            srv.reset(dd_fail=True)
            r3 = subprocess.run(["bash", str(script_path)], env={**base_env, "SIMULATE_HOLD_SEC": "0"}, capture_output=True, text=True, timeout=10)
            if len(srv.slack_alerts) != 1:
                issues.append(
                    f"[シナリオ3: API障害時退避] Datadog API 503 エラー時に Slack フォールバック通知が届いていません (slack_count={len(srv.slack_alerts)})。"
                )
            if r3.returncode == 0:
                issues.append("[シナリオ3: API障害時退避] フォールバック送信後は異常終了を検知できるよう `exit 1`（非0）で終了させてください。")
    finally:
        srv.stop()

    return issues


def main():
    parser = argparse.ArgumentParser(description="Robin 定期連携シェルスクリプト検証ハーネス")
    parser.add_argument("--script", required=True, help="検査対象のシェルスクリプトパス")
    args = parser.parse_args()

    issues = test_robin_script(Path(args.script))
    print(f"=== Robin 定期連携スクリプト自動検証 ({args.script}) ===")
    if issues:
        print(f"\n❌ {len(issues)} 件の不合格項目があります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ シナリオ1（正常系）：Datadog Custom Events 送信＆共通タグ(sys_code:rbn)付与 PASS")
    print("  ✅ シナリオ2（多重起動テスト）：flock -n による同時実行スキップ・重複送信防止 PASS")
    print("  ✅ シナリオ3（Datadog API 503障害）：Slack (#monitoring-alert) 緊急退避通知＆異常終了コード返却 PASS")
    print("\n🎉 全3シナリオ合格！本番の cron に安心して配備できる堅牢なスクリプトです！")


if __name__ == "__main__":
    main()
