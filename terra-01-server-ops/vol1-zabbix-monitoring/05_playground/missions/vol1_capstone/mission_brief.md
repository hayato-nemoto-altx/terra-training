# Course 1 / Vol.1 総仕上げ演習：MSP顧客 AtlasCargo 向け Falcon ワーカー監視追加と Mesa 発報連携

## ミッション背景
社外MSP契約顧客 **`AtlasCargo`（テナント：`atlascargo`）** 向けに、遠隔イベント高速取込リレー **`Falcon`（3文字コード：`flc`）** の本番専用ワーカーサーバ **`flc-prd-wrk01`** が新設されました。
このホストを Zabbix 監視対象として定義し、障害発報および復旧時にカスタムアクションスクリプト経由で中核監視基盤 **`Mesa`** へ `api_type: "zabbix_action"` イベントが正常連携されることを証明してください。

---

## 作成・提出する3つの成果物と仕様

### 成果物①：新規ホスト監視定義 JSON
- **ファイルパス**：`configs/hosts/flc_prd_wrk01.json`
- **必須仕様**：
  - `"host"`: `"flc-prd-wrk01"`（Terra 識別子規約 `{sys_code}-{env}-{role}{seq}` 準拠）
  - `"host_group"`: `"Terra/MSP/AtlasCargo-Prd"`
  - `"agent_interface"`：`{"dns": "flc-prd-wrk01", "useip": false, "port": 10050}`（パッシブ待受ポート `10050`）
  - `"templates"`: `["tmpl_linux_terra_base"]`
  - `"items"`：`["agent.ping", "system.cpu.util", "vfs.fs.size[/,pused]", "proc.num[falcon-relay]"]` の4アイテムすべてを含むこと
  - `"tags"`：必須5共通タグ（`"tenant": "atlascargo"`, `"system": "falcon"`, `"sys_code": "flc"`, `"env": "prd"`, `"managed_by": "zabbix"`）をすべて含むこと

### 成果物②：カスタムアクションスクリプト
- **ファイルパス**：`action_work/send_to_mesa.sh`
- **必須仕様**：
  - `Canyon` 許可 `User-Agent`（`Terra-Zabbix-Sender/1.0`）および `X-Terra-Signature`（`ZABBIX_WEBHOOK_SECRET` による HMAC-SHA256 署名）を付与すること（シークレットの直書きは厳禁！）。
  - `PROBLEM` ➔ `"status": "trigger"`、`RESOLVED` ➔ `"status": "resolve"`、および Zabbix 深刻度（`Disaster`/`High` ➔ `"critical"`, `Average`/`Warning` ➔ `"warning"`）の正規化を行い、特殊文字を含むトリガー名でも JSON が壊れないこと。

### 成果物③：検証サマリーレポート
- **ファイルパス**：`reports/vol1_capstone_report.md`（`report_template.md` をコピーして記入）
- **必須仕様**：テンプレート内の `TODO:` をすべて自分の言葉で記入し、全3セクションを完成させること。
