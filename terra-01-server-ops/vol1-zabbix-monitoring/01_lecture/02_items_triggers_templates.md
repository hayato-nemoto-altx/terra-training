# 座学②：ホスト・アイテム・トリガー・テンプレートの設計指針

Zabbix で監視を設定するとき、いきなり個別のサーバ（ホスト）に1つずつ監視項目を手入力してはいけません。数十台・数百台に増えても破綻しないよう、Zabbix 固有の4階層モデルとトリガー設計の原則を押さえます。

---

## 1. Zabbix の4階層モデル（ホスト・アイテム・トリガー・テンプレート）

| 用語 | 役割 | Terra での具体例 |
| :--- | :--- | :--- |
| **ホスト（Host）** | 監視対象のサーバやネットワーク機器1台1台。Terra 規約では `{sys_code}-{env}-{role}{seq}` で命名し、タグを付与する。 | `msa-dev-eap01`, `msa-dev-eng01`, `cld-dev-db01` |
| **アイテム（Item）** | ホストから定期収集する「生データ（メトリクス）」の定義。それ自体は正常/異常の判断を持たない。 | `system.cpu.util`（CPU使用率）、`proc.num[python3]`（プロセス数）、`net.tcp.service[http,,8081]`（HTTPポート死活） |
| **トリガー（Trigger）** | アイテムの値を評価し、「どんな条件を満たしたら障害（PROBLEM）とするか」を定める論理式と深刻度（Severity）。 | `avg(/tmpl_linux_terra_base/system.cpu.util,5m) >= 85`（深刻度：`High`） |
| **テンプレート（Template）** | アイテム・トリガー・グラフをひとまとめにした「監視セットの設計図」。ホストにリンクするだけで監視が一括適用される。 | `tmpl_linux_terra_base`, `tmpl_mesa_app_health` |

---

## 2. 誤報と検知漏れを防ぐ Zabbix トリガー式の3つの鉄則

`Course 0 / Vol.2` で学んだ監視設計の原則を、Zabbix の最新トリガー構文（Zabbix 5.4〜7.0 標準の `/host/key` 構文）に落とし込みます。

### ① `last()` 単発判定を避け、`avg(..., 5m)` や `max(..., 3m)` を使う
* **悪い例（瞬間スパイク誤報）**：`last(/tmpl_linux_terra_base/system.cpu.util) >= 85`
  * たった1回の計測で CPU が 86% になった瞬間に発報してしまいます。
* **良い例（継続高負荷のみ検知）**：`avg(/tmpl_linux_terra_base/system.cpu.util,5m) >= 85`
  * 直近5分間の平均値が 85% 以上になり続けた本物の高負荷だけを発報します。

### ② 復旧条件式（Recovery expression）でヒステリシス（マージン）を設ける
発報閾値が `85%` のままだと、CPU が `84.9% ⇔ 85.1%` を往復するたびに「障害発生！」「復旧しました！」「また障害発生！」と通知が連発（フラッピング）します。
* **Problem expression（発報条件）**：`avg(/tmpl_linux_terra_base/system.cpu.util,5m) >= 85`
* **Recovery expression（復旧条件）**：`avg(/tmpl_linux_terra_base/system.cpu.util,5m) <= 75`
このように「85%以上で発報し、75%以下まで十分下がりきったら復旧とみなす」設計が実務の定石です。

### ③ エージェント停止・ネットワーク断を見逃さない `nodata()` トリガー
CPU監視だけを設定していると、**サーバごと電源が落ちてデータが1件も届かなくなったときに「CPUが85%を超えていないから正常！」と沈黙してしまう罠** があります。
必ず `agent.ping` アイテムに対して **`nodata(/tmpl_linux_terra_base/agent.ping,3m) = 1`**（3分間データが途絶したら `Disaster` または `High` 発報）をセットで組み込みます。
