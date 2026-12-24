#!/usr/bin/env python3
"""第2コマ用：Caldera Primary (db01) -> Replica (db02) 昇格フェイルオーバー・DNS TTL・Split-Brain 検証シミュレータ"""
import argparse
import json
from pathlib import Path


def evaluate_failover_config(cfg_path: Path, verbose: bool = True) -> list[str]:
    if not cfg_path.exists():
        return [f"設定ファイルが見つかりません: {cfg_path}"]
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    ep_type = cfg.get("target_connect_endpoint_type", "")
    writer_ep = str(cfg.get("writer_endpoint", ""))
    ttl = int(cfg.get("dns_cache_ttl_seconds", 300))
    conn_to = int(cfg.get("connect_timeout_seconds", 30))
    retries = int(cfg.get("max_reconnect_retries", 0))
    ro_guard = bool(cfg.get("enforce_read_only_on_demote", False))
    recycle_ro = bool(cfg.get("recycle_pool_on_readonly_error", False))

    # Simulate 30 seconds of traffic (1 write/sec), failover triggered at t=10s (db01 demoted, db02 promoted at t=11.5s)
    primary_db01_writes = 0
    promoted_db02_writes = 0
    split_brain_writes = 0
    failed_writes = 0

    for t in range(30):
        if t < 10:
            primary_db01_writes += 1
            continue

        # After t >= 10, db02 becomes the true Writer after 1.5s engine promotion
        if ep_type != "cluster_writer_endpoint" or ".cluster-" not in writer_ep:
            # App hardcoded to db01 instance endpoint!
            if not ro_guard:
                split_brain_writes += 1
            else:
                failed_writes += 1
            continue

        # Using cluster writer endpoint: client sees old DNS for `ttl` seconds unless recycled on read_only error
        stale_window = 1 if (ro_guard and recycle_ro and ttl <= 5) else ttl
        if (t - 10) < stale_window:
            if not ro_guard:
                split_brain_writes += 1
            elif retries >= 3 and conn_to <= 5 and recycle_ro:
                promoted_db02_writes += 1
            else:
                failed_writes += 1
        else:
            promoted_db02_writes += 1

    est_rto_sec = 1.5 + min(ttl, 2 if recycle_ro else ttl) + (0 if conn_to <= 3 else conn_to)

    if verbose:
        print(f"=== Caldera HA Replica 昇格フェイルオーバーシミュレーション ({cfg.get('cluster_name')}) ===")
        print(f"  ・接続先種別               : {ep_type} ({writer_ep})")
        print(f"  ・旧Primary正常書込 (0-9s) : {primary_db01_writes} 件")
        print(f"  ・新Primary昇格後書込      : {promoted_db02_writes} 件")
        print(f"  ・Split-Brain 誤書込       : {split_brain_writes} 件")
        print(f"  ・ロスト（失敗）リクエスト : {failed_writes} 件")
        print(f"  ・推定切り替え復旧時間(RTO): {est_rto_sec:.1f} 秒")

    issues = []
    if ep_type != "cluster_writer_endpoint" or ".cluster-" not in writer_ep:
        issues.append("個別インスタンス直指定ではなく、`cluster_writer_endpoint`（`.cluster-` を含む Writer エンドポイント）を指定してください。")
    if ttl > 5:
        issues.append(f"`dns_cache_ttl_seconds` ({ttl}秒) が長すぎます。昇格追従のため `1`〜`5` 秒以下に設定してください。")
    if conn_to > 5:
        issues.append(f"`connect_timeout_seconds` ({conn_to}秒) が長すぎます。`2`〜`5` 秒以下に設定してください。")
    if retries < 3:
        issues.append("瞬断吸収のため `max_reconnect_retries` は `3` 回以上に設定してください。")
    if not ro_guard:
        issues.append("Split-Brain を防止するため `enforce_read_only_on_demote: true` を設定してください。")
    if not recycle_ro:
        issues.append("旧 Writer からの Read-Only エラー時に即座にプールを張り直す `recycle_pool_on_readonly_error: true` を有効にしてください。")
    if split_brain_writes > 0 or failed_writes > 0:
        issues.append(f"フェイルオーバー中に Split-Brain ({split_brain_writes}件) または書込失敗 ({failed_writes}件) が発生しました。")

    if verbose:
        if issues:
            print(f"\n❌ FAIL ({len(issues)} 件のHA設計リスク):")
            for iss in issues:
                print(f"  ・{iss}")
        else:
            print("\n✅ PASS (Split-Brain 0件・高速RTOでの安全な Primary ➔ Replica 切り替え設定です！)")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Simulate Aurora MySQL Primary -> Replica Failover")
    parser.add_argument("--config", required=True, help="db_work/caldera_failover_config.json")
    args = parser.parse_args()

    issues = evaluate_failover_config(Path(args.config), verbose=True)
    if issues:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
