# 座学③：Gale（S3 / SQS+DLQ）× Falcon（Lambda）による遠隔監視イベント駆動アーキテクチャ

## 1. エージェントを入れられない顧客環境をどう監視するか？（遠隔監視パイプライン）

社外MSP契約顧客の中には、商用アプライアンス機器や閉域ネットワーク制約により「Zabbix Agent も Datadog Agent もインストールできないが、障害発生時に既存システムから **アラートメール（または S3 バケットへの JSON 配置）** なら送れる」という案件（例：**`VeritasMedia`［`vrt`］** など）が多数あります。

これを直接 `Mesa` の Web サーバで同期受信しようとすると、メール嵐や添付ファイル異常でAPサーバが詰まります。そこで活躍するのが、天候系インフラ **`Gale`（`gal`：S3 ＋ SQS）** と鳥類アプリ **`Falcon`（`flc`：Lambda）** の非同期イベント駆動パイプラインです。

```text
[顧客環境の障害メール (SES受信) / 遠隔監視ファイル]
       │
       ▼ ① 原本を欠損なくオブジェクト保管 (暗号化 + パブリックアクセス完全ブロック)
📦 [Gale S3 Bucket: gal-dev-s3-raw]
   ├─ prefix: incoming/vrt/  ──(S3 Event Notification)──▶ 📨 [専用SQS: gal-dev-sqs-vrt]
   └─ prefix: incoming/atc/  ──(S3 Event Notification)──▶ 📨 [専用SQS: gal-dev-sqs-atc]
                                                                 │            │
                                          maxReceiveCount=3 失敗 │            │ ② イベント駆動起動
                                                                 ▼            ▼
                                                       🚨 [DLQ: gal-dev-sqs-dlq01]   🦅 [Falcon Lambda (flc)]
                                                         (毒メッセージ隔離・欠損ゼロ)   ・メール件名/本文パース
                                                                                        ・api_type="remote_mail" 付与
                                                                                        ・X-Terra-Signature 署名付与
                                                                                              │
                                                                                              ▼ ③ 正規API転送
                                                                                   [Mesa 取込AP (/ingest)]
```

---

## 2. 本番運用で絶対に外せない3つの設計ポイント

### ① Dead Letter Queue（DLQ：デッドレターキュー）と `visibility_timeout`
もし顧客側から文字コードが壊れた異常メール（Poison Pill：毒メッセージ）が届いて `Falcon` Lambda がパース例外を起こしたとき、DLQ が設定されていないと SQS は何百回も無限リトライを繰り返し、後続の正常なアラートまで詰まらせた挙げ句に保持期限切れでメッセージを消滅させます。
* SQS キューに **`redrive_policy`（例：`maxReceiveCount = 3` 回失敗したら `gal-*-sqs-dlq01` へ自動移動）** を必ず設定します。
* また、メインキューの `visibility_timeout_seconds`（例：`180` 秒）は、Lambda 関数の `timeout`（例：`30` 秒）の **6倍以上** に設定するのが AWS 公式の鉄則です（Lambda 実行中にメッセージが再表示されて二重処理されるのを防ぐため）。

### ② なぜ MSP 案件（テナント）ごとに専用 SQS キューを分けるのか？（Noisy Neighbor 対策）
全顧客を1本の SQS キューに混ぜてしまうと、顧客Aのシステムが誤設定で1万通のメール嵐を起こした際、同じキューの後ろに並んだ顧客B（`VeritasMedia` 等）の緊急 Critical アラートが何十分も遅延する **ノイジーネイバー（隣人巻き添え）問題** が起きます。
S3 のプレフィックス（`incoming/vrt/`、`incoming/atc/`）ごとに **案件専用 SQS キュー** を分離することで、特定顧客のバースト影響やメンテナンス一時停止を完全にテナント単位で隔離できます。

### ③ IAM 最小権限（ワイルドカード `*` の禁止）
`Falcon` Lambda に付与する IAM ポリシーで `"Action": "s3:*"` や `"Resource": "*"` を書くのは厳禁です。「対象 S3 バケットからの `s3:GetObject`」と「対象 SQS キューからの `sqs:ReceiveMessage` / `DeleteMessage` / `GetQueueAttributes`」だけに絞ります。
