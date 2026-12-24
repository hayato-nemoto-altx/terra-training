# Course 5 / Vol.1 総仕上げ演習：新規テナント TerraStay 通知ルール追加と Mesa 改修パイプライン結合検証

## ミッション背景
自社グループの宿泊・予約サービス **`TerraStay`（テナント：`terrastay` / 3文字コード：`tst`）** を統合監視基盤 `Mesa` の自動通知対象へ追加します。
第1〜5コマで実装・検証した仕様台帳・`Canyon`/`Raven` 3段検問・MSP顧客2社（`AtlasCargo` / `MeridianTravel`）の起票テンプレ・`Zenith` 障害報 Upsert・重要度エスカレーション対応済み `Mesa` 判定エンジン（＋回帰テスト）とあわせて、**`TerraStay` 向け Backlog テンプレートとルーティング設定** を追加し、フルパイプライン結合テストを通過させて Pull Request を完結させてください。

---

## 作成・提出する成果物一覧

1. **`Mesa` 仕様マトリクス台帳（第1コマ）**：`configs/mesa_feature_matrix.json`
2. **`Canyon` / `Raven` 3段検問モジュール（第2コマ）**：`mesa_work/canyon_guard.py`
3. **`TerraStay` 追加済みテナント別起票テンプレート＆ルーティング（第3コマ＋第6コマ新規追加）**：
   - `templates_work/redmine_atlascargo.json`（Redmine `project_id: "atc-infra-ops"`）
   - `templates_work/backlog_meridiantravel.json`（Backlog `projectKey: "MRD_OPS"`）
   - **`templates_work/backlog_terrastay.json`**（★新規作成：Backlog `projectKey: "TST_SRE"`, `issueTypeName: "インシデント"`, `tenant: "terrastay"`、未展開変数ゼロ）
   - **`configs/raven_tenant_routing.json`**（`terramart`, `atlascargo`, `meridiantravel` に加え、4つ目の `"terrastay"`［`tenant_code: "tst"`, `ticket_system: "backlog"`, `template_file: "templates_work/backlog_terrastay.json"`］を登録）
4. **`Zenith` コンテンツ障害報インジェスタ（第4コマ）**：`mesa_work/zenith_report_ingestor.py`
5. **重要度エスカレーション突破対応 `Mesa` 判定エンジン ＆ 自動回帰テスト（第5コマ）**：
   - `mesa_work/judge_engine.py`
   - `mesa_work/test_judge_regression.py`
6. **総仕上げ検証サマリーレポート**：`reports/vol1_capstone_report.md`（`report_template.md` の `TODO:` をすべて記入）
