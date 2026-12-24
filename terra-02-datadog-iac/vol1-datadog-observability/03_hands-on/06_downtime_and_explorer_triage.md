# 第6コマ：スコープ限定 Downtime（静観設定）と Log Explorer 異常切り分け（約35分）

本番運用中に最も多いヒヤリハット事故のひとつが **「2号機（`bsn-prd-api02`）だけメンテナンスするつもりで広すぎる Downtime（静観）を入れた結果、1号機や別システムで起きた本物の本番障害まで通知ミュートしてしまった！」** という設定ミスです。

第6コマでは、①Log Explorer 相当の障害トレースログから「どの号機だけの局所障害か」を切り分け、②その号機の緊急メンテナンス用に **爆風半径（Blast Radius）を最小化した安全な Downtime 定義** を作成して影響範囲シミュレータで検証します！

---

## Step 1. 作業ブランチを切り、障害ログから「異常が偏っている特定号機」を切り分ける

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol1-scoped-downtime

mkdir -p configs
cp 05_playground/sample_data/downtime_dangerous_starter.json configs/scoped_downtime_bsn02.json
```

まずは、本番でアラートが発報した直後のログダンプ `05_playground/sample_data/explorer_incident_trace.jsonl` を、切り分け＆Downtime シミュレータ `simulate_downtime_and_triage.py` の `--triage-only` モードで集計してみましょう（Datadog の Log Explorer で `Facet: host` / `error_code` ごとに件数棒グラフを見る操作と同じです）！

```bash
python3 05_playground/scripts/simulate_downtime_and_triage.py   --logs 05_playground/sample_data/explorer_incident_trace.jsonl   --triage-only
```

### 切り分け結果の読み解き
* `bsn-prd-api01`（決済1号機）：すべて `OK_200` で正常稼働中（エラー `0件`）。
* `cht-prd-api01`（注文API）：なんと同時刻に **`DB_DEADLOCK` の本物の障害が `6件` 発生中**！
* **`bsn-prd-api02`（決済2号機）**：クライアント証明書の更新漏れによる `TLS_CERT_EXPIRED` エラーが **`15件` 集中発生** している！

つまり、今から緊急証明書差し替えメンテナンスを行うために静観（Downtime）すべき対象は **`bsn-prd-api02` ただ1台だけ** であり、`cht-prd-api01` の `DB_DEADLOCK` アラートは絶対に鳴らさなければなりません！

---

## Step 2. 危険な広域 Downtime スターターが起こす「巻き添え黙殺事故」を確認する

ここで、誰かが作った初期ファイル `configs/scoped_downtime_bsn02.json` をシミュレータにかけてみましょう。

```bash
python3 05_playground/scripts/simulate_downtime_and_triage.py   --logs 05_playground/sample_data/explorer_incident_trace.jsonl   --downtime configs/scoped_downtime_bsn02.json
```

**`🚨 CRITICAL ACCIDENT: scope=["env:prd"] が広すぎるため、無関係な cht-prd-api01 の本番障害まで黙殺されました！さらに end（終了時刻）が null（無期限）になっています！`** と赤信号が出ました！

---

## Step 3. 号機限定スコープ＋明確な終了時刻付きの Downtime 定義へ修正する

VS Code で `configs/scoped_downtime_bsn02.json` を開き、以下のように **`env:prd` AND `sys_code:bsn` AND `host:bsn-prd-api02` の3条件絞り込み** と **2時間の明確な `end` 時刻** を指定した安全な定義へ修正して保存しましょう。

```json
{
  "downtime_name": "Emergency TLS cert replacement on bsn-prd-api02",
  "scope": [
    "env:prd",
    "sys_code:bsn",
    "host:bsn-prd-api02"
  ],
  "monitor_tags": [
    "sys_code:bsn"
  ],
  "start": "2026-12-24T08:00:00Z",
  "end": "2026-12-24T10:00:00Z",
  "timezone": "Asia/Tokyo",
  "message": "bsn-prd-api02 のクライアント証明書緊急更新メンテのため2時間のみ静観 (@platform-ops)",
  "triage_conclusion": {
    "isolated_faulty_host": "bsn-prd-api02",
    "fault_error_code": "TLS_CERT_EXPIRED",
    "unaffected_active_incident_host": "cht-prd-api01"
  }
}
```

もう一度シミュレータを実行して検証します！

```bash
python3 05_playground/scripts/simulate_downtime_and_triage.py   --logs 05_playground/sample_data/explorer_incident_trace.jsonl   --downtime configs/scoped_downtime_bsn02.json
```

* `bsn-prd-api02` のメンテ中ノイズ：**予定通りミュート（静観）成功**
* `cht-prd-api01`（および `bsn-prd-api01`）の本番障害：**巻き添えミュートなし（正常発報維持！）**
* 終了時刻設定：**2時間（解除忘れ防止OK）**
* 総合判定：**`✅ PASS`**

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add configs/scoped_downtime_bsn02.json
git commit -m "Course 2 Vol.1 第6コマ：bsn-prd-api02 号機限定 Downtime 設計と異常号機切り分けを実施"
git push -u origin feature/c2vol1-scoped-downtime
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
