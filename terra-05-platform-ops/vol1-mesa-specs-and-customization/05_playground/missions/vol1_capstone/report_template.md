# Course 5 / Vol.1 総仕上げ演習 監視基盤改修・テナント追加検証レポート

- **実施日**：2026-MM-DD
- **作業ブランチ**：`feature/c5vol1-capstone-terrastay`

---

## 1. Canyon / Raven 3段境界検問とテナント別起票データ駆動設計

- **IP制限・User-Agent・電子署名（`X-Terra-Signature` / `X-Twilio-Signature`）を組み合わせる理由**：
  - TODO: なぜアラート受口だけでなく Twilio 架電コールバック受口にも署名検証が必要なのか記載してください
- **コード分岐ではなく JSON テンプレート＋ルーティング表で起票先を管理するメリット**：
  - TODO: `AtlasCargo` (Redmine)・`MeridianTravel` / `TerraStay` (Backlog) の追加時にアプリ本体を無改修で済ませられる運用メリットを記載してください

---

## 2. Zenith 障害報の冪等 Upsert と Mesa 判定エンジン機能改修（MESA-ENG-142）

- **`warning ➔ critical` エスカレーション突破改修におけるデグレ防止策**：
  - TODO: 昇格させる条件と、逆に挙動を変えてはいけない境界ケース（`critical ➔ critical` や `critical ➔ warning` 格下げ防止）をどう回帰テストで担保したか記載してください

---

## 3. PRセルフレビュー・機密保護確認

- **差分チェック結果**：
  - TODO: `.env`（署名シークレット・AuthToken）や一時ファイルがコミット対象に含まれていないことの確認結果を記載してください
