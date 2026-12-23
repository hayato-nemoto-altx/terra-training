# 第5コマ：Robin 定期連携シェルスクリプト実装（flock多重起動防止とSlackフォールバック）（約40分）

全体構成図のカラム④にある **`Robin`（`rbn`）** は、`Mesa` や `Strata` のサーバ上で **毎分1回** 起動し、ジョブ完了情報やアラート統計を **Datadog Custom Events API** へ連携する重要なシェルスクリプトです。また、もしDatadog APIへの送信がタイムアウトや5xxエラーで失敗した際には、**直接 Slack（`#monitoring-alert`）へ「Datadog連携エラー」を緊急通知するフォールバック機構** を持っています。

第5コマでは、防具が抜けた危険なスタータースクリプトを改修し、自動テストハーネスで **「①通常送信」「②多重起動ブロック」「③API障害時のSlack退避」** の3シナリオすべてをパスさせます！

---

## Step 1. 作業ブランチを切り、危険なスタータースクリプトを確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/vol1-robin-flock-fallback

mkdir -p scripts_work
cp 05_playground/scripts/robin_sync_starter.sh scripts_work/robin_sync.sh
chmod +x scripts_work/robin_sync.sh
```

まずは現状のまま自動テストハーネスにかけて、何が起きるか見てみましょう！

```bash
python3 05_playground/scripts/test_robin_sync.py --script scripts_work/robin_sync.sh
```

テストが失敗し、以下の重大な弱点が浮き彫りになりました。
1. **`set -euo pipefail` がない** ため、途中でエラーが起きても終了コード `0`（正常扱い）で素通りしてしまう。
2. **`flock` ロック制御がない** ため、API応答が遅れたときに2個目のプロセスが同時に割り込んで重複送信（多重起動）してしまう。
3. **Datadog API が `503 Service Unavailable` を返したときに Slack へのフォールバック通知が飛ばず**、連携失敗が闇に葬られてしまう。

---

## Step 2. `flock` 多重起動防止と Slack フォールバックを備えた `robin_sync.sh` を実装する

VS Codeで `scripts_work/robin_sync.sh` を開き、座学②で学んだ「3つの防具」を組み込んだ以下の実装に書き換えて保存しましょう。処理の意味を1行ずつ追いながら記述してみてください。

```bash
#!/usr/bin/env bash
set -euo pipefail

# 環境変数（テスト時や本番環境から差し替え可能、未指定時はローカルデフォルトを使用）
DD_EVENTS_URL="${DD_EVENTS_URL:-http://localhost:18083/api/v1/events}"
SLACK_WEBHOOK_URL="${SLACK_WEBHOOK_URL:-http://localhost:18083/slack/monitoring-alert}"
LOCK_FILE="${ROBIN_LOCK_FILE:-/tmp/robin_prd_sync.lock}"
SIMULATE_HOLD_SEC="${SIMULATE_HOLD_SEC:-0}"
TENANT="${TARGET_TENANT:-terramart}"
ENV_NAME="${TARGET_ENV:-prd}"

# 1. flock によるノンブロッキング多重起動防止（FD 9番を使用）
exec 9> "${LOCK_FILE}"
if ! flock -n 9; then
  echo "[WARN][robin] 前回の同期プロセスが実行中のためスキップします (lock=${LOCK_FILE})"
  exit 0
fi

# （多重起動テスト用の待機フック）
if [ "${SIMULATE_HOLD_SEC}" -gt 0 ]; then
  sleep "${SIMULATE_HOLD_SEC}"
fi

# 2. Datadog Custom Events へ稼働サマリーJSONを送信（5秒タイムアウト＆HTTPエラー検知 --fail）
PAYLOAD=$(cat <<EOF
{
  "title": "[Robin] Mesa 定期ステータス同期完了 (${TENANT})",
  "text": "Mesa -> Datadog Custom Events per-minute sync succeeded.",
  "alert_type": "info",
  "tags": ["tenant:${TENANT}", "system:robin", "sys_code:rbn", "env:${ENV_NAME}"]
}
EOF
)

if curl -sS --fail --max-time 5      -X POST "${DD_EVENTS_URL}"      -H "Content-Type: application/json"      -d "${PAYLOAD}" > /dev/null; then
  echo "[INFO][robin] Datadog Custom Events 連携成功 (tenant=${TENANT}, env=${ENV_NAME})"
  exit 0
else
  # 3. Datadog API 失敗時は運用 Slack (#monitoring-alert) へフォールバック緊急通知！
  echo "[ERROR][robin] Datadog API 連携失敗！Slack (#monitoring-alert) へフォールバック通知を送信します" >&2
  FALLBACK_PAYLOAD=$(cat <<EOF
{
  "channel": "#monitoring-alert",
  "username": "robin-sync-watchdog",
  "text": "🚨 [CRITICAL][${ENV_NAME}] Robin (rbn) Datadog Custom Events 連携エラー発生 (tenant=${TENANT})。ネットワーク経路またはDatadog APIステータスを確認してください。"
}
EOF
)
  curl -sS --fail --max-time 5     -X POST "${SLACK_WEBHOOK_URL}"     -H "Content-Type: application/json"     -d "${FALLBACK_PAYLOAD}" > /dev/null
  exit 1
fi
```

---

## Step 3. シェル構文検査と3シナリオ自動テストを実行する！

まずは `bash -n`（実行せずに構文エラーだけをチェックする標準オプション）を通します。

```bash
bash -n scripts_work/robin_sync.sh
```

続けて、テストハーネスをもう一度実行しましょう！

```bash
python3 05_playground/scripts/test_robin_sync.py --script scripts_work/robin_sync.sh
```

* シナリオ1（正常系）：Datadog Custom Events エンドポイントにタグ付きJSONが1件届き、Slack誤報は0件 → **`PASS`**
* シナリオ2（多重起動テスト）：1つ目のプロセスが実行中に2つ目を同時起動した際、`flock -n` が働いて2つ目が即スキップされ重複送信が防止される → **`PASS`**
* シナリオ3（Datadog API 503 障害時）：即座にフォールバック分岐へ入り、Slack `#monitoring-alert` に緊急アラートが1件届いたうえで終了コード `1` を返す → **`PASS`**

3つすべて **`🎉 全3シナリオ合格！`** と表示されれば完成です！

---

## Step 4. PRを作成してセルフレビュー＆マージする

```bash
git status
git add scripts_work/robin_sync.sh
git commit -m "Vol.1 第5コマ：Robin 定期連携スクリプトに flock 多重起動防止と Slack 退避通知を実装"
git push -u origin feature/vol1-robin-flock-fallback
```
GitHubでPRの `Files changed` をセルフレビューして `main` へマージし、`git checkout main && git pull origin main` で最新化しておきます。

---

## 🌟 チャレンジ課題

なぜフォールバック通知を送った後の最後を `exit 0` ではなく **`exit 1`** にしているのでしょうか？
「Slackへ緊急通知は飛ばしつつ、サーバ側の `cron` 実行履歴やシステムログ（あるいはプロセス監視ツール）にも『ジョブが異常終了した』という正しい終了コードを残すため」です。エラーを握りつぶして `exit 0` にしてしまうと、後からサーバ上で成功率を集計したときに異常が見えなくなってしまいます。
