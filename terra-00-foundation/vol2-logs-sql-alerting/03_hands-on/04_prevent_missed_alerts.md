# 第4コマ：検知漏れを防げ！クエリ条件の落とし穴とフラッピングSQL集計（約35分）

第3コマでは「鳴りすぎる誤報」を止めましたが、逆にもっと恐ろしいのが **「本番サービスが障害で止まっているのに、アラートが1通も鳴らない検知漏れ（サイレント障害）」** です。

第4コマの前半では注文受付API **`Cheetah`（`cht`）** の監視ルールに潜む「エラーコード決め打ちの罠」を修正し、後半では大量発報時に `Mesa` / `Caldera` 側がどのように **フラッピング（重複アラート嵐）** を集約しているかをSQLで確認します。

---

## Step 1. 作業ブランチを切り、「サイレント障害」が起きている様子を確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/vol2-prevent-missed-alerts

mkdir -p monitors sql_work
cp 05_playground/sample_configs/cheetah_monitor_narrow.json monitors/cheetah_order_monitor.json
```

現在の `monitors/cheetah_order_monitor.json` を `cheetah_order_events.jsonl`（2日目の本番障害データを含むログ）に対してテストしてみましょう！

```bash
python3 05_playground/scripts/evaluate_log_monitor.py   --rule monitors/cheetah_order_monitor.json   --log 05_playground/sample_logs/cheetah_order_events.jsonl
```

### なぜ重大障害を取りこぼしたのか？
結果を見ると、誤報は `0件` ですが、**検知漏れ（Missed Incidents）が `3件` も発生して `❌ FAIL` になっています！**
VS Codeで `monitors/cheetah_order_monitor.json` を見ると、過去の障害対応後に担当者が以下の設定を書いてしまっていました。
* `"include_levels": ["ERROR"]`（これだとプロセスごと落ちる **`"FATAL"`** を取りこぼす！）
* `"include_error_codes": ["INVENTORY_API_TIMEOUT"]`（**特定のエラーコード1つにホワイトリスト決め打ち** しているため、新しく発生した `DB_DEADLOCK` や `REDIS_CONN_REFUSED`、`OOM_CRASH` がすべて素通りしてしまった！）

---

## Step 2. 「広い網 ＋ 既知の正常系エラーだけブラックリスト除外」に書き換える

未知のシステム障害や `FATAL` クラッシュも漏れなくキャッチできるよう、`monitors/cheetah_order_monitor.json` を以下のように改修します。
1. `include_levels` に **`"FATAL"`** を追加する（`["ERROR", "FATAL"]`）。
2. `include_error_codes` は **空配列 `[]`（すべてのエラーコードを対象）** に戻す。
3. 代わりに、システム障害ではない既知のユーザー起因コード（`"VALIDATION_400"`, `"COUPON_EXPIRED_422"`）だけを **`exclude_error_codes`** に指定する。

```json
{
  "monitor_name": "[CRITICAL][prd] TerraMart Cheetah 注文受付API確定障害監視",
  "tenant": "terramart",
  "sys_code": "cht",
  "target_env": "prd",
  "include_levels": ["ERROR", "FATAL"],
  "require_final_attempt": true,
  "include_error_codes": [],
  "exclude_error_codes": ["VALIDATION_400", "COUPON_EXPIRED_422"]
}
```

もう一度シミュレータを実行して確認しましょう！

```bash
python3 05_playground/scripts/evaluate_log_monitor.py   --rule monitors/cheetah_order_monitor.json   --log 05_playground/sample_logs/cheetah_order_events.jsonl
```
**検知漏れ `0件`・誤報 `0件` で `✅ PASS`** になりました！

---

## Step 3. 後半：`Caldera` 側でのフラッピング（重複アラート嵐）集約状況をSQLで調べる

広い網で障害を漏れなく検知するようになると、大規模障害時に同じサーバから何十発ものアラートイベントが `Mesa` に届きます。もしそれをそのまま毎回電話していたらパンクするため、`Mesa` 判定エンジンは `dedup_key` が同じイベントを `core_db.incidents` 上で1インシデントに集約し、`occurrence_count`（発生回数）を加算しています。

どのシステムのどのアラートが激しいフラッピングを起こしているか抽出する `sql_work/flapping_incidents.sql` を作成して実行してみましょう！

```bash
cat << 'EOF' > sql_work/flapping_incidents.sql
-- Caldera 管理層調査：同一 dedup_key で5回以上連続発生しているフラッピングインシデントを抽出
SELECT
    incident_id,
    tenant,
    sys_code,
    env,
    severity,
    dedup_key,
    occurrence_count,
    notify_state
FROM core_db.incidents
WHERE occurrence_count >= 5
ORDER BY occurrence_count DESC;
EOF

python3 05_playground/scripts/run_caldera_sql_sim.py -f sql_work/flapping_incidents.sql
```

`atlascargo`（`atc`）や `terramart`（`cht`）で短時間に何十回も連発している `dedup_key` が一目でランキング表示されましたね！実務の障害振り返りでは、このSQLで「一番ノイズを出している発生源トップ3」を特定して閾値や重複抑止時間をチューニングします。

---

## Step 4. 2つの成果物をコミットして PR セルフマージする

```bash
git status
git add monitors/cheetah_order_monitor.json sql_work/flapping_incidents.sql
git commit -m "Course 0 Vol.2 第4コマ：Cheetah検知漏れ防止ルールとCalderaフラッピング集計SQLを追加"
git push -u origin feature/vol2-prevent-missed-alerts
```
GitHubでPRをセルフレビュー＆マージ後、`git checkout main && git pull origin main` で最新化します。

---

## 🌟 チャレンジ課題

もし新しい機能リリースで「在庫切れによる注文キャンセル（`OUT_OF_STOCK_409`）」という正常な業務レスポンスが `level: "ERROR"` でログに出るようになってしまい、アラートが鳴ったとします。そのとき `include_error_codes` をいじるのではなく、どこに何を1つ足せば安全にチューニングできるか確認しておきましょう！（答え：`exclude_error_codes` に `"OUT_OF_STOCK_409"` を追加するだけです！）
