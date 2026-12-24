# 第1コマ：Aurora バージョンアップ事前検証（パラメータグループ差分・非推奨SQL・文字コード検査）（約35分）

いよいよ Course 3 / Vol.2 の実践スタートです！
2層データベース **`Caldera`（`cld`）** を **Aurora MySQL 2（MySQL 5.7 互換）から Aurora MySQL 3（MySQL 8.0 互換）** へメジャーバージョンアップする計画が立ち上がりました。

第1コマでは、現行環境から抽出した「カスタムDBパラメータ定義」と「`Mesa` 管理画面・バッチが使っているレガシー SQL 集」を事前互換性スキャナにかけ、本番アップグレードを失敗させるすべての非互換箇所を洗い出して修正します！

---

## Step 1. 作業ブランチを切り、現行（5.7時代）のパラメータとSQLをスキャンする

`vol2-aurora-upgrade-and-replay` 直下にいることを確認してブランチを作成します。

```bash
git checkout main
git pull origin main
git checkout -b feature/c3vol2-aurora80-precheck

mkdir -p db_work
cp 05_playground/sample_db_upgrade/caldera_params_57.json db_work/caldera_aurora80_params.json
cp 05_playground/sample_db_upgrade/legacy_caldera_queries.sql db_work/caldera_v80_queries.sql
```

まずはコピーした直後の現行ファイルに対して、同梱の **Aurora MySQL 8.0 アップグレード事前互換性チェッカー** を実行してみましょう！

```bash
python3 05_playground/scripts/check_mysql_upgrade_compat.py   --params db_work/caldera_aurora80_params.json   --sql db_work/caldera_v80_queries.sql
```

### 検出された非互換エラー（本番でそのまま上げていたら大障害になるところでした！）
1. **パラメータグループ側の非互換（4箇所）**：
   - `family` が `"aurora-mysql5.7"` のままになっている。
   - MySQL 8.0 で完全削除された **`query_cache_type`** と **`query_cache_size`** が残っている。
   - 廃止された **`tx_isolation`** が使われている（8.0 では `transaction_isolation`）。
   - 文字コードが3バイトの `"utf8"`（`utf8mb3`）になっている（8.0 標準の `"utf8mb4"` へ移行すべき）。
2. **SQL・DDL 側の非互換（3箇所）**：
   - MySQL 8.0 の新予約語 **`system`** と **`rank`** がクォートなしでカラム名／エイリアスに使われており、`ERROR 1064 (42000): You have an error in your SQL syntax` を引き起こす。
   - 8.0 で完全廃止された **`GROUP BY tenant ASC`**（`GROUP BY` 句内でのソート方向指定）が使われている。
   - テーブル DDL に非推奨の `CHARSET=utf8` が指定されている。

---

## Step 2. Aurora MySQL 8.0 準拠のパラメータ定義と互換 SQL へ改修する

まず、VS Code で `db_work/caldera_aurora80_params.json` を開き、廃止パラメータを削除して `aurora-mysql8.0` 準拠に書き換えて保存します。

```json
{
  "parameter_group_name": "cld-prd-aurora-mysql80-pg",
  "family": "aurora-mysql8.0",
  "parameters": {
    "character_set_server": "utf8mb4",
    "collation_server": "utf8mb4_bin",
    "transaction_isolation": "READ-COMMITTED",
    "innodb_lock_wait_timeout": 15,
    "max_connections": 1000,
    "slow_query_log": 1,
    "long_query_time": 1.0
  }
}
```

次に、`db_work/caldera_v80_queries.sql` を開き、①予約語（`` `system` ``, `severity_rank`）の衝突解消、②`GROUP BY` と `ORDER BY` の明示分離、③`utf8mb4` への更新を行って保存します。

```sql
-- Caldera 2層DB (Aurora MySQL 8.0 / utf8mb4 対応版) スキーマ＆集計クエリ定義

CREATE TABLE IF NOT EXISTS core_db_service_catalog (
    sys_code CHAR(3) PRIMARY KEY,
    `system` VARCHAR(64) NOT NULL,
    severity_rank INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

-- テナント別の未通知インシデント件数集計（GROUP BY 内の暗黙 ASC を廃止し ORDER BY へ分離）
SELECT
    i.tenant,
    c.`system`,
    c.severity_rank,
    COUNT(*) AS pending_cnt
FROM core_db_incidents i
JOIN core_db_service_catalog c
    ON i.sys_code = c.sys_code
WHERE i.notify_state = 'PENDING'
GROUP BY i.tenant, c.`system`, c.severity_rank
ORDER BY i.tenant ASC, c.severity_rank ASC;
```

---

## Step 3. 事前互換性チェッカーを再実行してオールグリーンを確認する！

```bash
python3 05_playground/scripts/check_mysql_upgrade_compat.py   --params db_work/caldera_aurora80_params.json   --sql db_work/caldera_v80_queries.sql
```

**`✅ PASS: Aurora MySQL 8.0 パラメータグループおよび全SQL/DDLの互換性検証に合格しました！`** と表示されればクリアです！

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add db_work/caldera_aurora80_params.json db_work/caldera_v80_queries.sql
git commit -m "Course 3 Vol.2 第1コマ：Caldera Aurora MySQL 8.0 パラメータ移行と新予約語・廃止SQL改修"
git push -u origin feature/c3vol2-aurora80-precheck
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
