# Vol.1 の環境準備（Terraform / LocalStack またはオフライン検証環境の準備）

このページでは、Course 3 / Vol.1 の作業ディレクトリ移動、`.env` の準備、およびローカル検証モードを確認します。**実際の AWS アカウントやアクセスキーは一切不要（また誤爆防止のため本物の AWS 認証情報はセットしないでください）**。

---

## Step 1. 作業ディレクトリを `vol1-aws-network-and-remote` へ移動する

自分専用の **`Private`** リポジトリ（例：`my-terra-03-cloud-infra`）をクローンし、Vol.1 フォルダへ移動します。

```bash
cd vol1-aws-network-and-remote
pwd
```
末尾が `/vol1-aws-network-and-remote` になっていればOKです！

---

## Step 2. ローカル検証用の `.env` ファイルを準備する

`Falcon` Lambda が `Mesa` 取込APIへ転送する際に付与する `Canyon` 署名用シークレットと、LocalStack 用のダミー AWS 認証情報（実クラウドへ飛ばない安全弁）を `.env` にコピーします。

```bash
cp 05_playground/.env.example .env
git status
```
`git status` に `.env` が表示されない（`.gitignore` で保護されている）ことを確認してください。

---

## Step 3. 実行モードの確認（LocalStack モード ／ オフライン検査＆シミュレータモード）

本巻はどちらの環境でも全6コマを100%同じ提出コードで完走・自動採点できます。

* **🐳 パターンA：Docker ＋ Terraform CLI が使える方（LocalStack 実適用も体験可能）**
  ```bash
  docker compose -f 05_playground/docker-compose.localstack.yml up -d
  curl -s http://localhost:4566/_localstack/health | python3 -m json.tool
  ```
  `providers.tf` のエンドポイントが `http://localhost:4566` に向いているため、AWS 課金ゼロで `terraform init / plan / apply` を試せます。

* **💻 パターンB：Docker / Terraform CLI が導入できない制限PCの方（Python 3 のみでOK！）**
  そのまま第1コマへ進んでください！
  1. `05_playground/scripts/inspect_aws_terraform.py` が HCL コード全体のネットワークトポロジ・SG チェーン・DLQ・IAM 最小権限・VPC Peering ルートを静的解析します。
  2. `05_playground/scripts/simulate_gale_falcon_pipeline.py` があなたの `Falcon` Lambda コード（`falcon_ingest.py`）と S3 ➔ 案件別 SQS（＋DLQ 退避）➔ `Mesa` 連携をローカルで実動テストします。

準備ができたら、`[03_hands-on/01_aws_vpc_subnet_igw_rt.md](../03_hands-on/01_aws_vpc_subnet_igw_rt.md)` を開いて第1コマへ進みましょう！
