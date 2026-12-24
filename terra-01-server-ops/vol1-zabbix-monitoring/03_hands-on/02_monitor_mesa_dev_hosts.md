# 第2コマ：Zabbix を使った Mesa 開発環境（取込AP / Engine / DB）の監視登録（約35分）

「監視基盤 `Mesa` 自身が落ちたときに誰が検知するのか？」——その答えが、独立した Zabbix Server からの相互監視です。
第2コマでは、`Mesa` 開発環境を構成する3つのコアコンポーネント（**取込AP `msa-dev-eap01`・判定エンジン `msa-dev-eng01`・2層DB `cld-dev-db01`**）を Terra 命名マスター規約に沿って監視ホスト定義へ登録します！

---

## Step 1. 作業ブランチを切り、不完全なスターター定義を確認する

```bash
git checkout main
git pull origin main
git checkout -b feature/c1vol1-mesa-dev-hosts

mkdir -p configs
cp 05_playground/sample_configs/mesa_hosts_starter.json configs/mesa_dev_hosts.json
```

まずはコピーした直後の状態で検査スクリプトを走らせてみましょう！

```bash
python3 05_playground/scripts/inspect_zabbix_config.py   --mode hosts   --file configs/mesa_dev_hosts.json
```

エラー指摘が出ましたね！`configs/mesa_dev_hosts.json` を開くと、現在は `msa-dev-eap01` の1台しか書かれておらず、しかもエージェント待受ポートが誤って `10051`（Server側のポート）になっていたり、共通タグが欠けていたりします。

---

## Step 2. `Mesa` 開発環境3ホストの監視定義を完成させる

VS Code で `configs/mesa_dev_hosts.json` を開き、以下の仕様を満たす3ホスト定義に書き換えて保存しましょう。

1. **エージェントパッシブ待受ポート**：すべて **`10050`**（`10051` から修正）
2. **登録する3ホスト（Terra 識別子規約 `{sys_code}-{env}-{role}{seq}` 準拠）**：
   - **`msa-dev-eap01`**（`system: "mesa"`, `sys_code: "msa"`, 取込AP：死活 `agent.ping`、CPU `system.cpu.util`、HTTPポート8081死活 `net.tcp.service[http,,8081]`）
   - **`msa-dev-eng01`**（`system: "mesa"`, `sys_code: "msa"`, 判定エンジン：死活 `agent.ping`、CPU `system.cpu.util`、エンジンプロセス数 `proc.num[python3]`）
   - **`cld-dev-db01`**（`system: "caldera"`, `sys_code: "cld"`, 2層DB：死活 `agent.ping`、ディスク使用率 `vfs.fs.size[/,pused]`、DBポート死活 `net.tcp.service[tcp,,3306]`）
3. **必須タグ**：全ホストに `tenant: "platform"`, `system`, `sys_code`, `env: "dev"` を付与し、共通テンプレート `"tmpl_linux_terra_base"` をリンクする。

```json
{
  "host_group": "Terra/Platform/Mesa-Dev",
  "hosts": [
    {
      "host": "msa-dev-eap01",
      "visible_name": "[dev] Mesa 取込AP 01",
      "agent_interface": {
        "dns": "msa-dev-eap01",
        "useip": false,
        "port": 10050
      },
      "templates": ["tmpl_linux_terra_base"],
      "items": [
        "agent.ping",
        "system.cpu.util",
        "net.tcp.service[http,,8081]"
      ],
      "tags": {
        "tenant": "platform",
        "system": "mesa",
        "sys_code": "msa",
        "env": "dev"
      }
    },
    {
      "host": "msa-dev-eng01",
      "visible_name": "[dev] Mesa 判定エンジン 01",
      "agent_interface": {
        "dns": "msa-dev-eng01",
        "useip": false,
        "port": 10050
      },
      "templates": ["tmpl_linux_terra_base"],
      "items": [
        "agent.ping",
        "system.cpu.util",
        "proc.num[python3]"
      ],
      "tags": {
        "tenant": "platform",
        "system": "mesa",
        "sys_code": "msa",
        "env": "dev"
      }
    },
    {
      "host": "cld-dev-db01",
      "visible_name": "[dev] Caldera 2層DB Primary 01",
      "agent_interface": {
        "dns": "cld-dev-db01",
        "useip": false,
        "port": 10050
      },
      "templates": ["tmpl_linux_terra_base"],
      "items": [
        "agent.ping",
        "vfs.fs.size[/,pused]",
        "net.tcp.service[tcp,,3306]"
      ],
      "tags": {
        "tenant": "platform",
        "system": "caldera",
        "sys_code": "cld",
        "env": "dev"
      }
    }
  ]
}
```
> *(※Docker で Zabbix Web GUI `http://localhost:18080` を動かしている方は、GUI の `Data collection ➔ Hosts` メニューを開き、DNS名 `msa-dev-eap01`・ポート `10050` の画面項目と見比べてみてください！第5コマではこのホスト情報を API から自動操作します。)*

---

## Step 3. 自動検査スクリプトで命名規約・ポート・アイテムを検証して PR マージ！

```bash
python3 -m json.tool configs/mesa_dev_hosts.json > /dev/null
python3 05_playground/scripts/inspect_zabbix_config.py   --mode hosts   --file configs/mesa_dev_hosts.json
```

`✅ PASS` を確認したら、コミット＆プッシュして PR セルフマージを行います。

```bash
git status
git add configs/mesa_dev_hosts.json
git commit -m "Course 1 Vol.1 第2コマ：Mesa 開発環境3ホスト(eap/eng/cld)の Zabbix 監視定義を追加"
git push -u origin feature/c1vol1-mesa-dev-hosts
```
（※マージ後、`git checkout main && git pull origin main` で手元を最新化します。）
