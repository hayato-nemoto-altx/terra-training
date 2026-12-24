#!/usr/bin/env python3
"""第1コマ用：統合監視基盤 自己監視 Watchdog の5シナリオ実動検証ハーネス"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import os
from pathlib import Path
import threading


class DirectSlackSink:
    def __init__(self):
        self.messages: list[dict] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                if self.path == "/slack/monitoring-alert":
                    outer.messages.append(body)
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b'{"ok":true}')
                else:
                    self.send_response(503)
                    self.end_headers()

            def log_message(self, fmt, *args):
                return

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        self.httpd.shutdown()


def verify_watchdog(wd_path: Path) -> list[str]:
    if not wd_path.exists():
        return [f"Watchdog スクリプトが見つかりません: {wd_path}"]
    spec = importlib.util.spec_from_file_location("student_self_wd", str(wd_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    sink = DirectSlackSink()
    old_env = dict(os.environ)
    os.environ["DIRECT_SLACK_WEBHOOK_URL"] = f"http://127.0.0.1:{sink.port}/slack/monitoring-alert"
    os.environ["MESA_SELF_INGEST_URL"] = f"http://127.0.0.1:{sink.port}/ingest"

    healthy_base = {
        "web_ui_status": "ok",
        "engine_heartbeat_age_sec": 12,
        "caldera_replica_lag_sec": 1.4,
        "gale_dlq_messages": 0,
        "raven_failed_incidents": 0,
    }

    issues = []
    try:
        # 1. All healthy -> 0 alerts
        sink.messages.clear()
        r_ok = mod.run_watchdog_check(healthy_base)
        if not r_ok.get("healthy") or len(sink.messages) != 0:
            issues.append("[シナリオ1: 正常稼働時] 誤発報が発生しました。")

        # 2. Mesa Engine hung (Web UI still 'ok', heartbeat 185s old!)
        for label, override in [
            ("シナリオ2: Mesa Engine ハング停止", {"engine_heartbeat_age_sec": 185}),
            ("シナリオ3: Caldera レプリカ同期遅延", {"caldera_replica_lag_sec": 47.5}),
            ("シナリオ4: Gale DLQ メッセージ滞留", {"gale_dlq_messages": 2}),
            ("シナリオ5: Raven 外部起票失敗残存", {"raven_failed_incidents": 4}),
        ]:
            sink.messages.clear()
            try:
                res = mod.run_watchdog_check({**healthy_base, **override})
            except Exception as exc:
                issues.append(f"[{label}] 実行時エラー（循環依存 URL への送信等を確認してください）: {exc}")
                continue
            if res.get("healthy") or len(sink.messages) != 1:
                issues.append(f"[{label}] 異常が検知されないか、独立 Slack エンドポイント (`DIRECT_SLACK_WEBHOOK_URL`) に通知が届きませんでした。")
    finally:
        os.environ.clear()
        os.environ.update(old_env)
        sink.stop()

    return issues


def main():
    parser = argparse.ArgumentParser(description="Test Platform Self-Monitoring Watchdog")
    parser.add_argument("--watchdog", required=True, help="watchdog_work/mesa_self_watchdog.py")
    args = parser.parse_args()

    issues = verify_watchdog(Path(args.watchdog))
    print(f"=== 監視基盤 自己監視 Watchdog 検証 ({args.watchdog}) ===")
    if issues:
        print(f"\n❌ FAIL ({len(issues)} 件の不合格項目):")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("  ✅ シナリオ1（正常時）：誤報ゼロ OK")
    print("  ✅ シナリオ2（Mesa Engine ハング）：Web UI 200 でもハートビート鮮度(>60s)で検知 ＆ Slack 直送 OK")
    print("  ✅ シナリオ3（Caldera レプリカ遅延）：30秒以上の同期遅延検知 ＆ Slack 直送 OK")
    print("  ✅ シナリオ4（Gale DLQ 滞留）：1件以上の毒メッセージ隔離検知 ＆ Slack 直送 OK")
    print("  ✅ シナリオ5（Raven 通知失敗）：FAILED 残存検知 ＆ 循環依存回避 OK")
    print("\n🎉 全5シナリオ合格！監視基盤のサイレント死を防ぐ独立 Watchdog が完成しました！")


if __name__ == "__main__":
    main()
