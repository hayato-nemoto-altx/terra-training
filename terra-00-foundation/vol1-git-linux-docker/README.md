# 【Course 0 / Vol.1】Git開発 ＆ Linux・Docker基本動作（全6コマ）

ようこそ！このフォルダ（`vol1-git-linux-docker/`）は、`terra-00-foundation` の **第1巻（Vol.1）** です。

統合監視基盤 **`Mesa`（`msa`）** や定期連携ワーカー **`Robin`（`rbn`）** を題材に、インフラ・SRE業務のすべての土台となる **Git/GitHubチーム開発サイクル・Docker Composeによるコンテナ群操作・Linuxサーバ障害一次調査・堅牢な定期実行シェルスクリプト実装** を自分の手で動かしながら習得します。

> [!TIP]
> **Docker がインストールできないPC環境でも完走できます！**
> 社内PCの権限制限などでDockerが使えない場合に備え、第3コマのミニチュア `Mesa` コンテナ群は Python 3 標準ライブラリだけで同じHTTP APIを起動・通信体験できるローカルモードを同梱しています。

---

## 資料の目次

> 🔰 **基礎用語から確認したい方へ**：先に **[Git・Linux・Docker・SQL・Terraform の超入門ガイド](../docs/02_beginner_primer.md)** と **[逆引き用語辞典](../docs/99_glossary.md)** を読むとスムーズです（経験者の方はスキップ可）。

1. **[はじめに（Vol.1のゴールと演習の舞台）](./00_intro/00_README.md)**
2. **座学編（まずは仕組みを頭に入れよう）**
   - [2-1. Gitブランチ開発とPull Requestセルフレビュー・ファイル分割の基礎](./01_lecture/01_git_github_workflow.md)
   - [2-2. Linuxプロセス・ポート・ログ調査と定期シェルスクリプト（flock制御）の基本](./01_lecture/02_linux_process_and_shell.md)
   - [2-3. Docker Composeによるミニチュア監視基盤コンテナ群と内部通信の仕組み](./01_lecture/03_docker_compose_networking.md)
3. **[環境構築編（VS Code・WSL2・Git・Python 3・Dockerの準備）](./02_setup/01_environment.md)**
4. **実践ハンズオン編（1コマ 30〜45分 × 全6コマ）**
   - [第1コマ：はじめてのブランチ作成・3文字コード設定追加・PRセルフマージ（約30分）](./03_hands-on/01_first_repo_and_self_pr.md)
   - [第2コマ：1人2役で学ぶコンフリクト解消とシステム別ファイル分割設計（約35分）](./03_hands-on/02_conflict_and_file_split.md)
   - [第3コマ：Docker Composeによるミニチュア Mesa 起動とコンテナ間アラート疎通確認（約35分）](./03_hands-on/03_docker_compose_mesa_boot.md)
   - [第4コマ：Linux障害一次調査（ポート競合・ログ肥大化・設定不備の切り分けと復旧）（約40分）](./03_hands-on/04_linux_triage_port_and_disk.md)
   - [第5コマ：Robin 定期連携シェルスクリプト実装（flock多重起動防止とSlackフォールバック）（約40分）](./03_hands-on/05_robin_cron_and_flock_script.md)
   - [第6コマ：Vol.1 総仕上げ演習（新規テナント設定分割・ヘルスチェックスクリプト改修・PR完結）（約45分）](./03_hands-on/06_vol1_capstone_mission.md)
5. **[Q&A・駆け込み寺（よくあるエラーと対処法）](./04_trouble/04_qa.md)**
6. **[ハンズオン資材置き場（05_playground の使い方）](./05_playground/README.md)**
