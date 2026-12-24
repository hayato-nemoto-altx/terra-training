# 第1コマ：Mesa Engine 停止・Caldera レプリケーション遅延・Gale DLQ 滞留の自己監視実装（約35分）

いよいよ最終巻の実践スタートです！
第1コマでは、座学①で学んだ「見張り番自身を見張る仕組み（Platform Self-Monitoring）」として、統合監視基盤の4大内部異常（**① `Mesa` Engine ハートビート途絶、② `Caldera` レプリケーション遅延、③ `Gale` DLQ メッセージ滞留、④ `Raven` 外部通知失敗残存**）を監視し、`Mesa` を経由せず **独立した運用 Slack（`#monitoring-alert`）へ直接緊急アラートを飛ばす Watchdog スクリプト** を完成させます！

---

## Step 1. 作業ブランチを切り、壊れた初期 Watchdog の弱点を確認する

`vol2-production-triage-and-inquiries` 直下にいることを確認してブランチを作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/c5vol2-platform-self-watchdog

mkdir -p watchdog_work
cp 05_playground/scripts/self_watchdog_starter.py watchdog_work/mesa_self_watchdog.py
```

まずはコピー直後のスターターに対して、自己監視テストハーネスを実行してみましょう！

```bash
python3 05_playground/scripts/test_self_watchdog.py   --watchdog watchdog_work/mesa_self_watchdog.py
```

### スターターに潜んでいた3つの致命的欠陥
1. **Web UI の `status == "ok"` しか見ていない** ため、`Mesa` 判定エンジンがデッドロックで5分間フリーズ（`engine_heartbeat_age_sec = 310`）していても「異常なし」と素通りしてしまう！
2. **`Caldera` のレプリケーション遅延（`caldera_replica_lag_sec`）、`Gale` の DLQ 滞留（`gale_dlq_messages`）、`Raven` の通知失敗（`raven_failed_incidents`）が未チェック** になっている。
3. **循環依存バグ**：異常を見つけたときに `Mesa` 自身の `/ingest` URL へ通知しようとしている（`Mesa` が止まっているときに `Mesa` へ送っても誰にも届きません！）。

---

## Step 2. 4大内部異常チェックと独立バイパス Slack 通知を備えた Watchdog を実装する

VS Code で `watchdog_work/mesa_self_watchdog.py` を開き、以下の基準で判定して **`DIRECT_SLACK_WEBHOOK_URL`（独立経路）** へ直接緊急ペイロードを POST する実装に書き換えて保存しましょう。

* **異常判定しきい値（1つでも該当したら異常リストに追加して即時 Slack 直送）**：
  1. `engine_heartbeat_age_sec > 60`（`Mesa` 判定エンジンのポーリング停止／ハング）
  2. `caldera_replica_lag_sec >= 30`（`Caldera` Primary ➔ Replica 同期遅延）
  3. `gale_dlq_messages > 0`（`Gale` デッドレターキューへの毒メッセージ隔離発生）
  4. `raven_failed_incidents > 0`（`Raven` 外部チケット起票／架電 API 連携エラー発生）

```python
#!/usr/bin/env python3
"""Mesa / Caldera / Gale / Raven 統合監視基盤 自己監視 Watchdog (循環依存を避け直接 Slack へ発報)"""
import json
import os
import urllib.request


def evaluate_platform_health(metrics_snapshot: dict) -> list[str]:
    """基盤内部メトリクスを検査し、検知した異常メッセージのリストを返す（正常時は空リスト）"""
    anomalies = []

    hb_age = float(metrics_snapshot.get("engine_heartbeat_age_sec", 9999))
    if hb_age > 60:
        anomalies.append(f"Mesa Engine ハートビート途絶 ({hb_age:.0f}秒経過 > 閾値60秒: msa-prd-eng01 ハングの疑い)")

    rep_lag = float(metrics_snapshot.get("caldera_replica_lag_sec", 0))
    if rep_lag >= 30:
        anomalies.append(f"Caldera DB レプリケーション遅延 ({rep_lag:.1f}秒 >= 閾値30秒: cld-prd-db02 同期確認要)")

    dlq_cnt = int(metrics_snapshot.get("gale_dlq_messages", 0))
    if dlq_cnt > 0:
        anomalies.append(f"Gale DLQ 未処理メッセージ滞留 ({dlq_cnt}件 > 0: パース失敗イベントの隔離を確認してください)")

    raven_fail = int(metrics_snapshot.get("raven_failed_incidents", 0))
    if raven_fail > 0:
        anomalies.append(f"Raven 外部通知・起票失敗残存 ({raven_fail}件 > 0: 顧客Redmine/Backlog API疎通を確認してください)")

    return anomalies


def run_watchdog_check(metrics_snapshot: dict) -> dict:
    """異常検知時は Mesa (/ingest) をバイパスし、独立した運用 Slack (#monitoring-alert) へ直接通知する"""
    slack_url = os.environ["DIRECT_SLACK_WEBHOOK_URL"]
    if "/ingest" in slack_url:
        raise ValueError("Circular dependency detected: self-watchdog must NOT send alerts through Mesa /ingest!")

    anomalies = evaluate_platform_health(metrics_snapshot)
    if not anomalies:
        return {"healthy": True, "anomalies": [], "notified": False}

    bullet_text = "
".join(f"・{a}" for a in anomalies)
    slack_payload = {
        "channel": "#monitoring-alert",
        "username": "terra-platform-self-watchdog",
        "text": (
            "🚨 [CRITICAL][prd][SELF-MONITOR] 統合監視基盤 (msa/cld/gal/rvn) 自身の内部異常を検知しました！ (@platform-ops)
"
            f"{bullet_text}"
        ),
    }

    req = urllib.request.Request(
        slack_url,
        data=json.dumps(slack_payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        if resp.status not in (200, 202):
            raise RuntimeError(f"Direct Slack webhook returned HTTP {resp.status}")

    return {"healthy": False, "anomalies": anomalies, "notified": True}
```

---

## Step 3. 全5シナリオ（正常時静観 ＋ 4大異常の独立経路発報）テストを通して PR マージ！

```bash
python3 05_playground/scripts/test_self_watchdog.py   --watchdog watchdog_work/mesa_self_watchdog.py
```

**`🎉 全5シナリオ合格！監視基盤のサイレント死を防ぐ独立 Watchdog が完成しました！`** と表示されたら、コミット＆PRセルフマージを行います。

```bash
git status
git add watchdog_work/mesa_self_watchdog.py
git commit -m "Course 5 Vol.2 第1コマ：監視基盤の4大内部異常を独立Slack経路へ発報する自己監視Watchdogを実装"
git push -u origin feature/c5vol2-platform-self-watchdog
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
