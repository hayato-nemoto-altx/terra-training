# 第6コマ：Vol.1 総仕上げ演習（新規監視対象ホスト追加と Mesa 発報テストPR完結）（約45分）

Course 1 / Vol.1 の集大成となる総仕上げミッションです！
社外MSP契約顧客 **`AtlasCargo`（テナント：`atlascargo` / コード：`atc`）** 向けに新設された高速取込リレーワーカーサーバ **`flc-prd-wrk01`（システム：`falcon` / コード：`flc`）** を Zabbix 監視対象に追加し、障害発生から `Mesa` 取込APIへの `zabbix_action` 発報・復旧通知までを一気通貫で検証して Pull Request を完結させましょう！

---

## ミッション要件の確認

VS Code で以下の2ファイルを開いて仕様を確認してください。
1. **総仕上げ演習 要件定義書**：`05_playground/missions/vol1_capstone/mission_brief.md`
2. **検証サマリーレポート雛形**：`05_playground/missions/vol1_capstone/report_template.md`

---

## Step 1. 作業ブランチを切り、ディレクトリとレポート雛形を準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/c1vol1-capstone-atlascargo

mkdir -p configs/hosts action_work reports
cp 05_playground/missions/vol1_capstone/report_template.md reports/vol1_capstone_report.md
```
（※第4コマで完成させた `action_work/send_to_mesa.sh` が手元にあることを確認してください。）

---

## Step 2. 3つの成果物を準備・検証する

`mission_brief.md` の仕様に沿って、以下の3点を揃えます。

### ① 新規ホスト監視定義：`configs/hosts/flc_prd_wrk01.json`
* `host`: `"flc-prd-wrk01"`
* `host_group`: `"Terra/MSP/AtlasCargo-Prd"`
* `agent_interface`: `dns: "flc-prd-wrk01"`, `useip: false`, **`port: 10050`**
* `templates`: `["tmpl_linux_terra_base"]`
* `items`: `["agent.ping", "system.cpu.util", "vfs.fs.size[/,pused]", "proc.num[falcon-relay]"]`（4アイテムすべてを含むこと）
* `tags`:
  - `"tenant": "atlascargo"`
  - `"system": "falcon"`
  - `"sys_code": "flc"`
  - `"env": "prd"`
  - `"managed_by": "zabbix"`

### ② カスタムアクションスクリプト：`action_work/send_to_mesa.sh`
* 第4コマで実装した、`User-Agent: Terra-Zabbix-Sender/1.0`・`X-Terra-Signature`（HMAC-SHA256）・`PROBLEM`➔`trigger` / `RESOLVED`➔`resolve` 変換・特殊文字対応JSONシリアライズを備えたスクリプト。

### ③ 検証サマリーレポート：`reports/vol1_capstone_report.md`
* テンプレート内の `TODO:` をすべて自分の言葉で記入します（パッシブポート `10050` の外部非公開原則、5分平均＋ヒステリシス＋`nodata` の設計理由、`Canyon` 署名検証と Zabbix 7.0 Bearer 認証のポイント）。

---

## Step 3. 総仕上げセルフチェッカーで E2E 実動テストを実行する！

以下のコマンドを実行すると、ホスト定義スキーマ検査・レポート検査に加え、内部で `Canyon`/`Mesa` 検証サーバを立ち上げて **`flc-prd-wrk01` の障害発報（`Disaster` ➔ `critical` / `trigger`）と復旧（`RESOLVED` ➔ `resolve`）が実際に `action_work/send_to_mesa.sh` から正しく届くか** まで一括で自動テストされます！

```bash
python3 05_playground/scripts/inspect_zabbix_config.py   --mode capstone   --file configs/hosts/flc_prd_wrk01.json   --action-script action_work/send_to_mesa.sh   --report reports/vol1_capstone_report.md
```

**`🎉 Course 1 / Vol.1 総仕上げ演習の全検査項目をクリアしました！`** と表示されるまで仕上げましょう！

---

## Step 4. デーモン・コンテナを片付け、PR セルフレビュー＆セルフマージで完走する

起動していた検証環境を綺麗に停止しておきます。
- **Docker の方**：`docker compose -f 05_playground/docker-compose.yml down`
- **ローカル模擬デーモンの方**：`python3 05_playground/scripts/mock_mesa_receiver.py --stop-daemon`

`git status` で `.env` や `tmp_out/` が含まれていないことを確認し、コミット＆プッシュして PR セルフマージを行います。

```bash
git status
git add configs/hosts/flc_prd_wrk01.json         action_work/send_to_mesa.sh         reports/vol1_capstone_report.md
git commit -m "Course 1 Vol.1 総仕上げ：AtlasCargo Falcon ワーカー監視登録と Mesa 連携テストを完了"
git push -u origin feature/c1vol1-capstone-atlascargo
```

GitHub で PR の `Files changed` をセルフレビューして `main` へマージし、`git checkout main && git pull origin main` を実行してください。

**Course 1 / Vol.1（Zabbix構築 ＆ Mesa アクション連携編）完走おめでとうございます！**
次の **Vol.2（`vol2-ansible-and-shodan`）** では、こうした監視対象サーバ群に対して **Ansible Playbook でエージェントや定期スクリプトを一括配備する構成管理** と、**Shodan を使って管理ポート（`22` / `3306` / `10050`）がインターネットに露出していないかを監査・遮断するセキュリティ実践** へ進みます！
