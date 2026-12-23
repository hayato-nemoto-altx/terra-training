# 01. モノレポでの学習の進め方（ディレクトリ移動・PRセルフレビュー運用）

このリポジトリ（`terra-00-foundation`）は、全3巻（Vol.1〜Vol.3）の教材を1つのGitリポジトリにまとめた **モノレポ構成** です。各コース共通のディレクトリ構造とGit開発サイクルを押さえておきましょう。

---

## 1. ディレクトリ構造と現在地の確認

```text
my-terra-00-foundation/          ◀ Git管理のルート（.git はここだけ！）
├── .gitignore
├── README.md
├── docs/
├── vol1-git-linux-docker/       ◀ Vol.1 に取り組むときは `cd vol1-git-linux-docker`
├── vol2-logs-sql-alerting/      ◀ Vol.2 に取り組むときは `cd vol2-logs-sql-alerting`
└── vol3-terraform-basics/       ◀ Vol.3 に取り組むときは `cd vol3-terraform-basics`
```

ターミナルで迷子になったら `pwd` コマンドを打ち、自分が今どの巻のフォルダにいるかを確認してください。別の巻へ進むときは `cd ../vol2-logs-sql-alerting` のように移動します。

---

## 2. 毎コマ共通の「ブランチ ➔ 自動検査 ➔ PRセルフマージ」サイクル

実務のインフラ・SREチームでは、設定ファイル1行の変更であっても直接 `main` ブランチを書き換えず、以下の6ステップで安全に反映します。

```bash
# ① 作業前に main を最新化する
git checkout main
git pull origin main

# ② そのコマ専用の作業ブランチを切る
git checkout -b feature/vol1-add-bison-service

# ③ ファイル作成・編集後、構文チェックや自動検査スクリプトを通す
python3 -m json.tool configs/services.json

# ④ 追跡対象ファイルを git status で確認してからコミット＆プッシュ
git status
git add configs/services.json
git commit -m "Vol.1 第1コマ：TerraMart Bison 決済サービス定義を追加"
git push -u origin feature/vol1-add-bison-service
```

5. **GitHubのWeb画面でセルフレビュー＆マージ**
   * **`Compare & pull request`** からPRを作成し、**`Files changed`** タブを開きます。
   * 「意図しないファイルの混入がないか」「機密情報やコンフリクト記号が残っていないか」を自分の目で確認し、**`Merge pull request` ➔ `Confirm merge`** を押します。
6. **手元の `main` へ取り込む**
   * ターミナルに戻り、`git checkout main && git pull origin main` を実行して次のコマへ進みます。
