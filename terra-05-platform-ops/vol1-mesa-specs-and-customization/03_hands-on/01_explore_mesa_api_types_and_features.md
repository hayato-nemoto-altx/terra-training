# 第1コマ：Mesa の API 種別（Datadog / Zabbix / Public / 遠隔メール）と機能一覧の動作確認（約35分）

いよいよ最終コース Course 5 の実践ハンズオン開始です！
基盤技術チーム（`@platform-ops`）でシステムを改修したり他部署からの問い合わせに答えたりするには、まず中核監視基盤 **`Mesa`（`msa`）** が「どんな入力を受け付け、内部でどう状態遷移させているか」を自分の手で動かして正確に掴む必要があります。

第1コマでは、模擬商用 `Mesa` パイプラインに対して全4種の `api_type` と境界シナリオ（重複連発・計画メンテ中・非本番 `stg`・復旧 `resolve`）を流し込み、2層DB `Caldera`（`event_db.raw_events` と `core_db.incidents`）の変化を観察して **`Mesa` 仕様マトリクス台帳** を完成させます！

---

## Step 1. 作業ブランチを切り、全4種 `api_type` ＆ 5大機能デモを実行する

`vol1-mesa-specs-and-customization` 直下にいることを確認してブランチを作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/c5vol1-mesa-specs-catalog
```

まずは `05_playground/mesa_app/ingest_api.py`（取込AP）と `05_playground/mesa_app/judge_engine.py`（判定エンジン）を VS Code で開いてざっと構造を眺めたあと、以下の動作確認シミュレーションを実行してみましょう！

```bash
python3 05_playground/scripts/test_mesa_pipeline.py --mode explore
```

### 実行出力から確認できる `Mesa` の実動作
ターミナルに出力された `event_db.raw_events`（生取込7件）と `core_db.incidents`（集約後インシデント）の対比テーブルをじっくり観察してください！

1. **4種の `api_type` すべてが共通スキーマへ正規化**：
   - `datadog_webhook`（`TerraMart` `Bison`）、`zabbix_action`（`AtlasCargo`）、`cloud_public_api`（`MeridianTravel`）、`remote_mail`（`VeritasMedia`）の4経路すべてが `event_db` に記録される。
2. **フラッピング重複抑止（Deduplication）**：
   - 同一 `dedup_key` で2発目の `Bison` Critical アラートが届いた際、新規インシデントは作られず既存レコードの **`occurrence_count` が `1 ➔ 2` に加算** された。
3. **計画メンテナンス静観（Maintenance Suppression）**：
   - 静観ウィンドウ登録中のホストから届いたイベントは、`core_db` へ昇格せず `event_db.ingest_state = 'SUPPRESSED'` で安全に終了した。
4. **環境ガード（Non-Prod Auto-Call Guard）**：
   - `env: "stg"` で `severity: "critical"` のイベントは、インシデント記録はされるが **`auto_call`（夜間電話架電）は強制的に `false`** に抑止された。
5. **復旧クローズ（Resolution Lifecycle）**：
   - `status: "resolve"` が届くと、対応するオープン中インシデントが `incident_status = 'RESOLVED'` に遷移した。
6. **★そして見つかった現行エンジンの課題（第5コマへの伏線！）**：
   - 出力の最後（Event #7）を見てください！`AtlasCargo` で最初に `warning`（`auto_call: false`）としてオープンしていたインシデントに対し、数分後に事態が悪化して同一 `dedup_key` で **`critical`** が届いたのに、現行コードは単なる重複とみなして **`severity: "warning"` のまま握りつぶしてしまいました**（第5コマでこのバグを改修します！）。

---

## Step 2. 確認した `Mesa` API種別＆機能仕様カタログを JSON 台帳として整備する

今自分の目で確認した仕様を、今後の問い合わせ対応（Vol.2）でも即参照できる仕様マトリクス `configs/mesa_feature_matrix.json` として作成します。

```bash
mkdir -p configs
cat << 'EOF' > configs/mesa_feature_matrix.json
{
  "platform_name": "Mesa Integrated Monitoring Core",
  "sys_code": "msa",
  "supported_api_types": [
    {
      "api_type": "datadog_webhook",
      "required_ua_prefix": "Datadog/",
      "typical_sources": ["TerraMart dedicated Datadog", "MSP multi-tenant Datadog"]
    },
    {
      "api_type": "zabbix_action",
      "required_ua_prefix": "Terra-Zabbix-Sender/",
      "typical_sources": ["Zabbix Server custom alertscripts"]
    },
    {
      "api_type": "cloud_public_api",
      "required_ua_prefix": "Google-Alerts/",
      "typical_sources": ["GCP Cloud Monitoring", "AWS CloudWatch SNS via Strata Public API"]
    },
    {
      "api_type": "remote_mail",
      "required_ua_prefix": "Terra-Falcon-Relay/",
      "typical_sources": ["Agentless alert emails via Gale S3/SQS & Falcon Lambda"]
    }
  ],
  "core_engine_behaviors": {
    "two_tier_tables": ["event_db.raw_events", "core_db.incidents"],
    "auto_call_allowed_envs": ["prd"],
    "auto_call_allowed_severities": ["critical"],
    "maintenance_match_raw_state": "SUPPRESSED",
    "dedup_increments_column": "occurrence_count",
    "known_limitation_to_fix_in_lesson5": "warning_to_critical_escalation_currently_suppressed"
  }
}
EOF

python3 05_playground/scripts/test_mesa_pipeline.py   --mode verify-catalog   --catalog configs/mesa_feature_matrix.json
```

`✅ PASS` が表示されたら、コミット＆プッシュして PR セルフマージを行います。

```bash
git status
git add configs/mesa_feature_matrix.json
git commit -m "Course 5 Vol.1 第1コマ：Mesa 全4種API種別と5大判定仕様カタログを整備"
git push -u origin feature/c5vol1-mesa-specs-catalog
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
