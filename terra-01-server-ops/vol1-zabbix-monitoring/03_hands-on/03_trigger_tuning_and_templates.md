# 第3コマ：監視テンプレート作成とトリガー条件・復旧ヒステリシス設定（約35分）

第2コマで3ホストすべてに `"tmpl_linux_terra_base"` という共通テンプレート名をリンクしました。
第3コマでは、そのテンプレートの中身（アイテムとトリガー条件式）を設計します。初期スターターの「単発スパイクで誤報が鳴りまくり、逆にサーバが突然死してデータが途絶えたときに沈黙する危険なテンプレート」を改修し、時系列シミュレータで全テストをパスさせましょう！

---

## Step 1. 作業ブランチを切り、初期テンプレートの弱点をシミュレータで暴く

```bash
git checkout main
git pull origin main
git checkout -b feature/c1vol1-template-triggers

mkdir -p templates
cp 05_playground/sample_configs/tmpl_noisy_starter.json templates/tmpl_linux_terra_base.json
```

同梱の Zabbix トリガー評価シミュレータ `evaluate_zabbix_triggers.py` を実行してみましょう！

```bash
python3 05_playground/scripts/evaluate_zabbix_triggers.py   --template templates/tmpl_linux_terra_base.json   --metrics 05_playground/sample_configs/cpu_and_nodata_metrics.jsonl
```

### シミュレーション結果から判明した3つの欠陥
1. **`last(/tmpl_linux_terra_base/system.cpu.util) >= 85`（単発瞬間値）** になっているため、一瞬だけ 88% に跳ねた正常スパイクで誤発報している。
2. **`recovery_expression` が空（未設定）** のため、85% 前後で `PROBLEM ⇔ RESOLVED` のフラッピング（通知嵐）を起こしている。
3. **`nodata()` トリガーが存在しない** ため、後半にサーバがクラッシュして `agent.ping` のデータが3分以上途絶えているのに **1件もアラートが鳴らない（サイレント障害）**！

---

## Step 2. 5分平均・復旧ヒステリシス・`nodata` 途絶検知を備えたテンプレートへ改修する

VS Code で `templates/tmpl_linux_terra_base.json` を開き、座学②の3原則を反映した以下のテンプレート定義に書き換えて保存します。

```json
{
  "template_name": "tmpl_linux_terra_base",
  "visible_name": "Template Terra Linux Base (Zabbix 7.0)",
  "items": [
    {
      "key": "agent.ping",
      "interval": "1m",
      "value_type": "numeric_unsigned"
    },
    {
      "key": "system.cpu.util",
      "interval": "1m",
      "value_type": "numeric_float"
    },
    {
      "key": "vfs.fs.size[/,pused]",
      "interval": "5m",
      "value_type": "numeric_float"
    }
  ],
  "triggers": [
    {
      "name": "[High] CPU sustained high utilization on {HOST.HOST}",
      "severity": "High",
      "problem_expression": "avg(/tmpl_linux_terra_base/system.cpu.util,5m) >= 85",
      "recovery_expression": "avg(/tmpl_linux_terra_base/system.cpu.util,5m) <= 75"
    },
    {
      "name": "[Warning] Root disk space running low on {HOST.HOST}",
      "severity": "Warning",
      "problem_expression": "min(/tmpl_linux_terra_base/vfs.fs.size[/,pused],5m) >= 80",
      "recovery_expression": "max(/tmpl_linux_terra_base/vfs.fs.size[/,pused],5m) <= 75"
    },
    {
      "name": "[Disaster] Zabbix agent unreachable (no data for 3m) on {HOST.HOST}",
      "severity": "Disaster",
      "problem_expression": "nodata(/tmpl_linux_terra_base/agent.ping,3m) = 1",
      "recovery_expression": "nodata(/tmpl_linux_terra_base/agent.ping,3m) = 0"
    }
  ]
}
```

---

## Step 3. トリガー評価シミュレータと静的検査を再実行する！

```bash
python3 05_playground/scripts/evaluate_zabbix_triggers.py   --template templates/tmpl_linux_terra_base.json   --metrics 05_playground/sample_configs/cpu_and_nodata_metrics.jsonl

python3 05_playground/scripts/inspect_zabbix_config.py   --mode template   --file templates/tmpl_linux_terra_base.json
```

* 前半の1分間単発スパイク誤報：**`0 回`**
* 中盤の継続CPU高負荷（5分平均 85%超）検知と 75%以下での安定復旧：**`PASS`**
* 後半のエージェント通信途絶（`nodata` 3分継続）の `Disaster` 検知：**`PASS`**

すべてクリアしたらコミット＆プッシュし、GitHub PR でセルフレビュー＆マージします！

```bash
git status
git add templates/tmpl_linux_terra_base.json
git commit -m "Course 1 Vol.1 第3コマ：5分平均・復旧ヒステリシス・nodata死活を備えた監視テンプレートを作成"
git push -u origin feature/c1vol1-template-triggers
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
