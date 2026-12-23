# 第2コマ：1人2役で学ぶコンフリクト解消とシステム別ファイル分割設計（約35分）

複数人で監視設定やインフラ定義を編集していると、必ず遭遇するのが **コンフリクト（競合）** です。
このコマでは、1人2役（AさんとBさん）を演じて **「わざとコンフリクトを起こして落ち着いて直す手順」** を体験したあと、**「そもそもコンフリクトが起きない3文字システムコード別ファイル分割」** へリファクタリングします。

---

## 前半：わざとコンフリクトを起こして解消する

### Step 1. 共通閾値ファイルを `main` に用意する
`vol1-git-linux-docker` 直下にいることを確認し、初期ファイルを `main` に登録します。

```bash
git checkout main
git pull origin main
mkdir -p configs
cp 05_playground/sample_configs/common_thresholds.json configs/common_thresholds.json
git add configs/common_thresholds.json
git commit -m "共通リソース監視閾値の初期ファイルを追加"
git push origin main
```

### Step 2. 【Aさん役】CPU Critical閾値を `80%` に変更して先に `main` へマージする
```bash
git checkout -b feature/threshold-member-a
```
VS Codeで `configs/common_thresholds.json` を開き、`"cpu_critical_percent"` を **`80`**、`"notify_channel"` を **`"#alert-terramart-sre"`** に変更して保存します。

```json
{
  "rule_name": "TerraMart 共通サーバリソース監視",
  "env": "prd",
  "cpu_warning_percent": 70,
  "cpu_critical_percent": 80,
  "notify_channel": "#alert-terramart-sre"
}
```

構文確認してプッシュし、GitHub上でPRを作成して **そのまま `main` へマージ** してください！
```bash
python3 -m json.tool configs/common_thresholds.json
git add configs/common_thresholds.json
git commit -m "Aさん：CPU Critical閾値を80%へ引き下げ"
git push -u origin feature/threshold-member-a
```
（※ブラウザで必ず `Merge pull request` まで完了させてから次へ進みます！）

### Step 3. 【Bさん役】`git pull` せずに古い `main` から同じ行を編集する
Aさんがマージしたことを知らないBさんを演じるため、あえて **`git pull` しないまま** ローカルの古い `main` から別ブランチを切ります。

```bash
git checkout main
# ★あえて git pull しない！
git checkout -b feature/threshold-member-b
```

`configs/common_thresholds.json` を開き、`"cpu_critical_percent"` を **`90`**、`"notify_channel"` を **`"#platform-ops"`** に書き換えてコミット＆プッシュします。

```bash
git add configs/common_thresholds.json
git commit -m "Bさん：バッチ時間帯を考慮しCPU Critical閾値を90%へ変更"
git push -u origin feature/threshold-member-b
```

GitHubでPR画面を開くと、**`Can't automatically merge`**（コンフリクト発生！）と警告が出ます。

### Step 4. 手元の VS Code でコンフリクトを綺麗に解消する
落ち着いて最新の `origin/main` を手元のブランチへ取り込みます。

```bash
git fetch origin
git merge origin/main
```
`CONFLICT (content): Merge conflict in configs/common_thresholds.json` と表示されます。VS Codeで `configs/common_thresholds.json` を開くと、`<<<<<<<`、`=======`、`>>>>>>>` のマーカーが入っています。

今回は両者の意図を踏まえ、「閾値は厳しめの `80` を採用し、通知先は基盤チーム共通の `"#platform-ops"` にする」という合意になったとして、**マーカー行をすべて削除し** 以下の正しいJSONに整えて保存します。

```json
{
  "rule_name": "TerraMart 共通サーバリソース監視",
  "env": "prd",
  "cpu_warning_percent": 70,
  "cpu_critical_percent": 80,
  "notify_channel": "#platform-ops"
}
```

必ず構文チェックを通してから再コミット＆プッシュします！
```bash
python3 -m json.tool configs/common_thresholds.json
git add configs/common_thresholds.json
git commit -m "コンフリクト解消：CPU閾値80%と通知先#platform-opsを統合"
git push
```
GitHubのPR画面に戻ると緑色の **`Able to merge`** に変わっています！`Files changed` を確認してマージし、`git checkout main && git pull origin main` で同期しましょう。

---

## 後半：コンフリクトを構造的に防ぐ「3文字システムコード別ファイル分割」

そもそも「注文API `Cheetah`（低遅延重視でCPU 75%発報）」と「在庫ワーカー `Beaver`（バッチ処理でCPU 90%まで許容）」を1つのファイルに同居させていたのが競合の原因でした。システムコード別にファイルを分割しましょう！

```bash
git checkout -b feature/vol1-split-system-configs
mkdir -p configs/systems
```

以下の3ファイルをそれぞれ作成します。

```bash
cat << 'EOF' > configs/systems/cht.json
{
  "tenant": "terramart",
  "system": "cheetah",
  "sys_code": "cht",
  "env": "prd",
  "cpu_warning_percent": 65,
  "cpu_critical_percent": 75,
  "notify_channel": "#alert-terramart-sre"
}
EOF

cat << 'EOF' > configs/systems/bsn.json
{
  "tenant": "terramart",
  "system": "bison",
  "sys_code": "bsn",
  "env": "prd",
  "cpu_warning_percent": 70,
  "cpu_critical_percent": 80,
  "notify_channel": "#alert-terramart-sre"
}
EOF

cat << 'EOF' > configs/systems/bvr.json
{
  "tenant": "terramart",
  "system": "beaver",
  "sys_code": "bvr",
  "env": "prd",
  "cpu_warning_percent": 80,
  "cpu_critical_percent": 90,
  "notify_channel": "#platform-ops"
}
EOF
```

3ファイルすべての構文を一括検証してPRセルフマージします。

```bash
for f in configs/systems/*.json; do python3 -m json.tool "$f" > /dev/null && echo "OK: $f"; done

git status
git add configs/systems/
git commit -m "Vol.1 第2コマ：3文字システムコード別(cht/bsn/bvr)に閾値定義を分割"
git push -u origin feature/vol1-split-system-configs
```
GitHubでPRをセルフレビュー＆マージ後、`git checkout main && git pull origin main` を実行しておきましょう。

---

## 🌟 チャレンジ課題

今後の Terraform 演習（Vol.3 や Course 2・3）でも、まったく同じ理由で `monitors_bsn.tf` / `monitors_bvr.tf` や `network.tf` / `database.tf` のようにリソースファイルを分割します。「ファイルを分けるとレビュー範囲も明確になりコンフリクトもしない」という原則をぜひ覚えておいてください！
