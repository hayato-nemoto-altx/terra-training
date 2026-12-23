#!/usr/bin/env python3
"""第4コマ用：模擬Linuxサーバ障害（巨大未ローテートログ＋ポート18090孤児プロセス＋設定ミス）の生成と復旧検証ツール"""
import argparse
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time

LAB_DIR = Path("tmp_out/triage_lab")
LOG_DIR = LAB_DIR / "logs"
PID_FILE = LAB_DIR / "rogue_holder.pid"
CONF_PATH = Path("triage_work/worker.conf")
WORKER_SH = Path("05_playground/triage_lab/broken_mesa_worker.sh")


def stop_existing_rogue():
    if PID_FILE.exists():
        try:
            pid = int(PID_FILE.read_text(encoding="utf-8").strip())
            os.kill(pid, signal.SIGTERM)
            time.sleep(0.2)
        except Exception:
            pass
        PID_FILE.unlink(missing_ok=True)


def run_rogue_holder(port: int):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port))
    srv.listen(5)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        srv.close()


def init_lab():
    stop_existing_rogue()
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    CONF_PATH.parent.mkdir(parents=True, exist_ok=True)

    # 1. Create bloated 15MB unrotated debug log
    bloated = LOG_DIR / "debug_trace_unrotated.log"
    line = "[2026-12-23T01:00:00Z][DEBUG][msa] verbose payload dump " + ("X" * 180) + "\n"
    chunk = (line * 1024).encode("utf-8")
    with open(bloated, "wb") as f:
        for _ in range(64):  # ~15 MB
            f.write(chunk)

    # Normal small error log with clues
    (LOG_DIR / "worker_error.log").write_text(
        "[2026-12-23T02:10:01Z] INFO  Starting msa worker check...\n"
        "[2026-12-23T02:10:02Z] WARN  debug_trace_unrotated.log exceeded 10MB rotation threshold (LOG_ROTATE_ENABLED=false)\n"
        "[2026-12-23T02:10:03Z] ERROR Address already in use on 127.0.0.1:18090 (rogue_port_holder still alive)\n"
        "[2026-12-23T02:10:04Z] FATAL Connection failed to cld-stg-db01:33060 (check CALDERA_DB_PORT in triage_work/worker.conf)\n",
        encoding="utf-8",
    )

    # 2. Spawn rogue background listener on 127.0.0.1:18090
    proc = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "--rogue-port-holder", "18090"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    PID_FILE.write_text(str(proc.pid), encoding="utf-8")
    time.sleep(0.4)

    # 3. Write broken worker.conf
    CONF_PATH.write_text(
        "# Mesa Worker Configuration (Broken Starter)\n"
        "SYSTEM_NAME=mesa\n"
        "SYS_CODE=msa\n"
        "APP_ENV=invalid_env\n"
        "LISTEN_PORT=18090\n"
        "CALDERA_DB_HOST=cld-stg-db01\n"
        "CALDERA_DB_PORT=33060\n"
        "LOG_ROTATE_ENABLED=false\n",
        encoding="utf-8",
    )
    print(f"🔥 模擬Linux障害ラボを初期化しました！(孤児プロセス PID={proc.pid}, 設定={CONF_PATH})")


def verify_lab():
    issues = []
    bloated = LOG_DIR / "debug_trace_unrotated.log"
    if not bloated.exists():
        issues.append("`debug_trace_unrotated.log` が削除されています（`rm` ではなく `truncate -s 0` で0バイトファイルとして残してください）。")
    elif bloated.stat().st_size > 1024 * 1024:
        issues.append(f"`debug_trace_unrotated.log` がまだ肥大化しています ({bloated.stat().st_size} bytes)。")

    # Check port 18090 is free
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("127.0.0.1", 18090))
    except OSError:
        issues.append("ポート 18090 がまだ孤児プロセスに占有されています。")
    finally:
        s.close()

    res = subprocess.run(["bash", str(WORKER_SH)], capture_output=True, text=True)
    if res.returncode != 0:
        issues.append(f"ワーカー起動スクリプトが失敗しました: {res.stderr.strip()}")

    if issues:
        print("❌ まだ解消されていない障害原因があります:")
        for i in issues:
            print(f"  ・{i}")
        raise SystemExit(1)

    PID_FILE.unlink(missing_ok=True)
    print(res.stdout.strip())
    print("✅ Linux障害ラボ 全3原因の解消とワーカー正常稼働を確認しました！")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--rogue-port-holder", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.rogue_port_holder:
        run_rogue_holder(args.rogue_port_holder)
    elif args.init:
        init_lab()
    elif args.verify:
        verify_lab()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
