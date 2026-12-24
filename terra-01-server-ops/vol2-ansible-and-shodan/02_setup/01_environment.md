# Vol.2 の環境準備（Ansible CLI またはオフライン検証環境の準備）

このページでは、Course 1 / Vol.2 の作業ディレクトリへの移動、環境変数 `.env` の準備、および Ansible の実行モード確認を行います。

---

## Step 1. 作業ディレクトリを `vol2-ansible-and-shodan` へ移動する

```bash
# リポジトリルートにいる場合
cd vol2-ansible-and-shodan

# （Vol.1 にいた場合は cd ../vol2-ansible-and-shodan）
pwd
```
末尾が `/vol2-ansible-and-shodan` になっていればOKです！

---

## Step 2. ダミー Datadog API キー用の `.env` ファイルを準備する

第3コマで GCE 想定の Ubuntu ホストへ `datadog-agent` の設定テンプレートを展開する際、Playbook は環境変数 `DD_API_KEY` から安全にキーを読み込みます（まだ本物の Datadog トライアル登録は不要です！Course 2 に入るまではダミーキーで設定レンダリングと保護動作を検証します）。

```bash
cp 05_playground/.env.example .env
git status
```
`git status` に `.env` が表示されない（`.gitignore` で保護されている）ことを確認してください。

---

## Step 3. Ansible の準備（導入可能な方 ／ 制限PCの方の2通り）

### パターンA：WSL2（Ubuntu）や macOS に Ansible CLI を導入できる方（任意）
```bash
# Ubuntu / Debian (WSL2) の場合
sudo apt-get update && sudo apt-get install -y ansible

# バージョン確認
ansible --version
```
さらに Docker が使える方は、`05_playground/docker-compose.yml` で SSH 接続可能な模擬 Ubuntu ターゲットコンテナ群を立ち上げて実際の `ansible-playbook` を流すこともできます。

### パターンB：社内PC制限で Ansible や Docker が導入できない方（追加導入ゼロでOK！）
そのまま第1コマへ進んでください！
同梱の **`05_playground/scripts/simulate_ansible_run.py`**（Python 3 標準ライブラリのみ）が、あなたが書いた INI インベントリ・Playbook YAML・`.j2` テンプレートをそのまま読み込んで実行シミュレーション・冪等性テスト（2回目 `changed=0` 検証）・ファイアウォール状態更新まで忠実に実行します。

準備が整ったら、`[03_hands-on/01_ansible_inventory_and_adhoc.md](../03_hands-on/01_ansible_inventory_and_adhoc.md)` を開いて第1コマへ進みましょう！
