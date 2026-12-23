# 第4コマ：Linux障害一次調査（ポート競合・ログ肥大化・設定不備の切り分けと復旧）（約40分）

インフラ・基盤技術チームのもとには、「昨日まで動いていた `Mesa` の集計ワーカーが今朝から起動せずエラーで落ちる！」といった緊急調査依頼が飛び込んできます。
第4コマでは、あなたの環境に「3つの原因が重なって起動不能になった模擬障害ラボ」を生成し、Linuxの基本調査コマンドを使って1つずつ原因を突き止め、自力で正常起動まで復旧させます！

---

## Step 1. 作業ブランチを切り、模擬Linux障害ラボを発生させる

```bash
git checkout main
git pull origin main
git checkout -b feature/vol1-linux-triage-fix

# 模擬障害環境を tmp_out/triage_lab/ 配下に生成し、設定ファイルを triage_work/ に配置する
python3 05_playground/triage_lab/setup_linux_trouble.py --init
```

さっそく現在の状態でワーカー起動スクリプトを実行してみましょう！

```bash
bash 05_playground/triage_lab/broken_mesa_worker.sh
```
エラーが出て即座に異常終了してしまいました。ここからLinux調査スタートです！

---

## Step 2. 原因①：ログディレクトリ容量逼迫（未ローテート巨大ログ）を特定・解消する

エラーメッセージやログを調べるため、`tmp_out/triage_lab/logs/` 配下のファイルサイズと中身を調べます。

```bash
# ディレクトリ全体の合計容量を確認
du -sh tmp_out/triage_lab/logs/

# ファイルごとのサイズを人間が読みやすい単位(-lh)で大きい順に確認
ls -lhS tmp_out/triage_lab/logs/
```

なんと、`debug_trace_unrotated.log` というデバッグログが肥大化（上限クォータ 10MB に対して 15MB 超え）しており、ワーカーのディスク保護チェックに引っかかっていました！さらに `worker_error.log` の末尾も読んでおきましょう。

```bash
tail -n 20 tmp_out/triage_lab/logs/worker_error.log
grep -nE "ERROR|FATAL" tmp_out/triage_lab/logs/worker_error.log
```

実務で実行中プロセスのログや肥大化ログを空にするとき、ファイルをいきなり `rm` するよりも安全な **`truncate -s 0`（ファイルを0バイトに切り詰める）** を使います。実行してみましょう！

```bash
truncate -s 0 tmp_out/triage_lab/logs/debug_trace_unrotated.log
du -sh tmp_out/triage_lab/logs/
```
容量が数KBまで一気に下がりました！

---

## Step 3. 原因②：ポート `18090` を掴みっぱなしの孤児プロセスを特定・停止する

もう一度 `bash 05_playground/triage_lab/broken_mesa_worker.sh` を叩くと、今度は **`Port 18090 is already in use`**（ポート競合エラー）が出ます！誰が `18090` 番ポートを占有しているかLinuxコマンドで特定しましょう。

```bash
# ポート18090をLISTENしているプロセスを確認（ss または ps で確認）
ss -lntp 2>/dev/null | grep 18090 || true
ps aux | grep rogue_port_holder | grep -v grep
```

古いテストプロセス（`rogue_port_holder`）がバックグラウンドでポート `18090` を掴んだまま残っていました！表示された **PID（プロセスIDの数値）** を確認し、`kill` コマンドで安全に停止させます。

```bash
# 上の ps aux の2列目に表示された PID を指定して停止（または PIDファイルから停止）
kill "$(cat tmp_out/triage_lab/rogue_holder.pid)"

# プロセスが消え、ポート18090が空いたことを再確認！
ps aux | grep rogue_port_holder | grep -v grep || echo "孤児プロセス停止完了！"
```

---

## Step 4. 原因③：設定ファイル（`triage_work/worker.conf`）のDB接続ポート誤りと権限設定を直す

さらにもう一度 `bash 05_playground/triage_lab/broken_mesa_worker.sh` を実行すると、最後のエラー **`Invalid CALDERA_DB_PORT=33060 (expected 3306)`** と **`APP_ENV=dev (must be prd or stg for worker)`** が出力されます。

VS Codeで **`triage_work/worker.conf`** を開いて中身を確認しましょう！

```ini
# Broken configuration
SYSTEM_NAME=mesa
SYS_CODE=msa
APP_ENV=invalid_env
LISTEN_PORT=18090
CALDERA_DB_HOST=cld-stg-db01
CALDERA_DB_PORT=33060
LOG_ROTATE_ENABLED=false
```

以下の3箇所を正しく修正して保存します。
1. `APP_ENV=stg` に修正
2. `CALDERA_DB_PORT=3306`（標準MySQLポート番号、末尾の余計な `0` を削除）に修正
3. 再発防止として `LOG_ROTATE_ENABLED=true` に修正

---

## Step 5. ワーカーの正常起動と自動検証スクリプトで完全復旧を確認する！

```bash
bash 05_playground/triage_lab/broken_mesa_worker.sh
python3 05_playground/triage_lab/setup_linux_trouble.py --verify
```

**`✅ Linux障害ラボ 全3原因の解消とワーカー正常稼働を確認しました！`** と表示されれば復旧成功です！
修正した設定ファイル `triage_work/worker.conf` だけをコミット（一時領域の `tmp_out/` は `.gitignore` で除外されていることを `git status` で確認）し、PRを作成してセルフレビュー＆マージしましょう。

```bash
git status
git add triage_work/worker.conf
git commit -m "Vol.1 第4コマ：Mesa ワーカーのDBポート誤り修正とログローテート有効化"
git push -u origin feature/vol1-linux-triage-fix
```
（※GitHubでPRマージ後、`git checkout main && git pull origin main` で同期します。）

---

## 🌟 チャレンジ課題

今回の Step 2 で使った `truncate -s 0 ファイル名` が、なぜ実行中プロセスのログファイルに対して `rm ファイル名` より安全なのか調べてみましょう！（ヒント：Linuxではプロセスがファイルを開いたまま `rm` しても、プロセスを再起動するまでディスク空き容量が解放されない「見えないファイルディスクリプタ保持」が起きるためです。）
