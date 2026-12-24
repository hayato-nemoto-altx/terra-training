# 第7コマ：Robin からの Custom Events / Metrics 送信と Zenith 埋め込み用 Dashboard 構築（約40分）

全体構成図のカラム④にある統合ダッシュボード基盤 **`Zenith`（`znt`）** は、各テナント（`TerraMart` や `TerraPay`）の担当者向けに現在のシステム健全性をひと目で示すステータスポータルです。
第7コマでは、毎分連携ワーカー **`Robin`（`rbn`）** から Datadog API へ **Custom Events（同期イベント・障害報）** と **Custom Metrics（`Mesa` の未処理キュー滞留件数など）** を送信し、それらを一画面に統合した **`Zenith` 埋め込み用 Dashboard JSON** を設計します！

---

## Step 1. 作業ブランチを切り、`Robin` から Custom Events ＆ Custom Metrics を送信する

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol1-robin-zenith-dashboard
```

同梱の `send_robin_custom_events.py` は、`Mesa` サーバ上で毎分動く `Robin`（`sys_code:rbn`）として、Datadog の `/api/v1/events` と `/api/v2/series` へ稼働ステータスイベントとカスタムメトリクス（`terra.mesa.unprocessed_events`, `terra.robin.sync_latency_ms`）を送信します。実行してみましょう！

```bash
set -a && source .env && set +a

# 実トライアル環境へ送信する場合（オフライン環境の方は末尾に --offline を追加）
python3 05_playground/scripts/send_robin_custom_events.py   --tenant terramart   --env prd
```
> *(※実トライアル環境へ送信した方は、Datadog Web 画面の `Events ➔ Explorer` で `sys_code:rbn` を検索すると今送った `[Robin]` イベントが表示され、`Metrics ➔ Summary` で `terra.mesa.unprocessed_events` が登録されていることを確認できます！)*

---

## Step 2. `Zenith` 埋め込み用 統合ダッシュボード JSON を構築する

テナントをプルダウンひとつで切り替えられる **テンプレート変数（`$tenant`, `$env`）** と、**①時系列メトリクス（エラー数＋`Mesa` 未処理キュー＋`Robin` イベントマーカー重ね合わせ）、②現在値（Query Value）、③`Robin` イベントストリーム** の3ウィジェットを備えた `dashboards/zenith_terramart_status.json` を作成します。

```bash
mkdir -p dashboards
cat << 'EOF' > dashboards/zenith_terramart_status.json
{
  "title": "[Zenith Portal] Terra Tenant Integrated Status Dashboard",
  "description": "Zenith (znt) ポータル埋め込み用：テナント別エラー推移・Mesa未処理キュー・Robin定期イベント統合画面",
  "layout_type": "ordered",
  "template_variables": [
    {
      "name": "tenant",
      "prefix": "tenant",
      "available_values": ["terramart", "terrapay", "atlascargo", "meridiantravel"],
      "default": "terramart"
    },
    {
      "name": "env",
      "prefix": "env",
      "available_values": ["prd", "stg", "dev"],
      "default": "prd"
    }
  ],
  "widgets": [
    {
      "definition": {
        "title": "Mesa 未処理イベント滞留数 (terra.mesa.unprocessed_events) ＆ Robin イベント重ね合わせ",
        "type": "timeseries",
        "requests": [
          {
            "q": "avg:terra.mesa.unprocessed_events{$tenant,$env} by {sys_code}",
            "display_type": "line"
          }
        ],
        "events": [
          {
            "q": "tags:sys_code:rbn,$tenant,$env"
          }
        ]
      }
    },
    {
      "definition": {
        "title": "Robin 定期連携レイテンシ (ms)",
        "type": "query_value",
        "autoscale": true,
        "precision": 1,
        "requests": [
          {
            "q": "avg:terra.robin.sync_latency_ms{$tenant,$env}",
            "aggregator": "last"
          }
        ]
      }
    },
    {
      "definition": {
        "title": "Robin 定期ステータス連携 ＆ Zenith コンテンツ障害報ストリーム",
        "type": "event_stream",
        "query": "tags:sys_code:rbn,$tenant,$env",
        "event_size": "s"
      }
    }
  ]
}
EOF
```

---

## Step 3. ダッシュボード設計リンターで検証して PR セルフマージする

作成した JSON が Datadog Dashboard スキーマ（テンプレート変数 `$tenant` / `$env` の動的バインド、`Robin` カスタムメトリクス＆イベント参照）を満たしているか検査します。
（実トライアル環境でも `Dashboards ➔ New Dashboard ➔ 右上歯車アイコン ➔ Import Dashboard JSON` からこのファイルをそのまま読み込んで画面表示できます！）

```bash
python3 05_playground/scripts/inspect_zenith_dashboard.py   --dashboard dashboards/zenith_terramart_status.json
```

`✅ PASS` を確認したら、コミット＆プッシュして PR セルフマージを行います（このダッシュボードファイルは第8コマの総仕上げおよび次巻の Terraform 化でも活用します！）。

```bash
git status
git add dashboards/zenith_terramart_status.json
git commit -m "Course 2 Vol.1 第7コマ：Robin Custom Events 連携と Zenith 埋め込み用 Dashboard を構築"
git push -u origin feature/c2vol1-robin-zenith-dashboard
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
