# Vol.1 の環境準備（作業ディレクトリの確認と模擬プラットフォーム初期テスト）

このページでは、Course 5 / Vol.1 の作業ディレクトリ移動、`.env` の準備、および模擬商用プラットフォーム（`Mesa` / `Caldera` / `Raven` / `Zenith`）の初期動作確認を行います。

---

## Step 1. 自分専用の `Private` リポジトリ確認とディレクトリ移動

GitHub 上で必ず **`Private`（非公開）** の自分専用リポジトリ（例：`my-terra-05-platform-ops`）を作成してクローンし、Vol.1 フォルダへ移動します。

```bash
cd vol1-mesa-specs-and-customization
pwd
```
末尾が `/vol1-mesa-specs-and-customization` になっていればOKです！

---

## Step 2. 署名検証用シークレット `.env` のコピーと `.gitignore` 保護確認

```bash
cp 05_playground/.env.example .env
git status
```
`git status` に `.env` が表示されない（`.gitignore` で除外されている）ことを確認してください。

---

## Step 3. 模擬商用プラットフォームの初期セルフテスト

本巻の `Mesa` 取込AP・判定エンジン・2層DB `Caldera`・`Raven` テンプレレンダラ・`Zenith` 障害報DBはすべて **Python 3 標準ライブラリのみ（追加 `pip install` 不要）** で動作します。

```bash
python3 05_playground/scripts/test_mesa_pipeline.py --mode smoke
```

`✅ Mesa Platform Smoke Test Passed!` と表示されれば準備完了です（Docker 利用可能環境向けに `05_playground/docker-compose.yml` も同梱していますが、ホストの Python 3 だけで全6コマを高速かつ完全に実行できます）。

さっそく `[03_hands-on/01_explore_mesa_api_types_and_features.md](../03_hands-on/01_explore_mesa_api_types_and_features.md)` を開いて第1コマへ進みましょう！
