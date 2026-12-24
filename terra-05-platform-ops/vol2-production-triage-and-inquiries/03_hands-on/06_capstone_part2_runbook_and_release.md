# 第6コマ：【総合演習・後編】本番リリース作業手順書（Shodan確認・切り戻し基準付きRunbook）作成とPRセルフマージ（約45分）

いよいよ **全83コマの最終コマ** です！
第5コマで組み上げた `TerraPay` 専用リレーサーバ `flc-prd-pay01`（グローバルIP：`203.0.113.88`）のインフラ・構成管理コードと `Raven` 失敗検知モニターを安全に商用環境へ投入するための **本番リリース作業手順書（Release Runbook）** を作成し、最終総合セルフチェッカーを通過させて Pull Request をマージします！

---

## Step 1. 本番リリース作業手順書（Runbook）テンプレートを準備する

第5コマのブランチ（`feature/c5vol2-grand-finale-release`）にいることを確認し、テンプレートを `reports/final_capstone_release_runbook.md` にコピーします。

```bash
cp 05_playground/templates/release_runbook_template.md reports/final_capstone_release_runbook.md
```

---

## Step 2. 全5章の本番リリース手順書を完成させる

VS Code で `reports/final_capstone_release_runbook.md` を開き、これまでの全コースで学んだ実務原則を結集して `TODO:` をすべて自分の言葉で記入し保存してください。

### Runbook 必須記載チェックリスト（採点対象）
1. **第1章：変更概要と対象アーキテクチャ**
   - 新設ノード `flc-prd-pay01`（グローバルIP `203.0.113.88`、`tenant:terrapay` / `sys_code:flc` / `env:prd`）、専用 SQS `gal-prd-sqs-tpy`（＋DLQ）、および `Raven` 通知失敗モニターの導入目的を明記する。
2. **第2章：作業前の事前確認（Pre-flight Check）**
   - `.env` や秘密鍵が Git に未混入であること（`git status`）、リリース中の不要発報を防ぐ **号機限定 Downtime（`host:flc-prd-pay01`＋終了時刻明示）**、および `terraform plan` での **`0 to destroy`（既存リソース破壊ゼロ）** の確認を明記する。
3. **第3章：リリース実施手順（Step-by-Step）**
   - ① Terraform 適用（SG・SQS+DLQ 作成）➔ ② Ansible Playbook 適用（`harden_flc_pay.yml` の2回実行による `changed=0` 冪等性確認と UFW 有効化）➔ ③ `Raven` 自己監視モニター有効化 ➔ ④ 適用完了直後の GitHub PR `main` マージ（ドリフト防止）。
4. **第4章：リリース後の正常性確認 ＆ Shodan 外部公開ポート露出監査（★最重要！）**
   - **Shodan / InternetDB による外部露出ゼロ監査**：対象グローバルIP **`203.0.113.88`** に対して Shodan クエリ（`ip:203.0.113.88`）および `https://internetdb.shodan.io/203.0.113.88` で外部観測ポートを確認し、**公開ポートが `443` のみであり、管理ポート（`22` / `3306` / `10050`）の露出が `0件` であること** を確認する手順を必ず記載する。
   - テストアラート1件を投入し、`Caldera` 2層DB（`event_db.raw_events` ➔ `core_db.incidents`）まで `ERROR` なく格納されることの確認。
5. **第5章：定量的な切り戻し判断基準とロールバック手順**
   - 具体的な数値基準（例：「リリース後15分以内に `5xx` エラー率が `1%` 以上発生」「SQS DLQ に `1件` 以上滞留」「意図しない誤発報が `2件` 以上発生」「管理ポート露出が検知された場合」等）と、**`git revert HEAD`** ＆ `terraform apply` による安全な切り戻し手順を明記する。

---

## Step 3. 最終グランドフィナーレ統合セルフチェッカーを実行する！

このコマンドは、Vol.2 全6コマであなたが作成した **①自己監視 Watchdog、②商用障害 SQL＆エビデンス、③Backlog 調査報告チケット、④`@platform-ops` 問い合わせ3件回答、⑤総合演習コード3点セット（Terraform / Ansible / Monitor）、⑥本番リリース Runbook** のすべてを一括で検証します！

```bash
python3 05_playground/scripts/inspect_triage_and_inquiry.py   --mode grand-finale   --watchdog watchdog_work/mesa_self_watchdog.py   --sql triage_work/prod_failure_impact.sql   --evidence triage_work/prod_investigation_evidence.json   --backlog-doc reports/backlog_INC_investigation_report.md   --inquiry-doc reports/platform_ops_inquiry_replies.md   --capstone-dir capstone_work   --runbook reports/final_capstone_release_runbook.md
```

**`🏆 GRAND FINALE PASSED: Terra Training Ecosystem 全6コース・83コマの最終総合検査をすべてクリアしました！`** と表示されれば完全制覇です！

---

## Step 4. 最後の PR セルフレビュー＆セルフマージで全カリキュラムを完走する！

```bash
git status
git add watchdog_work/mesa_self_watchdog.py         triage_work/*         capstone_work/terraform/*.tf         capstone_work/ansible/*.yml         capstone_work/monitors/*.json         reports/*.md
git commit -m "Course 5 Vol.2 総合演習完結：TerraPay本番構築IaC・自己監視・Shodan監査付き本番Runbookを完成"
git push -u origin feature/c5vol2-grand-finale-release
```

GitHub 上で最後の Pull Request を作成し、`Files changed` タブで全差分と機密ファイル未混入を誇りを持ってセルフレビューし、**`Merge pull request`** を押して `main` ブランチへ合流させてください（手元で `git checkout main && git pull origin main`）。

---

## 🎉 Terra Training Ecosystem（全6コース・全14巻・83コマ）完全制覇おめでとうございます！

あなたは今、1つの巨大な統合監視プラットフォーム＆事業エコシステム（`Terra`）を通して以下のすべてを自分の手でやり遂げました。

* **Course 0**：Git/PR セルフレビュー・コンフリクト解消・Linux 障害調査・`Robin` `flock` スクリプト・`Caldera` 2層DB SQL・誤報/検知漏れ防止設計・Terraform 基本動作
* **Course 1**：Zabbix 7.0 構築・`Canyon`/`Mesa` 署名付きアクション連携・Ansible 冪等 Playbook・Shodan 公開ポート監査と UFW 遮断
* **Course 2**：Datadog Agent・Grok Pipeline・Reference Tables・Multi Alert・スコープ限定 Downtime・`Zenith` Dashboard・Terraform Provider v4 ドリフト解消＆分割運用
* **Course 3**：AWS マルチAZ VPC・SG参照チェーン・`Gale`/`Falcon` 遠隔監視・`Caldera` Aurora 8.0 アップグレード検証＆メンテ無欠損再連携・GCP `Strata` モジュール環境再現
* **Course 4**：Airflow 確定失敗監視・Snowflake 最小権限＆RSA鍵認証・SnowSQL 調査・Datadog `custom_queries`・波及障害切り分け・DWH Runbook
* **Course 5**：`Mesa` 仕様把握・`X-Twilio-Signature` 検問・Redmine/Backlog 依頼対応・判定エンジン改修＆自動回帰テスト・商用エラー調査・`@platform-ops` 技術回答・本番リリース完遂

ここで自分の手で失敗し、原因を切り分け、コードとテストで直した経験は、実際のクラウド・インフラ・SRE のどの現場に出ても一生モノの土台になります。本当にお疲れ様でした！
