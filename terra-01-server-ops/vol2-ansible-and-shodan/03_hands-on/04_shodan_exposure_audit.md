# 第4コマ：Shodan 検索クエリと InternetDB API による外部公開ポート露出調査（約35分）

ここまで監視エージェントを全台へ綺麗に配備できるようになりましたが、インフラ運用で絶対に忘れてはいけないのが **「外の世界（インターネット）から見て、開けてはいけない管理ポートが露出していないか？」** の確認です。

第4コマでは、**Shodan** の検索クエリ構文と公式無料の **Shodan InternetDB API** の仕組みを使い、Terra が保有するグローバルIP台帳（`05_playground/sample_data/public_ip_inventory.json`）を一斉スキャンして、検証環境（`stg`）に潜んでいた **重大なポート公開ミス** を洗い出します！

---

## Step 1. 作業ブランチを切り、保有グローバルIP台帳に対して Shodan 露出監査を実行する

```bash
git checkout main
git pull origin main
git checkout -b feature/c1vol2-shodan-audit
```

まずは保有グローバルIP台帳 `05_playground/sample_data/public_ip_inventory.json` を確認したうえで、同梱の監査ツール `check_shodan_and_ports.py` を実行してみましょう！

```bash
cat 05_playground/sample_data/public_ip_inventory.json

python3 05_playground/scripts/check_shodan_and_ports.py   --ip-list 05_playground/sample_data/public_ip_inventory.json
```
> *(※インターネット接続が可能なPC環境の方は、追加で `curl -s https://internetdb.shodan.io/1.1.1.1 | python3 -m json.tool` を打ってみると、登録不要の本物の Shodan InternetDB API がどのような JSON を返してくるかもその場で体験できます！)*

---

## Step 2. 監査結果から「露出してしまっている危険なホストとポート」を読み解く

ターミナルに出力された4つのグローバルIPの監査結果を詳しく見てください！

| ホスト名 | グローバルIP | 観測された公開ポート (`0.0.0.0/0`) | 監査判定 |
| :--- | :--- | :--- | :--- |
| `cny-prd-apigw01` | `203.0.113.10` | `[443]` | **OK**（API GW の HTTPS のみ公開） |
| `znt-prd-lb01` | `203.0.113.25` | `[443]` | **OK**（ダッシュボード LB の HTTPS のみ公開） |
| **`str-stg-gce01`** | **`198.51.100.42`** | **`[22, 443, 10050]`** | **🚨 NG！SSH(`22`) と Zabbix Agent(`10050`) が全世界に露出！** |
| **`cld-stg-db01`** | **`198.51.100.55`** | **`[3306]`**（`CVE-2024-20994` 警告付き） | **🚨 NG！MySQL(`3306`) が全世界に直結露出！** |

誰かが `stg` 環境の構築テスト中に「一時的に繋がらないから一旦 `0.0.0.0/0` で全部開けて試そう」と設定したまま戻し忘れ、Shodan にインデックスされてしまっていた典型的なインシデントです！

---

## Step 3. 定期監査用の Shodan クエリ定義＆露出調査レポート JSON を作成する

今後この IP 帯（`203.0.113.0/24` および `198.51.100.0/24`）を継続監視するための Shodan 検索クエリと、今回特定した露出ホスト・遮断対象ポートを `audits/shodan_exposure_findings.json` として整理・記録します。

```bash
mkdir -p audits
cat << 'EOF' > audits/shodan_exposure_findings.json
{
  "audit_name": "Terra グローバルIP帯 Shodan 外部公開ポート棚卸し",
  "shodan_queries": {
    "edge_cidr_scan": "net:203.0.113.0/24",
    "stg_ssh_exposure": "net:198.51.100.0/24 port:22",
    "stg_mysql_exposure": "net:198.51.100.0/24 port:3306",
    "stg_zabbix_agent_exposure": "net:198.51.100.0/24 port:10050"
  },
  "exposed_hosts": [
    {
      "host": "str-stg-gce01",
      "public_ip": "198.51.100.42",
      "unauthorized_open_ports": [22, 10050],
      "remediation_policy": "Restrict 22/tcp to bastion 203.0.113.10/32 and 10050/tcp to internal 10.40.0.0/16"
    },
    {
      "host": "cld-stg-db01",
      "public_ip": "198.51.100.55",
      "unauthorized_open_ports": [3306],
      "remediation_policy": "Deny public 3306/tcp completely and allow only internal app subnet 10.40.110.0/24"
    }
  ]
}
EOF

python3 05_playground/scripts/check_shodan_and_ports.py   --ip-list 05_playground/sample_data/public_ip_inventory.json   --verify-findings audits/shodan_exposure_findings.json
```

`✅ PASS (Shodan クエリ構文と全露出ポートの特定が正確です！)` と表示されたら、コミット＆PRセルフマージを行います。次の第5コマで、この2台の危険な公開ポートを Ansible Playbook で一気に塞ぎます！

```bash
git status
git add audits/shodan_exposure_findings.json
git commit -m "Course 1 Vol.2 第4コマ：Shodan 検索クエリ定義と公開ポート露出監査結果を記録"
git push -u origin feature/c1vol2-shodan-audit
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
