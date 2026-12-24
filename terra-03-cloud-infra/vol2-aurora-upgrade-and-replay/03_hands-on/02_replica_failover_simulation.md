# 第2コマ：Caldera Primary メンテナンス時の Replica 昇格・接続切り替えシミュレーション（約35分）

事前互換性チェックをクリアしたら、次は本番切り替え時の **Primary（`cld-prd-db01`）➔ Replica（`cld-prd-db02`）昇格フェイルオーバー（または Blue/Green スイッチオーバー）** の接続制御を検証します。

実は Aurora のクラスタエンドポイント（DNS名）を使っていても、アプリ側のコネクションプール設定が悪いと、**「昇格切り替え後にアプリが古い DNS キャッシュを掴み続け、降格した旧 Primary に書き込みに行ってエラーやデータ不整合（Split-Brain）を起こす」** という有名な落とし穴があります！

第2コマでは、この切り替え事故をシミュレータで再現したあと、接続設定をチューニングして安全・高速なフェイルオーバーを達成します。

---

## Step 1. 作業ブランチを切り、危険な初期コネクション設定でフェイルオーバー事故を再現する

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol2-replica-failover

mkdir -p db_work
cp 05_playground/sample_db_upgrade/failover_config_unsafe.json db_work/caldera_failover_config.json
```

まずは初期設定のまま、30秒間の連続アラート書き込み中に `t=10秒` で Primary ➔ Replica 昇格を起こすフェイルオーバーシミュレータを実行してみましょう！

```bash
python3 05_playground/scripts/simulate_aurora_failover.py   --config db_work/caldera_failover_config.json
```

### なぜ大量の書き込みロストと Split-Brain が発生したのか？
1. **個別インスタンスエンドポイント（`cld-prd-db01...`）を直指定していた** ため、Replica（`db02`）が新しい Writer に昇格しても接続先が切り替わらなかった！
2. **`dns_cache_ttl_seconds` が `300`（5分間キャッシュ）** になっていたため、Cluster Writer Endpoint に変えても5分間古い IP を掴み続けてしまう。
3. **降格する旧 Primary の `enforce_read_only_on_demote` が `false`** だったため、キャッシュ残存クライアントからの書き込みを旧ノードが誤って受け入れてしまい **Split-Brain（新旧DB間のデータ分岐消失）** が発生した！

---

## Step 2. Cluster Writer Endpoint・短TTL・旧ノード即時 Read-Only ガードを設定する

VS Code で `db_work/caldera_failover_config.json` を開き、以下の本番 HA ベストプラクティス設定へ修正して保存します。

```json
{
  "cluster_name": "cld-prd-aurora-cluster",
  "writer_endpoint": "cld-prd-cluster.cluster-xxxx.ap-northeast-1.rds.amazonaws.com",
  "reader_endpoint": "cld-prd-cluster.cluster-ro-xxxx.ap-northeast-1.rds.amazonaws.com",
  "target_connect_endpoint_type": "cluster_writer_endpoint",
  "dns_cache_ttl_seconds": 1,
  "connect_timeout_seconds": 2,
  "max_reconnect_retries": 5,
  "retry_backoff_ms": 500,
  "enforce_read_only_on_demote": true,
  "recycle_pool_on_readonly_error": true
}
```

### ここでの実務ポイント
* **`target_connect_endpoint_type: "cluster_writer_endpoint"`**：必ず現在の Writer を指すクラスタエンドポイントに接続する。
* **`dns_cache_ttl_seconds: 1` ＆ `recycle_pool_on_readonly_error: true`**：JVM や Python コネクションプールの DNS キャッシュを 1秒以下に抑え、旧 Writer から `ER_OPTION_PREVENTS_STATEMENT (--read-only)` エラーが返った瞬間にコネクションを破棄して新 Writer へ張り直す。

---

## Step 3. 再シミュレーションで「Split-Brain 0件・RTO 短縮・データ整合100%」を確認する！

```bash
python3 05_playground/scripts/simulate_aurora_failover.py   --config db_work/caldera_failover_config.json
```

* Split-Brain（旧 Primary への誤書き込み）：**`0 件`**
* フェイルオーバー切り替え復旧時間（RTO）：**`2.5 秒以内`**
* 切り替え中の瞬断リクエスト：リトライまたは次の第3コマで作る **S3 退避モード** と組み合わせることで完全無欠損にできる見通しが立ち、`✅ PASS` が表示されました！

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add db_work/caldera_failover_config.json
git commit -m "Course 3 Vol.2 第2コマ：Caldera クラスタWriter接続・短DNS-TTL・Read-Only保護による昇格切替設定"
git push -u origin feature/c3vol2-replica-failover
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
