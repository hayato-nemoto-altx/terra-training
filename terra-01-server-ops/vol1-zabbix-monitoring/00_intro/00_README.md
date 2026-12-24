# Vol.1 の目的と Zabbix ➔ Mesa 連携フロー

基盤技術チーム（`@platform-ops`）では、2つの目的で **Zabbix** を運用しています。
1. **サービス・MSP顧客サーバのリソース／死活監視**：顧客環境やGCE/EC2上のUbuntuサーバに Zabbix Agent を入れ、プロセス停止・CPU/ディスク逼迫・ポート死活を監視する。
2. **監視基盤 `Mesa` 自身の相互監視**：「もし `Mesa` の取込APや判定エンジン、2層DB `Caldera` 自身が落ちたら誰が気づくのか？」という問題に対し、独立した Zabbix Server から `Mesa` 環境を常時監視する。

---

## Vol.1 修了時の到達ゴール

1. **Zabbix コンポーネント構成と通信ポートの理解**
   - Zabbix Server（`10051/tcp`）、Zabbix Agent2（`10050/tcp`）、Zabbix Web（JSON-RPC エンドポイント `/api_jsonrpc.php`）、バックエンドDBの役割分担と通信方向を正確に説明できる。
2. **Terra 規約に沿ったホスト・テンプレート・トリガー設計**
   - `{sys_code}-{env}-{role}{seq}` のホスト識別子と必須共通タグ（`tenant`, `system`, `sys_code`, `env`）を付与したホスト／テンプレート定義を設計できる。
   - 単発スパイク誤報を防ぐ期間平均（`avg(...,5m)`）、エージェント途絶を検知する `nodata(...,3m)`、フラッピングを防ぐ復旧条件（Recovery expression）を組み込める。
3. **カスタムアクションスクリプトによる `Mesa` 取込APIへの安全なアラート連携**
   - Zabbix の障害検知（`PROBLEM`）と復旧（`RESOLVED`）マクロを受け取り、JSONエスケープ事故を防ぎながら `User-Agent: Terra-Zabbix-Sender/1.0` と `X-Terra-Signature`（HMAC-SHA256署名）を付与して `Mesa`（`/ingest`）へ `api_type: "zabbix_action"` を送信できる。
4. **Zabbix API（JSON-RPC 2.0）による運用作業のコード自動化**
   - Web GUI の手作業に頼らず、Python から Zabbix 7.0 標準の Bearer トークン認証で `host.get` や `maintenance.create`（計画メンテナンス静観登録）を自動実行できる。

---

## 作業ディレクトリの注意

コマンドを実行する際は、必ずターミナルで **`cd vol1-zabbix-monitoring`** に移動した状態で作業してください。
