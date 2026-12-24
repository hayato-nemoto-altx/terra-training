-- ⚠️ 第1コマ改修用スターター：MySQL 5.7 では動いていたが MySQL 8.0 で構文エラー・非推奨になる箇所が3つあります！
--   1. 新予約語 `system` と `rank` がバッククォートなしでそのままカラム名に使われている
--   2. `GROUP BY ... ASC` (暗黙ソート指定) は MySQL 8.0 で完全廃止された
--   3. `DEFAULT CHARSET=utf8` (3バイト utf8mb3) が使われている

CREATE TABLE IF NOT EXISTS core_db_service_catalog (
    sys_code CHAR(3) PRIMARY KEY,
    system VARCHAR(64) NOT NULL,
    rank INT(11) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

SELECT
    i.tenant,
    c.system,
    c.rank,
    COUNT(*) AS pending_cnt
FROM core_db_incidents i
JOIN core_db_service_catalog c
    ON i.sys_code = c.sys_code
WHERE i.notify_state = 'PENDING'
GROUP BY i.tenant ASC, c.system, c.rank;
