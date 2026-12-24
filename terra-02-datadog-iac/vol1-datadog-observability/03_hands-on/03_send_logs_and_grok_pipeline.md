# 第3コマ：TerraMart アプリログ送信と Grok Parser / Remapper パイプライン構築（約40分）

第3コマでは、自社EC **`TerraMart`（`tmr`）** の決済処理サービス **`Bison`（`bsn`）** が抱える「古い外部決済ゲートウェイ連携モジュールの平文テキストログ」を Datadog へ送信し、**Grok Parser と3種の Remapper（Date / Status / Service）** を使って綺麗な構造化データへ変換する Log Pipeline を構築します！（次巻 Vol.2 の第2コマでは、ここで作るパイプラインを Terraform コード化します。）

---

## Step 1. 作業ブランチを切り、変換対象のレガシー平文ログを観察する

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol1-grok-pipeline

cat 05_playground/sample_data/legacy_gateway_samples.txt
```

`legacy_gateway_samples.txt` には、以下のようなフォーマットの平文ログが6行入っています。
```text
2026-12-24T07:10:05Z [INFO] host=bsn-prd-api01 env=prd sys=bsn code=OK_200 latency=142ms msg="Payment authorized normally"
2026-12-24T07:12:19Z [ERROR] host=bsn-prd-api01 env=prd sys=bsn code=PGW_502_BAD_GATEWAY latency=4210ms msg="Upstream payment gateway returned 502"
2026-12-24T07:13:44Z [CRITICAL] host=bsn-prd-api02 env=prd sys=bsn code=DB_POOL_EXHAUSTED latency=5003ms msg="Caldera/Payment DB connection pool exhausted"
```

まずはこのログ（＋構造化 JSON ログ）を同梱の `send_datadog_logs.py` で Datadog（またはオフラインスプール）へ送信してみましょう！

```bash
set -a && source .env && set +a

# 実トライアル環境へ送信する場合（オフライン環境の方は末尾に --offline を追加）
python3 05_playground/scripts/send_datadog_logs.py   --input 05_playground/sample_data/legacy_gateway_samples.txt   --source legacy-pgw   --service bison
```

---

## Step 2. Grok Parser ＋ Remapper パイプライン定義を作成してエミュレータで100%パースさせる

もし Grok で `%{word:host}` と書いてしまうと、`bsn-prd-api01` のハイフン `-` で止まってパース失敗になります。また、`latency` を文字列ではなく **`%{integer:latency_ms}`** で抜くことで、`@latency_ms:>3000` のような数値フィルタが可能になります。

`pipelines/bison_legacy_grok.json` を作成し、Grok ルールと3つの Remapper 順序を定義しましょう！

```bash
mkdir -p pipelines
cat << 'EOF' > pipelines/bison_legacy_grok.json
{
  "pipeline_name": "TerraMart Bison Legacy Gateway Log Pipeline",
  "filter_query": "source:legacy-pgw",
  "processors": [
    {
      "type": "grok-parser",
      "name": "Parse Bison legacy gateway text format",
      "source": "message",
      "grok": {
        "support_rules": "",
        "match_rules": "bison_pgw_rule %{date("yyyy-MM-dd'T'HH:mm:ss'Z'"):log_timestamp} \[%{word:log_level}\] host=%{notSpace:host} env=%{word:env} sys=%{word:sys_code} code=%{notSpace:error_code} latency=%{integer:latency_ms}ms msg="%{data:detail_msg}""
      }
    },
    {
      "type": "date-remapper",
      "name": "Promote log_timestamp to official timestamp",
      "sources": ["log_timestamp"]
    },
    {
      "type": "status-remapper",
      "name": "Promote log_level to official log status",
      "sources": ["log_level"]
    },
    {
      "type": "service-remapper",
      "name": "Map sys_code to service attribute",
      "sources": ["sys_code"]
    }
  ]
}
EOF
```

同梱のローカル Grok ＆ パイプライン検証シミュレータを実行し、`legacy_gateway_samples.txt` の全行が1行の取りこぼしもなくパース・型変換（`latency_ms` が整数 `int` になっていること）されるかテストします！

```bash
python3 05_playground/scripts/simulate_grok_and_enrichment.py   --pipeline pipelines/bison_legacy_grok.json   --samples 05_playground/sample_data/legacy_gateway_samples.txt
```

全6行の抽出結果が表示され、**`✅ PASS: 全サンプルログの Grok パースおよび Date/Status/Service Remapper 適用が 100% 成功しました！`** と出れば大成功です！
> *(※実トライアル環境をお使いの方は、Datadog Web 画面の `Logs ➔ Pipelines ➔ + New Pipeline` で `Filter: source:legacy-pgw` のパイプラインを作り、上記 `match_rules` の1行を Grok Parser のサンプルテスト欄に貼り付けると、画面上でも緑色のチェックで全属性が抽出されるのを体験できます！)*

---

## Step 3. コミット＆プッシュして PR セルフマージする

```bash
git status
git add pipelines/bison_legacy_grok.json
git commit -m "Course 2 Vol.1 第3コマ：Bison レガシー決済GWログ用 Grok パイプライン定義を作成"
git push -u origin feature/c2vol1-grok-pipeline
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
