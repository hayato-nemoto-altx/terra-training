# Vol.1 の目的と構築する AWS アーキテクチャ

基盤技術チーム（`@platform-ops`）の実務では、「一から新規システム用の VPC やサーバを Terraform で組む力」と、「すでに稼働している遠隔監視基盤に対して、新規契約顧客（MSPテナント）専用の S3 プレフィックスや SQS キューを安全に追加する依頼作業」の両方が頻繁に発生します。

---

## Vol.1 修了時の到達ゴール

1. **Public / Private 分離とマルチAZ冗長を備えた AWS VPC 設計**
   - `10.10.0.0/16` の VPC 内に、インターネット接続を持つ **Public Subnet（`Canyon` ALB 配置用）** と、`0.0.0.0/0` への直接受信経路を持たない **Private App Subnet（`Mesa` EC2 配置用）・Private DB Subnet（`Caldera` RDS 配置用）** をマルチAZ（`1a` / `1c`）でコード構築できる。
2. **IP アドレスではなく「Security Group ID 参照チェーン」による多層防御**
   - 管理ポート（`22` / `3306`）を外部へ一切晒さず、「ALB の SG からの通信だけを AP の `8081/tcp` で受け、AP の SG からの通信だけを RDS の `3306/tcp` で受ける」最小権限チェーンを Terraform で記述できる。
3. **`Gale`（S3 / SQS + DLQ）× `Falcon`（Lambda）遠隔監視パイプラインと案件追加対応**
   - アラートメール／生JSON保管バケットから SQS へイベント通知し、パース失敗時に **Dead Letter Queue（DLQ）** へ自動退避して欠損を防ぐ非同期パイプラインを構築できる。
   - 顧客（`VeritasMedia` や `AtlasCargo`）ごとの案件専用キュー追加依頼に対し、既存テナントへ影響を与えずにプレフィックス分岐・専用 SQS・IAM 最小権限を追加できる。
4. **`Raven` 自動通知基盤の VPC Peering 分離と境界検問**
   - 電話架電（Twilio）や外部チケット API 用の秘匿認証情報を扱う `Raven`（`10.20.0.0/16`）を別 VPC に隔離し、双方向ルートテーブルと `X-Twilio-Signature` 等のコールバック署名検問を設計できる。

---

## 作業ディレクトリの注意

コマンドを実行する際は、必ずターミナルで **`cd vol1-aws-network-and-remote`** に移動した状態で作業してください。
