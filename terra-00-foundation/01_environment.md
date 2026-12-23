# Vol.1 の道具を揃えよう（VS Code・Git・Python 3・Docker の準備）

このページでは、Course 0 〜 Course 5 を通じて使う基本ツールを手元のPCに準備します。すべて無料で導入できます。

---

## Step 1：Windows の方は「WSL2（Ubuntu）」を有効化する（Mac / Linux の方はスキップ）

インフラ・監視の現場（シェルスクリプト、`flock`、Ansible、Terraform等）は Linux 環境が標準です。Windowsの方は PowerShell を「管理者として実行」で開き、以下で WSL2（Ubuntu）を導入してください。

```powershell
wsl --install
```
再起動後に Ubuntu が立ち上がったら、任意のLinux用ユーザー名とパスワードを設定します。以降のコマンドはすべてこの **Ubuntu（WSL2）ターミナル** 上で実行します。

---

## Step 2：VS Code（Visual Studio Code）のインストール

1. [VS Code 公式サイト](https://code.visualstudio.com/) からインストールします。
2. Windows（WSL2）の方は、VS Code左側の拡張機能アイコンから **`WSL`**（Microsoft公式）をインストールし、画面左下の緑色アイコン `><` ➔ **`Connect to WSL`** でUbuntuに接続した状態で作業します。

---

## Step 3：Git と Python 3 の確認・初期設定

ターミナルを開き、パッケージの確認と Git の署名設定（初回のみ）を行います。

```bash
# Ubuntu (WSL2) の方で git / python3 / curl が未導入の場合
sudo apt-get update && sudo apt-get install -y git python3 curl util-linux iproute2 procps

# バージョン確認
git --version
python3 --version
```

続けて、Gitのコミット記録に残る自分の名前とメールアドレスを設定します。
```bash
git config --global user.name "あなたの名前(ローマ字)"
git config --global user.email "GitHubに登録したメールアドレス"
git config --global init.defaultBranch main
```

---

## Step 4：GitHub アカウントと Personal Access Token（PAT）の準備

1. [GitHub](https://github.com/) にログインします（未登録の場合は無料アカウントを作成）。
2. コマンドラインから `git push` する際のパスワード代わりとなるトークンを発行します。
   - 右上アイコン ➔ **`Settings`** ➔ 左メニュー最下部 **`Developer settings`** ➔ **`Personal access tokens`** ➔ **`Tokens (classic)`** ➔ **`Generate new token (classic)`**
   - Note：`terra-training`、Expiration：`90 days`、スコープ：**`repo` にチェック** を入れて発行します。
   - 表示された `ghp_...` の文字列を安全なメモに控えます（※この文字列は絶対にファイルに書いてコミットしないでください）。
   - トークンを毎回入力しなくて済むよう、以下を実行しておきます。
     ```bash
     git config --global credential.helper store
     ```

---

## Step 5：Docker の準備（第3コマ以降で使用 ※制限環境はスキップ可）

* **個人PC・開発PCの方**：[Docker Desktop](https://www.docker.com/products/docker-desktop/) を導入して起動するか、WSL2 Ubuntu 内に直接 `sudo apt-get install -y docker.io docker-compose-v2 && sudo usermod -aG docker $USER && sudo service docker start` で導入します。
* **社内PC制限で Docker が導入できない方**：そのままスキップして問題ありません！Python 3 標準機能だけで同じ演習ができる代替モードを用意しています。

準備が整ったら、`[03_hands-on/01_first_repo_and_self_pr.md](../03_hands-on/01_first_repo_and_self_pr.md)` を開いて第1コマを始めましょう！
