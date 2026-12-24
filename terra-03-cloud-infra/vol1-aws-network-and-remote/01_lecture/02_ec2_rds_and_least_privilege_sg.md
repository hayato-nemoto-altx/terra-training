# 座学②：Mesa EC2・Caldera RDS の多層防御 SG チェーンと VPC Peering による Raven 分離

## 1. Security Group の「数珠つなぎ（SG-to-SG 参照チェーン）」

`Course 1 / Vol.2` の Shodan 監査で見た通り、DB ポート（`3306`）や AP の内部ポート（`8081`）、SSH（`22`）を `0.0.0.0/0` に開けるのは論外ですが、さらに AWS の Security Group では **送信元（Source）に IP アドレス（CIDR）ではなく「前段の Security Group ID」を指定できる** 強力な機能があります。

```text
[許可送信元CIDR: 拠点IP & 連携SaaS IP] (※管理ポート 22/3306 は開放ゼロ！)
       │ HTTPS 443/tcp
       ▼
🛡️ [cny_alb_sg] (Canyon ALB 用 SG)
       │ HTTP 8081/tcp  ★送信元を `security_groups = [aws_security_group.cny_alb_sg.id]` に限定！
       ▼
🛡️ [msa_eap_sg] (Mesa 取込AP / Engine EC2 用 SG)
       │ MySQL 3306/tcp ★送信元を `security_groups = [aws_security_group.msa_eap_sg.id]` に限定！
       ▼
🛡️ [cld_rds_sg] (Caldera 2層DB RDS 用 SG / publicly_accessible = false)
```

この **SG 参照チェーン** にしておくと、Auto Scaling で `Mesa` 取込AP（EC2）の台数が増えてプライベートIPが動的に変わっても、同じ `msa_eap_sg` が付いている限りファイアウォール設定を1行も変えずに安全に `Caldera` DB へ接続できます。また、`aws_db_instance`（RDS）には必ず **`publicly_accessible = false`** と **`storage_encrypted = true`** を明示します。

---

## 2. なぜ自動通知基盤 `Raven`（`rvn`）を別 VPC（VPC Peering）に分離するのか？

全体構成図のカラム④にある **`Raven`（`rvn`）** は、Twilio による夜間当番の携帯電話への自動架電や、全契約顧客の Redmine / Backlog / Jira へチケットを起票するための強力な外部 API クレデンシャルと連絡先シフト RDS を保持しています。

1. **障害・侵害の封じ込め（Blast Radius 分離）**：
   万が一、外部からのアラートペイロードを大量に処理する `Mesa` 取込環境で問題が発生しても、ネットワーク的に別 VPC（`10.20.0.0/16`）へ分離しておくことで、顧客連絡先 DB や電話架電基盤への横展開（Lateral Movement）を防ぎます。
2. **VPC Peering の開通に必要な「往復2本のルート」と「SG 制限」**：
   `aws_vpc_peering_connection` リソースを1つ作っただけではパケットは流れません。
   - **往路**：`Mesa` VPC の Private Route Table に「`10.20.0.0/16` 宛ては Peering ID へ流す」ルートを追加
   - **復路**：`Raven` VPC の Private Route Table に「`10.10.0.0/16` 宛ては Peering ID へ流す」ルートを追加
   - **検問**：`Raven` 側の Security Group では、`Mesa` 判定エンジンの CIDR/SG からの通知起動 API（`8443/tcp`）のみを許可し、外部からの Twilio 架電ステータスコールバック受口では必ず **`X-Twilio-Signature` ヘッダと `User-Agent: TwilioProxy/`** を検証します。
