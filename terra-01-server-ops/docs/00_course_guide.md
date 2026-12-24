# 00. Course 1 学習ガイド（全体アーキテクチャとローカル検証環境の進め方）

このドキュメントでは、Course 1（`terra-01-server-ops`）が Terra 全体構成図のどの部分を担っているかと、手元のPCで安全に進めるためのルールを整理します。

---

## 1. Terra 全体構成図における Course 1 の担当領域

```text
[監視対象サーバ群 (Ubuntu / EC2 / GCE 想定)]
  ├─ Mesa 開発環境 : msa-dev-eap01 / msa-dev-eng01 / cld-dev-db01
  └─ MSP契約顧客   : flc-prd-wrk01 (tenant: atlascargo) 等
        ▲                          │
        │ ① Vol.2: Ansible で      │ ② Vol.1: Zabbix Agent2 (10050/tcp) で
        │    Agent & Robin 一括配備 │    リソース・プロセス死活を常時監視
        │                          ▼
[デプロイ拠点]              [Zabbix Server 7.0 LTS]
                                   │ ③ 障害/復旧時にアクションスクリプト実行
                                   │    api_type: "zabbix_action"
                                   │    User-Agent: Terra-Zabbix-Sender/1.0
                                   │    X-Terra-Signature: HMAC-SHA256
                                   ▼
                     [境界検問: Canyon (cny)] ──▶ [中核監視基盤: Mesa (msa)]

                     🔍 Vol.2 後半: Shodan で外側から監査！
                        「22 / 3306 / 10050 番ポートが 0.0.0.0/0 に露出していないか？」
```

SaaS型の Datadog と並び、オンプレミス機器やMSP契約顧客システム、そして統合監視基盤 `Mesa` 自身の外形・死活監視では OSS の **Zabbix** が広く使われています。Zabbix 単体でメールを飛ばすのではなく、**カスタムアクションスクリプトから `Canyon` の検問（User-Agent ＆ HMAC署名）を通して `Mesa` 取込APIへ集約する仕組み** を構築するのが Vol.1 のミッションです。

---

## 2. リポジトリ準備と学習サイクル（Course 0 と共通）

1. **自分専用の `Private` リポジトリを作成して進める**
   GitHub 上で `Use this template`（または新規空リポジトリへの初回 Push）を使い、必ず公開範囲を **`Private`** にした自分専用リポジトリ（例：`my-terra-01-server-ops`）で作業します。
2. **コマンド実行前に必ず対象巻フォルダへ `cd` する**
   - Vol.1 に取り組むとき：`cd vol1-zabbix-monitoring`
   - Vol.2 に取り組むとき：`cd ../vol2-ansible-and-shodan`
   （※サブフォルダ内での `git init` は厳禁です。）
3. **Docker 利用環境と Docker 制限環境の両対応**
   - **Docker が使える方**：`05_playground/docker-compose.yml` で本物の Zabbix 7.0 LTS（Server / Web / MySQL / Agent2）と `Mesa` 模擬受口コンテナを起動して学習できます。
   - **社内PC制限等で Docker が使えない方**：`05_playground/scripts/mock_mesa_receiver.py --with-mock-zabbix-api --daemon` を実行すると、Python 3 標準ライブラリだけで **Zabbix 7.0 互換 JSON-RPC API（ポート `18080`）と `Mesa` 取込API（ポート `18081`）** がローカル起動し、全6コマのスクリプト実装・テスト・自動採点を100%同じ手順で完走できます。
4. **機密情報の保護（`.env` 分離）**
   Webhook 署名用の共有シークレット（`ZABBIX_WEBHOOK_SECRET`）や Zabbix API トークンは `.env`（Git除外対象）または環境変数で渡し、スクリプトや JSON 内に直書きしないでください。
