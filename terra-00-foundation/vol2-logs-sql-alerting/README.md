# 【Course 0 / Vol.2】ログ読解・2層DB SQL・アラート設計の基本動作（全6コマ）

ようこそ！このフォルダ（`vol2-logs-sql-alerting/`）は、`terra-00-foundation` の **第2巻（Vol.2）** です。

Vol.1 で身につけた Git/PR 運用と Linux/Docker の基本動作をベースに、本巻では **「事業サービス（`TerraMart`）が出力する構造化JSONログの読解」「統合監視基盤 `Mesa` の裏側にある2層データベース `Caldera`（`event_db` / `core_db`）のSQL調査」「誤報も検知漏れもないアラート閾値・通知設計」** を一気通貫で習得します。

> [!TIP]
> **追加ソフトや外部DBのインストールは一切不要です！**
> 本巻のログ検査ツールおよび `Caldera` 2層DBシミュレータは、すべて **Python 3 標準ライブラリ（内蔵 `sqlite3` 等）のみ** で動作します。手元のターミナルだけで本番さながらの2層テーブル結合（`JOIN`）やアラートシミュレーションを実行できます。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[Git・Linux・Docker・SQL・Terraform の超入門ガイド](../docs/02_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.2のゴールと Terra アラートデータフロー）](./00_intro/00_README.md)**
2. **座学編（まずはデータ構造と監視の原則を掴もう）**
   - [2-1. Terra エコシステム全体像と Caldera 2層DB（event_db / core_db）の仕組み](./01_lecture/01_terra_ecosystem_and_2tier_db.md)
   - [2-2. クラウド・業務アプリ（Cheetah / Bison / Beaver）の構造化JSONログ読解](./01_lecture/02_structured_json_logs.md)
   - [2-3. 誤報（オオカミ少年）と検知漏れ（サイレント障害）を防ぐ監視設計原則](./01_lecture/03_alert_design_principles.md)
3. **[環境準備編（Python 3・SQLite動作確認と作業ディレクトリの移動）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 30〜45分 × 全6コマ）**
   - [第1コマ：TerraMart 業務アプリ＆クラウドJSONログの読解と抽出（約30分）](./03_hands-on/01_read_terramart_json_logs.md)
   - [第2コマ：Caldera 2層DB（event_db ➔ core_db）のSQL追跡と未処理滞留の特定（約35分）](./03_hands-on/02_caldera_2tier_db_sql_trace.md)
   - [第3コマ：誤報をなくせ！環境分離（env:prd）と自動リトライ途中の除外（約35分）](./03_hands-on/03_reduce_alert_noise.md)
   - [第4コマ：検知漏れを防げ！クエリ条件の落とし穴とフラッピングSQL集計（約35分）](./03_hands-on/04_prevent_missed_alerts.md)
   - [第5コマ：Warning/Critical段階閾値と初動対応につながる通知テンプレート設計（約40分）](./03_hands-on/05_thresholds_and_actionable_notice.md)
   - [第6コマ：Vol.2 総仕上げ演習（Otter パイプライン監視設計・Caldera 通知失敗SQL監査・PR完結）（約45分）](./03_hands-on/06_vol2_capstone_mission.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
