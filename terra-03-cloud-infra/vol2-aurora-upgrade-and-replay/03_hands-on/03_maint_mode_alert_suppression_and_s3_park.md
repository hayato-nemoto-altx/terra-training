# 第3コマ：DBメンテ中のアラート回避（静観制御）と Gale S3 バケットへの受信イベント退避（約40分）

メジャーバージョンアップ作業中（数分〜十数分間）、もし `Caldera` DB への書き込みを完全に止めている間に顧客システムや `TerraMart` で重大障害が発生したらどうなるでしょうか？
アプリ内リトライ（数秒）だけでは吸収しきれずアラートを取りこぼしてしまいます。さらに、計画作業中なのに「`Mesa` から `Caldera` DB に繋がらない！」という自己監視アラートが夜間当番（`Raven`）へ誤発報するのも防がなければなりません。

第3コマでは、① **DBメンテ対象だけに絞った静観（アラート回避）設定** と、② **`DB_MAINT_MODE=true` の間は `Mesa` 取込APが受信アラートを `Gale` S3 退避バケットへオブジェクト保存して欠損をゼロにする退避ハンドラ** を実装します！

---

## Step 1. 作業ブランチを切り、初期ハンドラが DB 停止時に `502` 欠損を起こす様子を確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol2-maint-s3-park

mkdir -p db_work mesa_park_work
cp 05_playground/sample_db_upgrade/maint_suppression_broad.json db_work/maint_suppression_window.json
cp 05_playground/falcon_replay/eap_park_handler_starter.py mesa_park_work/eap_park_handler.py
```

まずはコピー直後の状態で、DBメンテナンス中の動作テスト（`--phase park-only`）を実行してみましょう！

```bash
python3 05_playground/scripts/test_maint_replay_flow.py   --phase park-only   --eap-handler mesa_park_work/eap_park_handler.py   --suppression db_work/maint_suppression_window.json
```

2つの重大な問題が検出されました。
1. **静観設定（`maint_suppression_window.json`）が全テナントをミュートしている** ため、メンテと無関係な `TerraMart` 等の通常アラートまで抑制してしまっている（静観してよいのは `tenant:platform` かつ `sys_code:cld` / `msa` の DB 接続自己監視だけ！）。
2. **`eap_park_handler.py` に `DB_MAINT_MODE` 分岐がない** ため、`Caldera` DB オフライン中に届いたアラートがすべて `502 Bad Gateway` でロストしている！

---

## Step 2. DB 自己監視限定の静観ルールと、`Gale` S3 退避ロジックを実装する

まず、`db_work/maint_suppression_window.json` を開き、**`Caldera` DB メンテナンスに起因する基盤自己監視アラートだけを時間限定で回避し、顧客・事業サービスのアラート受付は100%継続する** 設定へ修正します。

```json
{
  "window_name": "Caldera Aurora MySQL 8.0 Major Upgrade Maintenance",
  "suppress_scope_tags": [
    "tenant:platform",
    "sys_code:cld",
    "env:prd"
  ],
  "suppressed_alert_codes": [
    "CALDERA_DB_CONN_REFUSED",
    "CALDERA_REPLICA_LAG_DURING_SWITCH"
  ],
  "keep_tenant_alert_ingestion_active": true,
  "enable_gale_s3_parking": true,
  "start": "2026-12-25T02:00:00Z",
  "end": "2026-12-25T03:00:00Z"
}
```

次に、`mesa_park_work/eap_park_handler.py` を開き、`maint_mode=True` のときに DB 書き込みをバイパスして **`s3_park_dir / f"parked/{env}/{event_id}.json"`** へ退避保存し、ステータス `202`（`"mode": "parked_to_s3"`）を返す処理を実装します！（※次の第4コマでここにさらに `api_type` 自動確定機能を追加します。）

```python
#!/usr/bin/env python3
"""Mesa 取込AP (msa-prd-asg-eap): 通常DB書込および DBメンテ時 Gale S3 退避ハンドラ"""
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def handle_incoming_alert(
    headers: dict[str, str],
    raw_payload: dict,
    *,
    maint_mode: bool,
    caldera_db_online: bool,
    s3_park_dir: Path,
    caldera_event_db: dict[str, dict],
) -> tuple[int, dict]:
    """
    - maint_mode=True の場合: Caldera DB へはアクセスせず Gale S3 (s3_park_dir) へ JSON 退避して 202 を返す
    - maint_mode=False の場合: Caldera event_db へ event_id 冪等チェック付きで書き込む
    """
    event_id = raw_payload.get("event_id") or f"evt-{uuid.uuid4().hex[:10]}"
    env = raw_payload.get("env", "prd")

    if maint_mode:
        s3_key = f"parked/{env}/{event_id}.json"
        dest = s3_park_dir / s3_key
        dest.parent.mkdir(parents=True, exist_ok=True)
        record = {
            **raw_payload,
            "event_id": event_id,
            "env": env,
            "parked_at": now_iso(),
        }
        dest.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "
", encoding="utf-8")
        return 202, {"accepted": True, "mode": "parked_to_s3", "event_id": event_id, "s3_key": s3_key}

    if not caldera_db_online:
        return 502, {"accepted": False, "error": "CALDERA_DB_UNREACHABLE"}

    if not raw_payload.get("api_type"):
        return 400, {"accepted": False, "error": "MISSING_API_TYPE"}

    # event_id による冪等重複排除（再連携時の二重登録防止）
    if event_id in caldera_event_db:
        return 200, {"accepted": True, "mode": "duplicate_ignored", "event_id": event_id}

    caldera_event_db[event_id] = {
        **raw_payload,
        "event_id": event_id,
        "stored_at": now_iso(),
    }
    return 202, {"accepted": True, "mode": "stored_in_caldera", "event_id": event_id}
```

---

## Step 3. DB オフライン中の S3 無欠損退避テストを実行して PR マージ！

```bash
python3 05_playground/scripts/test_maint_replay_flow.py   --phase park-only   --eap-handler mesa_park_work/eap_park_handler.py   --suppression db_work/maint_suppression_window.json
```

`Caldera` DB が完全にオフラインの状態でも、飛んできたアラート全件が `202 Accepted (parked_to_s3)` として `Gale` S3 領域へ退避され、かつ自己監視誤報も適切に抑制されて `✅ PASS` となりました！

```bash
git status
git add db_work/maint_suppression_window.json mesa_park_work/eap_park_handler.py
git commit -m "Course 3 Vol.2 第3コマ：DBメンテ中の自己監視静観ルールと Gale S3 アラート退避処理を実装"
git push -u origin feature/c3vol2-maint-s3-park
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
