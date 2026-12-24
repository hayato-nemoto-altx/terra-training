# 第5コマ：Warning/Critical段階閾値と初動対応につながる通知テンプレート設計（約40分）

ログ監視と並んで重要なのが、CPU使用率やキュー滞留数などの **メトリクス（数値時系列）監視** と、アラートを受け取った当番エンジニアが迷わず3分以内に調査へ入れる **通知テンプレート設計** です。

第5コマでは、在庫引当ワーカー **`Beaver`（`bvr`）** を対象に、①瞬間スパイク誤報を防ぐ5分間平均＆Warning/Critical段階閾値の設計と、②変数展開付きの即戦力通知テンプレート作成を行います！

---

## Step 1. 作業ブランチを切り、スパイク誤報だらけのメトリクスルールを検証する

```bash
git checkout main
git pull origin main
git checkout -b feature/vol2-thresholds-and-notice

mkdir -p monitors
cp 05_playground/sample_configs/beaver_metric_spiky.json monitors/beaver_cpu_metric_rule.json
cp 05_playground/sample_configs/notification_bad_template.json monitors/beaver_notification.json
```

まずは初期のメトリクス監視ルール `monitors/beaver_cpu_metric_rule.json` を、`Beaver` ワーカー（`bvr-prd-wrk01`）の時系列CPUデータ（1分間隔）に当ててみましょう！

```bash
python3 05_playground/scripts/evaluate_metric_rule.py   --rule monitors/beaver_cpu_metric_rule.json   --metrics 05_playground/sample_logs/beaver_worker_metrics.jsonl
```

### 何が問題だったか？
初期設定は **`window_minutes: 1`（たった1分の瞬間値）かつ `critical_threshold: 80`** で、さらに復旧閾値も同じ `80` になっていました。そのため、定時バッチ開始時の1分間だけCPUが `86%` に跳ねてすぐ `45%` に戻っただけの正常スパイクで Critical が誤発報し、さらに80%前後で「発報⇔復旧」の通知連発が起きています。

---

## Step 2. 「5分間平均ウィンドウ・段階閾値・復旧マージン」に改善する

時系列データ後半には、ワーカーの無限ループバグによってCPUが **92%〜96%のまま10分以上張り付く本物の障害** が含まれています。一時スパイクは無視し、この本物の張り付き障害だけを捉えるよう `monitors/beaver_cpu_metric_rule.json` を修正します。

```json
{
  "rule_name": "[TerraMart][prd] Beaver 在庫ワーカー CPU高負荷監視",
  "tenant": "terramart",
  "sys_code": "bvr",
  "env": "prd",
  "metric_name": "system.cpu.used_percent",
  "window_minutes": 5,
  "warning_threshold": 75.0,
  "critical_threshold": 90.0,
  "recovery_threshold": 80.0
}
```

再評価してみましょう！
```bash
python3 05_playground/scripts/evaluate_metric_rule.py   --rule monitors/beaver_cpu_metric_rule.json   --metrics 05_playground/sample_logs/beaver_worker_metrics.jsonl
```
一時スパイクでの誤報が **`0回`** になり、後半の高負荷張り付き時のみ Warning（予兆）➔ Critical（緊急発報）➔ 負荷解消後（80%以下）に綺麗に1回だけ Recovery が記録され **`✅ PASS`** となりました！

---

## Step 3. 受け手が3分で初動に入れる通知テンプレートを設計する

次に、発報時に `Mesa` ➔ `Raven` 経由で Slack やチケットへ送られる通知文面 `monitors/beaver_notification.json` を見てみましょう。まず現状のプレビューを出してみます。

```bash
python3 05_playground/scripts/render_alert_preview.py   --template monitors/beaver_notification.json
```
現状はタイトルが `"Alert! CPU Error"`、本文が `"Something went wrong. Check server."` だけで、**どのテナントの・どのホストで・何%になっていて・何を調べればいいのか** 全くわかりません！

VS Codeで `monitors/beaver_notification.json` を開き、必要な変数をすべて埋め込んだ以下の実用テンプレートに書き換えて保存しましょう。

```json
{
  "template_name": "Beaver 在庫ワーカー高負荷 アクション通知テンプレート",
  "notify_target": "@platform-ops #alert-terramart-sre",
  "title_template": "[{{severity}}][{{env}}] {{tenant}} ({{sys_code}}) CPU高負荷検知: host={{host}} ({{value}}%)",
  "body_template": "■ 発生概要
・発生時刻: {{timestamp}}
・テナント / システム: {{tenant}} / {{system}} ({{sys_code}})
・対象ホスト: {{host}} (環境: {{env}})
・現在値: {{value}}% (Critical閾値: {{threshold}}%)

■ 想定される業務影響
在庫引当キューの処理遅延により、注文確定から出荷指示までのリードタイムが延びる恐れがあります。

■ 初動対応ステップ（最初の3分）
1. 対象ホスト ({{host}}) の直近ワーカーログで OOM や無限リトライ有無を確認する
2. 暴走プロセス特定時はワーカーをローリング再起動し、未処理キュー件数の減少を確認する
3. 5分以上改善しない場合は @platform-ops へエスカレーションする"
}
```

もう一度プレビュー＆品質検査を実行します！
```bash
python3 05_playground/scripts/render_alert_preview.py   --template monitors/beaver_notification.json
```
必須変数（`{{severity}}`, `{{env}}`, `{{tenant}}`, `{{sys_code}}`, `{{host}}`, `{{value}}`）と初動手順がすべて揃い、**`✅ PASS (即戦力の通知テンプレートです！)`** と判定されました！

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add monitors/beaver_cpu_metric_rule.json monitors/beaver_notification.json
git commit -m "Course 0 Vol.2 第5コマ：Beaver 5分平均CPU段階閾値と初動対応付き通知テンプレートを実装"
git push -u origin feature/vol2-thresholds-and-notice
```
GitHubでPRをセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。

---

## 🌟 チャレンジ課題

通知本文に「個人の携帯電話番号」や「生のメールアドレス（例：`taro.yamada@...`）」を直接書き込むのがNGな理由を考えてみましょう（異動やシフト交代で通知漏れが起きるうえ、Gitリポジトリ上の個人情報管理リスクになるため、必ず `@platform-ops` や `#alert-...` のようなチームハンドル／チャンネル宛てにします）。
