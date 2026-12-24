# 座学①：Datadog Agent の構造と Terra 共通タグ（tenant/system/sys_code/env）設計

## 1. Zabbix Agent と Datadog Agent の通信モデルの違い

`Course 1` で扱った Zabbix のパッシブチェックでは、監視サーバ側から各ホストの `10050/tcp` へポーリングしに行きました。
一方、SaaS である **Datadog Agent（v7）** は、各 Ubuntu サーバ（AWS EC2 や GCP GCE）の内部から **外向き HTTPS（`443/tcp` outbound のみ）** で Datadog クラウド（`api.<DD_SITE>`）へメトリクスやログを暗号化送信します。そのため、**監視対象サーバのインバウンドポートをインターネットへ1つも開ける必要がありません**。

```text
┌───────────────── GCE / EC2 Ubuntu Host (例: str-dev-gce01) ─────────────────┐
│                                                                             │
│  [Collector]  (15秒間隔で CPU / Memory / Disk / Process / 各種 Check 収集)  │
│  [DogStatsD]  (127.0.0.1:8125/udp でアプリからのカスタムメトリクスを受信)   │
│  [Logs Agent] (/var/log/... のログファイルを tail してリアルタイム追跡)     │
│        │                                                                    │
│        ▼                                                                    │
│  [Forwarder]  (バッファリングして HTTPS 443 外向き通信でバッチ送信)         │
└────────┼────────────────────────────────────────────────────────────────────┘
         │ HTTPS POST (Header: DD-API-KEY) ※インバウンド開放不要！
         ▼
  ☁️ Datadog SaaS (DD_SITE: datadoghq.com / ap1.datadoghq.com 等)
```

### 現場で一番使う診断コマンド：`sudo datadog-agent status`
Agent を導入したあと「画面にホストが出てこない」「ログだけ届かない」というときは、必ずサーバ上で `datadog-agent status` を確認します。
* **`API Key status`**: `API Key ending with ... is valid` になっているか（`invalid` ならキー誤りか `DD_SITE` 違い）
* **`Logs Agent`**: `LogsProcessed` / `LogsSent` のカウントが増えているか（`0` のままなら `logs_enabled: true` の設定忘れか、ログファイルの読み取り権限不足）

---

## 2. タグが命！Datadog 統合サービスタグと Terra 必須5共通タグ

Datadog は「ホスト名」ではなく **「タグ（Key:Value）」の掛け算** で全データ（メトリクス・ログ・APM・イベント）を串刺し検索・集計するプラットフォームです。

Datadog 標準の **Unified Service Tagging（`env`, `service`, `version`）** と整合させつつ、Terra エコシステムでは以下のタグ付与を全ホスト・全イベントの標準としています。

| タグキー | 役割 | `Strata` GCE Sandbox の例 | `TerraMart` 決済API の例 |
| :--- | :--- | :--- | :--- |
| **`tenant`** | テナント識別（自社事業 / MSP顧客） | `tenant:platform` | `tenant:terramart` |
| **`system`** | システム名（英単語1語） | `system:strata` | `system:bison` |
| **`sys_code`** | 3文字システムコード | `sys_code:str` | `sys_code:bsn` |
| **`env`** | 環境（`dev` / `stg` / `prd` 厳格3文字） | `env:dev` | `env:prd` |
| **`managed_by`** | 構成管理手法 | `managed_by:ansible` | `managed_by:terraform` |
| **`service`** | Datadog 標準サービス識別子 | `service:strata-worker` | `service:bison` |

このタグさえ揃っていれば、第7コマで作る統合ダッシュボード（`Zenith`）上でプルダウンを `tenant:terramart` ➔ `tenant:terrapay` に切り替えるだけで、CPUグラフもエラーログも `Robin` の同期イベントも一瞬で連動して切り替わります！
