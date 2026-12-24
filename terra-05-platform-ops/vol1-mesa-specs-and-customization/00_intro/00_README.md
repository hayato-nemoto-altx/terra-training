# Vol.1 の目的と Mesa 内部パイプライン構造

これまで Course 0〜4 では「監視基盤 `Mesa` へ向かってアラートを送る側・クラウドインフラを作る側」を学びました。ここからは **`Mesa` の内部コードそのものを保守・拡張するオーナー視点** に入ります。

---

## Vol.1 修了時の到達ゴール

1. **`Mesa` の4種 `api_type` 受付と5大コア判定ロジックの完全把握**
   - `datadog_webhook` / `zabbix_action` / `cloud_public_api` / `remote_mail` が取込AP（`ingest_api.py`）から `event_db.raw_events` に入り、判定エンジン（`judge_engine.py`）でどのように重複抑止・静観判定・通知振り分け・復旧クローズされるかをコードレベルで説明できる。
2. **`Canyon` ＆ `Raven` の多層検問（IP制限・User-Agent・HMAC署名・Twilio署名）の実装と検証**
   - アラート受信口と Twilio 架電結果コールバック受口それぞれで、送信元グローバルIP CIDR・許可 `User-Agent`・`X-Terra-Signature` / `X-Twilio-Signature` を厳密に検証し、偽造通信を100%遮断できる。
3. **テナント別の外部 ITSM 起票テンプレート追加依頼と `Zenith` 障害報連携の遂行**
   - 顧客ごとの Redmine / Backlog REST API ペイロード仕様に合わせてプレースホルダー欠損のない起票テンプレートを追加でき、メール経由のコンテンツ障害報／復旧報を `Zenith` ポータル DB と Slack へ冪等に反映できる。
4. **後方互換性を壊さない判定エンジン改修と自動回帰テスト（`unittest`）の実装**
   - 「`warning` 発報中に同一 `dedup_key` で `critical` へ悪化したアラートが重複抑止に巻き込まれて電話が鳴らない」という仕様課題を解消しつつ、既存テストをすべて維持・拡張して安全に PR リリースできる。

---

## 作業ディレクトリの注意

コマンドを実行する際は、必ずターミナルで **`cd vol1-mesa-specs-and-customization`** に移動した状態で作業してください。
