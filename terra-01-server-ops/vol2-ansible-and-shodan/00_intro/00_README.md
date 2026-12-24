# Vol.2 の目的とデプロイ＆外部露出監査の全体像

クラウド上にサーバを構築したあと、「OS内部のパッケージ・監視エージェント・定期ジョブ・OSファイアウォール」をコードで統一管理するのが **Ansible** の役割であり、「外の世界（インターネット）から見て危険なポートが開いていないか」を攻撃者目線で常時チェックするのが **Shodan** 監査の役割です。

---

## Vol.2 修了時の到達ゴール

1. **Ansible のエージェントレス構造と Inventory 環境分離**
   - デプロイ拠点（Control Node）から SSH 経由で複数の管理対象サーバ（Managed Nodes）を操作する仕組みを理解し、`dev` / `prd` や役割グループ（Web / 取込AP / DB / GCEワーカー）ごとに Terra 共通タグ変数を整理した Inventory を設計できる。
2. **冪等（Idempotent）な Playbook・Jinja2 テンプレート・Handler の実装**
   - `shell:` モジュールの乱用を避け、`apt` / `copy` / `template` / `cron` / `service` / `ufw` モジュールを使って「何回流しても2回目以降は `changed=0` になる安全な Playbook」を作成できる。
   - GCE 想定の Ubuntu ホスト群へ **Zabbix Agent2** と **Datadog Agent**（Sandbox 監視用タグ・環境変数経由の `DD_API_KEY` 注入）を一括導入し、設定変更時のみ `handlers` でサービス再起動をかけられる。
3. **Shodan による外部公開ポート監査とファイアウォール自動是正**
   - Shodan の検索フィルタ（`net:`, `port:`, `product:`）と登録不要の公式 **Shodan InternetDB API** を使い、自社・MSP顧客のグローバルIPに管理ポート（`22` SSH / `3306` MySQL / `10050` Zabbix Agent）が露出していないかを調査できる。
   - 露出ミスを発見した際、手作業の場当たり対応ではなく Ansible Playbook（`ufw` 最小権限ルール）で即座に遮断し、再監査で公開管理ポートゼロを証明できる。

---

## 演習の舞台：デプロイ拠点 ➔ Ubuntu サーバ群 ➔ Shodan 外形監査

```text
[デプロイ拠点 (Ansible Control Node)]
   │
   │ SSH 一括構成管理 (Playbook 適用: 第1・2・3・5コマ)
   ├──▶ msa-dev-eap01 (Mesa 取込AP)       : Zabbix Agent2 + Datadog Agent
   ├──▶ msa-dev-web01 (Mesa 管理Web)      : 両Agent + Robin 毎分同期ジョブ (cron)
   ├──▶ str-stg-gce01 (Strata GCE Ubuntu) : 両Agent + Robin + UFW 境界制限
   └──▶ cld-stg-db01  (Caldera DBホスト)  : Zabbix Agent2 + MySQL 3306 内部限定化
                                                  ▲
                                                  │ 外側（インターネット）から露出スキャン監査！
                                           [Shodan / InternetDB API] (第4・5・6コマ)
                                           「22 / 3306 / 10050 が 0.0.0.0/0 に開いていないか？」
```

---

## 作業ディレクトリの注意

この巻のコマンドを実行する際は、必ずターミナルで **`cd vol2-ansible-and-shodan`** に移動した状態で作業してください（Vol.1 からの移動時は `cd ../vol2-ansible-and-shodan`）。
