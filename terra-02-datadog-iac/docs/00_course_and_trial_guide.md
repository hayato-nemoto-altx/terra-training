# 00. Datadog 14日間無料トライアルの開始手順とオフライン検証ツールの使い方

Course 2（Vol.1 全8コマ ＋ Vol.2 全8コマ ＝ 計16コマ）は、**Datadog の14日間無料トライアル期間内に一気に走り切れるボリューム（標準ペースで約5〜8日）** に凝縮して設計されています。

---

## 1. Terra 全体構成図における Course 2 の担当領域

```text
[自社EC: TerraMart (tmr)]
  ├─ Cheetah (cht-prd-api01) ──┐
  ├─ Bison   (bsn-prd-api01) ──┼─▶ ① アプリJSONログ & レガシーテキストログ送信
  └─ Beaver  (bvr-prd-wrk01) ──┘      (Vol.1 第3〜6コマ: Grok / Reference Table / Multi Alert)

[次世代基盤: Strata GCE Ubuntu (str-dev-gce01)]
  └─ datadog-agent 常駐 ─────────▶ ② Sandbox ホスト死活・リソース監視 (Vol.1 第2コマ)

[定期連携: Robin (rbn)]
  └─ 毎分 Custom Events/Metrics ─▶ ③ Zenith (znt) 埋め込み用 Dashboard へ可視化 (Vol.1 第7コマ)

[Datadog (Terra専用 / MSP環境)]
  ├─ Vol.2 で Monitor / Pipeline / Dashboard / Webhook をすべて Terraform Provider v4 でコード管理！
  └─ アラート発報時 ─────────────▶ ④ Canyon (cny) 境界検問経由で Mesa (msa) へ Webhook 送信！
```

---

## 2. 無料トライアル登録時の3つの重要ポイント

1. **クレジットカード登録は不要（自動課金リスクゼロ）**
   - [Datadog 公式サイト](https://www.datadoghq.com/) の **`GET STARTED FREE`** から無料トライアルを開始できます。クレジットカード番号の入力は不要で、14日経過後に勝手に課金されることはありません。
2. **ログイン後のブラウザURLから自分の `DD_SITE` を正確に控える（最頻出ハマりポイント！）**
   - Datadog は登録時に選ばれたデータセンター（リージョン）によって **API 送信先ドメイン（`DD_SITE`）が異なります**。API キーが正しくても `DD_SITE` が違うと **`403 Forbidden`** になります。

   | ログイン後のブラウザ URL の先頭 | 設定すべき `DD_SITE` の値 | リージョン名 |
   | :--- | :--- | :--- |
   | `https://app.datadoghq.com/...` | **`datadoghq.com`** | US1（標準） |
   | `https://ap1.datadoghq.com/...` | **`ap1.datadoghq.com`** | AP1（東京） |
   | `https://us5.datadoghq.com/...` | **`us5.datadoghq.com`** | US5 |
   | `https://us3.datadoghq.com/...` | **`us3.datadoghq.com`** | US3 |
   | `https://app.datadoghq.eu/...` | **`datadoghq.eu`** | EU1 |

3. **2種類のキー（API Key と Application Key）の違い**
   - **`DD_API_KEY`（Vol.1 から使用）**：Agent やスクリプトから Datadog へ「ログ・メトリクス・イベントを **送り込む（書き込み専用）**」ための鍵です。
   - **`DD_APP_KEY`（Vol.2 から追加使用）**：Terraform などから Datadog 上の「Monitor や Pipeline 設定を **読み書き・構成管理する**」ための操作権限鍵です。
   - **鉄則**：どちらのキーも必ず `.env`（`.gitignore` 保護済み）にのみ記載し、コードや JSON には1文字も直書きしないでください。

---

## 3. オフライン検証モード（トライアル未登録・期限切れ・プロキシ制限PC向け）

社内ネットワーク制限で外部 SaaS への通信ができない場合や、トライアル期間終了後に復習する場合は、各送信スクリプトに **`--offline`** フラグを付けて実行してください。
ローカルの擬似 Datadog 受信ストア（`tmp_out/dd_local_spool/`）へイベントが記録され、Grok パース検証・Reference Table 結合・Downtime 評価・Dashboard 検査・総仕上げ採点まで **外部通信ゼロで100%同じように完走** できます。
