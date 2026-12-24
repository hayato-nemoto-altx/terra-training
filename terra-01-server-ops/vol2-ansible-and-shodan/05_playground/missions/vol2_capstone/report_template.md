# Course 1 / Vol.2 総仕上げ演習 本番構築・公開ポートゼロ監査レポート

- **実施日**：2026-MM-DD
- **対象テナント / ホスト**：`MeridianTravel` (`meridiantravel`) / `flc-prd-gce01` (`198.51.100.80`)
- **作業ブランチ**：`feature/c1vol2-capstone-meridian`

---

## 1. Ansible Playbook の冪等性と機密保護・Handler 設計

- **宣言型モジュール採用と2回連続実行（冪等性）の確認結果**：
  - TODO: `shell:` モジュールを避けて `apt` / `template` / `cron` / `ufw` を使った理由と、2回目実行時の `changed` 件数結果を記載してください
- **Datadog API キー保護と `handlers` の役割**：
  - TODO: `DD_API_KEY` を YAML に直書きせず注入した方法（`lookup` / `no_log`）と、`handlers` を使うメリットを記載してください

---

## 2. Shodan 公開ポート露出ゼロ監査（`198.51.100.80`）

- **リリース後確認に使用する Shodan 検索クエリ / InternetDB エンドポイント**：
  - TODO: `198.51.100.80` の公開ポートを確認するための Shodan 検索クエリ（`ip:198.51.100.80` 等）および InternetDB URL を記載してください
- **UFW 適用後のポート公開状態**：
  - TODO: 外部（`0.0.0.0/0`）へ公開されるポート（`443/tcp` のみ）と、`22/tcp`・`10050/tcp` の制限先ネットワークを記載してください

---

## 3. PRセルフレビュー確認

- **機密ファイル未混入チェック**：
  - TODO: `git status` と `Files changed` で `.env` や `tmp_out/` が混入していないことの確認結果を記載してください
