# 第5コマ：Zabbix API を用いたホスト一覧抽出と計画メンテナンス自動登録（約40分）

2層データベース `Caldera`（`cld-dev-db01`）のOSパッチ適用やバージョンアップを行う際、事前に Zabbix 側へ **計画メンテナンス（Maintenance Window）** を登録しておかないと、DB再起動の瞬間に大量の誤報アラートが `Mesa` へ飛んでしまいます。

第5コマでは、Zabbix 7.0 標準の **JSON-RPC 2.0（HTTP Bearer トークン認証）** を使った Python 自動化ツールを完成させ、ホストIDの検索（`host.get`）からメンテナンス期間の自動登録（`maintenance.create`）・結果のエクスポートまでをコードで完結させます！

---

## Step 1. 作業ブランチを切り、Zabbix API サービスが起動していることを確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c1vol1-zabbix-api-maint

mkdir -p scripts_work configs
cp 05_playground/scripts/zabbix_api_starter.py scripts_work/zabbix_maintenance_cli.py
```

`localhost:18080` で Zabbix API（Docker の `zabbix-web` またはローカル模擬デーモン）が動いていることを確認します（未起動の場合は以下でローカル模擬デーモンを起動してください）。

```bash
curl -s http://localhost:18081/health > /dev/null ||   (set -a && source .env && set +a && python3 05_playground/scripts/mock_mesa_receiver.py --with-mock-zabbix-api --daemon)
```

---

## Step 2. スターターの旧式認証バグ（`auth` パラメータ廃止エラー）を確認して直す

まずはコピーした直後の `scripts_work/zabbix_maintenance_cli.py` をそのまま実行してみましょう！

```bash
set -a && source .env && set +a
python3 scripts_work/zabbix_maintenance_cli.py   --target-host cld-dev-db01   --duration-minutes 60   --output configs/planned_maintenance_cld.json
```

**`Zabbix API Error (-32602): Invalid params. Unexpected parameter "auth" (Zabbix 7.0 requires Authorization: Bearer header!)`** とエラーになりました！
座学③で学んだ通り、スターターコードの `call_zabbix_rpc()` 関数が、古い Zabbix 5.x/6.0 形式の `"auth": token` を JSON ボディに入れて送ってしまっています。

VS Code で `scripts_work/zabbix_maintenance_cli.py` を開き、`call_zabbix_rpc()` 関数の部分を以下のように **JSON ボディから `"auth"` を消し、HTTP ヘッダ `Authorization: Bearer <token>` で渡す Zabbix 7.0 準拠コード** に修正して保存しましょう！

```python
def call_zabbix_rpc(api_url: str, method: str, params: dict, token: str | None = None) -> object:
    payload = {
        "jsonrpc": "2.0",
        "method": method,
        "params": params,
        "id": 1,
    }
    headers = {"Content-Type": "application/json-rpc"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        res_body = json.loads(resp.read().decode("utf-8"))
    if "error" in res_body:
        err = res_body["error"]
        raise RuntimeError(f"Zabbix API Error ({err.get('code')}): {err.get('message')} {err.get('data', '')}")
    return res_body["result"]
```

---

## Step 3. 再実行してホスト抽出 ➔ 計画メンテナンス登録を自動完了させる！

修正した CLI をもう一度実行します！

```bash
python3 scripts_work/zabbix_maintenance_cli.py   --target-host cld-dev-db01   --duration-minutes 120   --output configs/planned_maintenance_cld.json
```

今度は以下の3ステップが一瞬で自動実行されます。
1. `user.login`（または `ZABBIX_API_TOKEN`）でトークンを取得
2. `host.get` で全登録ホスト一覧と対象 `cld-dev-db01` の `hostid` を特定（もし Docker Zabbix 初期状態で `cld-dev-db01` が未登録の場合は自動でホスト登録も補完）
3. `maintenance.create` で2時間（7200秒）の計画メンテナンスウィンドウを登録し、監査記録を `configs/planned_maintenance_cld.json` に保存（トークン文字列は一切ファイルに出力されません！）

生成された `configs/planned_maintenance_cld.json` を確認し、自動検査を通しましょう。

```bash
cat configs/planned_maintenance_cld.json
python3 05_playground/scripts/inspect_zabbix_config.py   --mode maintenance   --file configs/planned_maintenance_cld.json   --script scripts_work/zabbix_maintenance_cli.py
```

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add scripts_work/zabbix_maintenance_cli.py configs/planned_maintenance_cld.json
git commit -m "Course 1 Vol.1 第5コマ：Zabbix 7.0 Bearer認証対応の計画メンテナンス自動登録CLIを実装"
git push -u origin feature/c1vol1-zabbix-api-maint
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
