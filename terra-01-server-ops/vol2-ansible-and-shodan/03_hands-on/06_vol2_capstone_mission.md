# 第6コマ：Vol.2 総仕上げ演習（新規サーバ構築 Playbook 作成＋公開ポートゼロ監査PR完結）（約45分）

いよいよ **Course 1（`terra-01-server-ops`：Zabbix・Ansible・公開ポート監査編 全12コマ）のフィナーレ** となる総仕上げミッションです！

社外MSP契約顧客 **`MeridianTravel`（テナント：`meridiantravel` / コード：`mrd`）** 向けに、Google Cloud 上の Ubuntu インスタンス **`flc-prd-gce01`**（システム：`falcon` / コード：`flc` / グローバルIP：`198.51.100.80`）を新規構築して本番投入することになりました。

Inventory 作成・両監視エージェント（Zabbix Agent2 ＆ Datadog Agent Sandbox監視設定）と `Robin` ジョブの一括配備・UFW 最小権限ファイアウォール設定・そしてリリース前の Shodan 公開ポートゼロ監査までを1本の変更 PR として完遂しましょう！

---

## ミッション要件の確認

VS Code で以下の2ファイルを開いて仕様を確認してください。
1. **総仕上げ演習 要件定義書**：`05_playground/missions/vol2_capstone/mission_brief.md`
2. **本番構築・外部露出監査レポート雛形**：`05_playground/missions/vol2_capstone/report_template.md`

---

## Step 1. 作業ブランチを切り、レポート雛形を準備する

```bash
git checkout main
git pull origin main
git checkout -b feature/c1vol2-capstone-meridian

mkdir -p ansible_work/inventories ansible_work/playbooks reports
cp 05_playground/missions/vol2_capstone/report_template.md reports/vol2_capstone_report.md
```
（※第2・3コマで配置した `ansible_work/files/robin_sync.sh` と `ansible_work/templates/*.j2` をそのまま活用できます。）

---

## Step 2. 3つの成果物を実装する

`mission_brief.md` の仕様に沿って、以下の3ファイルを作成します。

### ① 新規本番 Inventory：`ansible_work/inventories/mrd_prd.ini`
* グループ `[falcon_gce]` に **`flc-prd-gce01`** を登録（`ansible_host=10.50.10.11`, `public_ip=198.51.100.80`, `tenant=meridiantravel`, `system=falcon`, `sys_code=flc`）。
* `[all:vars]` に `env=prd`, `ansible_user=ubuntu`, `zabbix_server_ip=10.40.0.50` を定義する。

### ② 一括プロビジョニング＆FW堅牢化 Playbook：`ansible_work/playbooks/provision_mrd_falcon.yml`
* `hosts: falcon_gce`, `become: true` で以下を **すべて宣言型モジュール（`shell:` / `command:` 不使用）** で実装する：
  1. `zabbix-agent2` と `datadog-agent`（および `curl`）の `apt` 導入
  2. `zabbix_agent2.conf.j2` と `datadog.yaml.j2`（`lookup('env', 'DD_API_KEY')` ＋ `no_log: true`）のテンプレート展開と `handlers` による変更時のみの再起動
  3. `/opt/terra/bin/robin_sync.sh`（`mode: "0755"`）の配布と `ansible.builtin.cron` 登録
  4. `community.general.ufw` による `default: deny` 設定、SSH（`22/tcp`）の踏み台 `203.0.113.10/32` 限定許可、Zabbix Agent（`10050/tcp`）の内部網 `10.40.0.0/16` 限定許可、HTTPS Webhook受口（`443/tcp`）のみ `0.0.0.0/0` 許可、および `state: enabled`

### ③ 構築・公開ポートゼロ監査レポート：`reports/vol2_capstone_report.md`
* Playbook の冪等性テスト結果と、グローバルIP `198.51.100.80` に対する Shodan 確認クエリ（`ip:198.51.100.80` または `net:198.51.100.80/32`）・公開ポート監査結果（`443/tcp` のみ公開・管理ポート露出ゼロ）を記入し、`TODO:` をすべて解消する。

---

## Step 3. 総仕上げ一括セルフチェッカーを実行する！

`.env` を読み込んだうえで、以下の自動検査コマンドを実行します。このチェッカーは Inventory 検査・Playbook 静的セキュリティ検査・2回連続実行による冪等性シミュレーション・適用後の `198.51.100.80` 公開ポート露出ゼロ監査・レポート検査を一括で行います！

```bash
set -a && source .env && set +a

python3 05_playground/scripts/inspect_ansible_playbook.py   --mode capstone   --inventory ansible_work/inventories/mrd_prd.ini   --playbook ansible_work/playbooks/provision_mrd_falcon.yml   --report reports/vol2_capstone_report.md
```

**`🎉 Course 1 / Vol.2 総仕上げ演習（および Course 1 全12コマ）の全検査項目をクリアしました！`** と表示されれば合格です！

---

## Step 4. PR セルフレビュー＆セルフマージで Course 1 を完走する！

```bash
git status
git add ansible_work/inventories/mrd_prd.ini         ansible_work/playbooks/provision_mrd_falcon.yml         ansible_work/files/robin_sync.sh         ansible_work/templates/*.j2         reports/vol2_capstone_report.md
git commit -m "Course 1 Vol.2 総仕上げ：MeridianTravel Falcon GCE構築Playbookと公開ポートゼロ監査を完了"
git push -u origin feature/c1vol2-capstone-meridian
```

GitHub 上で Pull Request を作成し、`Files changed` タブで `.env` や `DD_API_KEY` 平文、`tmp_out/` が混入していないことをセルフレビューしてから `main` へマージ（その後 `git checkout main && git pull origin main`）してください。

---

## 🎓 Course 1（`terra-01-server-ops` 全2巻・12コマ）完走おめでとうございます！

これで **Zabbix 構築・`Mesa` アクションスクリプト連携・Zabbix 7.0 API 自動化・Ansible 冪等 Playbook・エージェント一括導入・Shodan 外部露出監査＆FW遮断** まで、サーバ監視と構成管理の実戦スキルが一通り身につきました！

次は、いよいよ **Datadog 14日間無料トライアル** を開始してログパイプライン・`Zenith` 用ダッシュボード・Terraform Provider v4 チーム運用を極める **`Course 2`（`terra-02-datadog-iac`）**、または LocalStack やエミュレータで AWS / GCP マルチクラウド構築と `Caldera` DB無停止保守に挑む **`Course 3`（`terra-03-cloud-infra`）** へ進みましょう！
