# 第3コマ：誤報をなくせ！環境分離（env:prd）と自動リトライ途中の除外（約35分）

ここからはアラートを発報する側の設計に入ります。
現在、`TerraMart` の決済処理サービス **`Bison`（`bsn`）** のオンコール担当チームが「夜中に何度もアラートが鳴るのに、見に行くと毎回問題ない（オオカミ少年アラートだらけだ）！」と疲弊しています。

第3コマでは、誤報まみれの初期監視ルールをログ評価シミュレータにかけ、**誤報（False Positive）を `0件` に抑えつつ、本物の決済障害だけを100%捉えるルール** へ改修します！

---

## Step 1. 作業ブランチを切り、「オオカミ少年モニター」の惨状を確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/vol2-reduce-bison-noise

mkdir -p monitors
cp 05_playground/sample_configs/bison_monitor_noisy.json monitors/bison_payment_monitor.json
```

まずはコピーした初期設定のままで、1日分の決済イベントログ（`bison_payment_events.jsonl`）に対する評価シミュレータを実行してみましょう！

```bash
python3 05_playground/scripts/evaluate_log_monitor.py   --rule monitors/bison_payment_monitor.json   --log 05_playground/sample_logs/bison_payment_events.jsonl
```

### シミュレーション結果の分析
なんと、**本当の重大インシデントは `2件` しかないのに、合計 `9回` も緊急アラートが鳴り響いています（誤報 `7件`）！**
出力された誤報の内訳を見ると、3つの設計ミスが見つかります。
1. **`target_env` が `"*"`（全環境）になっている**：開発者が実験中の `dev` 環境や検証中の `stg` 環境のエラーで本番アラートが鳴っている。
2. **`include_levels` に `"WARN"` が入っている**：ただのレスポンス遅延警告でも緊急発報している。
3. **`require_final_attempt` が `false` になっている**：外部決済GWの一時瞬断で1回目（`attempt: 1`）に失敗したあと、2回目の自動リトライで正常決済完了しているのに、1回目の時点で緊急発報してしまっている。

---

## Step 2. 監視ルールを改修して誤報をゼロにする

VS Codeで `monitors/bison_payment_monitor.json` を開き、以下の通り本番の確定障害だけを狙い撃ちする設定に修正して保存しましょう。

```json
{
  "monitor_name": "[CRITICAL][prd] TerraMart Bison 決済確定エラー監視",
  "tenant": "terramart",
  "sys_code": "bsn",
  "target_env": "prd",
  "include_levels": ["ERROR", "FATAL"],
  "require_final_attempt": true,
  "include_error_codes": [],
  "exclude_error_codes": ["VALIDATION_400", "CARD_DECLINED_USER"]
}
```
（※ `CARD_DECLINED_USER` は顧客側のクレジットカード限度額超過による決済拒否であり、システム障害ではないため除外リストに入れています。）

---

## Step 3. 再シミュレーションで「誤報 0件・検知漏れ 0件」を確認する！

構文チェックと評価シミュレータを再実行します。

```bash
python3 -m json.tool monitors/bison_payment_monitor.json > /dev/null
python3 05_playground/scripts/evaluate_log_monitor.py   --rule monitors/bison_payment_monitor.json   --log 05_playground/sample_logs/bison_payment_events.jsonl
```

* **検知すべき真の障害（True Positives）**：`2 / 2 件`（100%検知！）
* **誤報（False Positives）**：**`0 件`**
* **検知漏れ（Missed Incidents）**：**`0 件`**
* 総合判定：**`✅ PASS (誤報ゼロ・検知漏れゼロの高精度ルールです！)`**

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add monitors/bison_payment_monitor.json
git commit -m "Course 0 Vol.2 第3コマ：Bison決済監視の環境分離とリトライ途中除外で誤報を解消"
git push -u origin feature/vol2-reduce-bison-noise
```
GitHubでPRを作成し、`Files changed` を確認してセルフマージ（その後 `git checkout main && git pull origin main`）します。

---

## 🌟 チャレンジ課題

リトライ途中の失敗（`is_final_attempt: false`）は「夜間緊急アラートからは除外する」のが鉄則ですが、もし「1回目のリトライ失敗が普段は1時間に2件なのに、急に1時間で500件に増えた（＝全部2回目でギリギリ成功してはいるがネットワークが劣化し始めている）」という予兆を掴みたい場合はどうすればよいでしょうか？
「緊急アラート（Critical）とは別に、日中チャットへ通知する Warning モニターまたはダッシュボードのグラフとしてリトライ発生率を可視化しておく」という2段構えが現場のベストプラクティスです！
