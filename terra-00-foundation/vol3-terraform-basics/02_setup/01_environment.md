# ローカル環境での Terraform セットアップと動作確認

このページでは、手元のPC（WSL2 Ubuntu / macOS / Linux）に **Terraform CLI** と **VS Code 拡張機能** をセットアップします（所要時間：約10分）。

---

## Step 1. 作業ディレクトリを `vol3-terraform-basics` へ移動する

```bash
# リポジトリルートにいる場合
cd vol3-terraform-basics

# （Vol.2 にいた場合は cd ../vol3-terraform-basics）
pwd
```

---

## Step 2. Terraform CLI（1.5 以上推奨）のインストール

お使いの環境に合わせて、いずれかの方法で導入してください。

### パターンA：WSL2（Ubuntu / Debian）の場合
HashiCorp 公式 APT リポジトリを登録してインストールします。

```bash
sudo apt-get update && sudo apt-get install -y gnupg software-properties-common wget
wget -O- https://apt.releases.hashicorp.com/gpg |   gpg --dearmor |   sudo tee /usr/share/keyrings/hashicorp-archive-keyring.gpg > /dev/null

echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" |   sudo tee /etc/apt/sources.list.d/hashicorp.list

sudo apt-get update && sudo apt-get install -y terraform
```

### パターンB：macOS（Homebrew）の場合
```bash
brew tap hashicorp/tap
brew install hashicorp/tap/terraform
```

### インストール確認
```bash
terraform -version
```
`Terraform v1.x.x` と表示されれば導入完了です！

> [!NOTE]
> **社内プロキシや権限の都合で Terraform CLI がインストールできない場合**
> そのまま次のステップへ進んで大丈夫です！各コマには Python 3 標準ライブラリだけで同じ `.tf` / `.tfvars` コードを読み込んで `plan` / `apply` / `destroy` を再現できる **`05_playground/scripts/simulate_terraform_local.py`** を併記しています。また、提出コードの検査ツール（`inspect_tf_basics.py` / `inspect_vol3_submission.py`）は Terraform CLI なしでも100%動作します。

---

## Step 3. VS Code 拡張機能の導入（推奨）

VS Code 左側の拡張機能タブ（四角いアイコン）から **`HashiCorp Terraform`**（HashiCorp公式）を検索してインストールしておくと、`.tf` ファイルの色分けや入力補完、保存時の自動フォーマットが効いてとても快適になります。

準備が整ったら、`[03_hands-on/01_terraform_hello_world.md](../03_hands-on/01_terraform_hello_world.md)` を開いて第1コマを始めましょう！
