# 第2コマ：GCE想定 Ubuntu ホストへの datadog-agent インストールと Sandbox 監視確認（約35分）

第2コマでは、次世代基盤 **`Strata`（`str`）** の Google Compute Engine（GCE）Ubuntu インスタンス **`str-dev-gce01`** を想定した Sandbox 環境へ **`datadog-agent`** を構成し、サーバリソース監視・カスタムログ収集設定・および `datadog-agent status` によるヘルス切り分けを実践します。

---

## Step 1. 作業ブランチを切り、壊れた Agent 設定スターターを診断する

```bash
git checkout main
git pull origin main
git checkout -b feature/c2vol1-ubuntu-agent-sandbox

mkdir -p agent_work/conf.d/strata_worker.d
cp 05_playground/sample_data/datadog_agent_broken.yaml agent_work/datadog.yaml
cp 05_playground/sample_data/strata_log_conf_broken.yaml agent_work/conf.d/strata_worker.d/conf.yaml
```

まずはコピーした初期設定に対して、Agent 設定＆セキュリティ検査ツール `inspect_agent_sandbox.py` を実行してみましょう！

```bash
python3 05_playground/scripts/inspect_agent_sandbox.py   --agent-yaml agent_work/datadog.yaml   --check-yaml agent_work/conf.d/strata_worker.d/conf.yaml
```

現場で非常によく起きる4つの設定ミスが検出されました！
1. **`api_key` に生の文字列がハードコードされている**（Git 管理する設定テンプレートでは環境変数 `DD_API_KEY` を使うかプレースホルダー `${DD_API_KEY}` にすべき箇所）。
2. **`logs_enabled: false` になっている** ため、`conf.d/` にログ収集設定を置いても Logs Agent が起動せず1行もログが送られない。
3. **ホスト名 `hostname` が Terra 規約違反**（`ubuntu-test-vm` になっており、`str-dev-gce01` になっていない）かつ必須5タグが欠落している。
4. **`conf.d/strata_worker.d/conf.yaml`** のログ収集設定で `service` と `source` が未設定になっている。

---

## Step 2. Terra 標準規約に沿った `datadog.yaml` とログ収集 `conf.yaml` へ修正する

VS Code で `agent_work/datadog.yaml` を開き、以下の通り環境変数参照・ログ有効化・Terra 必須5共通タグを備えた設定へ修正して保存します。

```yaml
# Datadog Agent v7 Main Configuration for Strata GCE Ubuntu Sandbox (str-dev-gce01)
api_key: "${DD_API_KEY}"
site: "${DD_SITE}"
hostname: "str-dev-gce01"

logs_enabled: true

process_config:
  process_collection:
    enabled: true

tags:
  - "tenant:platform"
  - "system:strata"
  - "sys_code:str"
  - "env:dev"
  - "managed_by:datadog_agent"
```

続いて、`agent_work/conf.d/strata_worker.d/conf.yaml` を開き、ワーカーログの収集設定を完成させます。

```yaml
logs:
  - type: file
    path: "/var/log/terra/strata-worker.log"
    service: "strata"
    source: "python"
    tags:
      - "tenant:platform"
      - "system:strata"
      - "sys_code:str"
      - "env:dev"
```

---

## Step 3. 実コンテナ（またはローカル診断モード）で Agent 稼働と Sandbox 監視を確認する

### 🐳 Docker が使える環境＋実トライアルキーをお持ちの方（任意）
同梱の `05_playground/docker-compose.agent-sandbox.yml` を使うと、手元のPCを一切汚さずに GCE 想定の `str-dev-gce01` コンテナとして本物の `datadog/agent:7` を立ち上げ、Datadog 画面の **`Infrastructure ➔ Host Map / Infrastructure List`** に `str-dev-gce01` が現れる様子をリアルタイム体験できます！
```bash
set -a && source .env && set +a
docker compose -f 05_playground/docker-compose.agent-sandbox.yml up -d
# コンテナ内部で本物のヘルス診断コマンドを実行！
docker exec str-dev-gce01 agent status | head -n 45
# 確認できたらコンテナを停止
docker compose -f 05_playground/docker-compose.agent-sandbox.yml down
```
> *(※実機の GCE / WSL2 Ubuntu VM に直接パッケージ導入する場合は、Datadog 画面 `Integrations ➔ Agent ➔ Ubuntu` に表示される公式 `DD_API_KEY=... DD_SITE=... bash -c "$(curl -L https://install.datadoghq.com/scripts/install_script_agent7.sh)"` が使われますが、`Course 1 / Vol.2` で学んだ通り本番ではワンライナー手打ちではなく Ansible Playbook でテンプレート配備するのがベストプラクティスです！)*

### 💻 全環境共通：Agent 設定検査＆模擬 `agent status` レポート出力
以下のコマンドを実行し、設定ファイルの妥当性と `agent status` 診断チェックをパスさせます。

```bash
python3 05_playground/scripts/inspect_agent_sandbox.py   --agent-yaml agent_work/datadog.yaml   --check-yaml agent_work/conf.d/strata_worker.d/conf.yaml   --simulate-status
```
`API Key status: valid (env-injected)`、`Logs Agent: Running (tailing /var/log/terra/strata-worker.log)`、および **`✅ PASS`** が表示されれば完璧です！

---

## Step 4. コミット＆プッシュして PR セルフマージする

```bash
git status
git add agent_work/datadog.yaml agent_work/conf.d/strata_worker.d/conf.yaml
git commit -m "Course 2 Vol.1 第2コマ：Strata GCE Ubuntu Sandbox向け Datadog Agent 設定を整備"
git push -u origin feature/c2vol1-ubuntu-agent-sandbox
```
GitHub で PR をセルフレビュー＆マージ後、`git checkout main && git pull origin main` で同期します。
