# 第2コマ：Canyon / Raven の IP 制限・X-Twilio-Signature 署名ヘッダ・User-Agent 検問テスト（約35分）

第2コマでは、外部からの偽造アラートや架電応答なりすましを防ぐ最前線の検問モジュール **`Canyon` / `Raven` Edge Guard（`mesa_work/canyon_guard.py`）** を実装・検証します！

初期スターター（`canyon_guard_starter.py`）には、① 送信元グローバルIPの CIDR チェックがない、② `User-Agent` が空や `curl/8.0` でも素通りする、③ Twilio 自動架電コールバック（`/callbacks/twilio`）の **`X-Twilio-Signature`（HMAC-SHA1 Base64）検証** が未実装——という3つの穴が開いています。すべて塞いでペネトレーションテストをパスさせましょう！

---

## Step 1. 作業ブランチを切り、穴だらけの初期検問モジュールをテストにかける

```bash
git checkout main
git pull origin main
git checkout -b feature/c5vol1-canyon-raven-guard

mkdir -p mesa_work
cp 05_playground/mesa_app/canyon_guard_starter.py mesa_work/canyon_guard.py
```

まずはコピー直後の状態で、不正IP・偽UA・改ざん署名を含む8パターンのセキュリティテストスイートを走らせてみましょう！

```bash
python3 05_playground/scripts/test_mesa_pipeline.py   --mode guard   --guard-file mesa_work/canyon_guard.py
```

攻撃シミュレーションリクエスト（`192.0.2.99` からの偽アラートや、署名なしの偽 Twilio 架電完了コールバック）がすべて素通りしてしまい、`❌ FAIL` になりました！

---

## Step 2. IP CIDR 制限・User-Agent 検証・HMAC-SHA256 / Twilio HMAC-SHA1 Base64 署名を実装する

VS Code で `mesa_work/canyon_guard.py` を開き、座学②の3段防御を実装した以下のコードに書き換えて保存しましょう。

```python
#!/usr/bin/env python3
"""Canyon (cny) & Raven (rvn) 境界検問モジュール: IP CIDR制限 + User-Agent + 電子署名検証"""
import base64
import hashlib
import hmac
import ipaddress

# 許可送信元グローバルIP帯 (RFC 5737: 自社拠点・監視SaaS・Twilio Proxy CIDR)
TRUSTED_SOURCE_CIDRS = (
    "203.0.113.0/24",
    "198.51.100.0/24",
    "127.0.0.0/8",
)

INGEST_ALLOWED_UA_PREFIXES = (
    "Datadog/",
    "Terra-Zabbix-Sender/",
    "Terra-Falcon-Relay/",
    "Google-Alerts/",
    "AmazonSNS/",
    "Terra-PublicAPI-Client/",
)

TWILIO_ALLOWED_UA_PREFIXES = (
    "TwilioProxy/",
)


def is_ip_allowed(client_ip: str, allowed_cidrs: tuple[str, ...] = TRUSTED_SOURCE_CIDRS) -> bool:
    try:
        addr = ipaddress.ip_address(client_ip.strip())
    except ValueError:
        return False
    return any(addr in ipaddress.ip_network(cidr, strict=False) for cidr in allowed_cidrs)


def compute_terra_hmac_sha256(secret: str, raw_body: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


def compute_twilio_signature(auth_token: str, full_callback_url: str, form_params: dict[str, str]) -> str:
    """Twilio 公式仕様: URL + キー名昇順で連結した key+value 文字列の HMAC-SHA1 (Base64)"""
    buf = [full_callback_url]
    for k in sorted(form_params.keys()):
        buf.append(f"{k}{form_params[k]}")
    signing_input = "".join(buf).encode("utf-8")
    digest = hmac.new(auth_token.encode("utf-8"), signing_input, hashlib.sha1).digest()
    return base64.b64encode(digest).decode("ascii")


def verify_canyon_ingest_request(
    client_ip: str,
    headers: dict[str, str],
    raw_body: bytes,
    shared_secret: str,
) -> tuple[bool, int, str]:
    """Mesa アラート取込エンドポイント (/ingest) の3段検問"""
    if not is_ip_allowed(client_ip):
        return False, 403, "IP_NOT_ALLOWED"

    hdr_low = {k.lower(): str(v) for k, v in headers.items()}
    ua = hdr_low.get("user-agent", "")
    if not any(ua.startswith(pref) for pref in INGEST_ALLOWED_UA_PREFIXES):
        return False, 403, "REJECTED_USER_AGENT"

    sig = hdr_low.get("x-terra-signature", "").strip().lower()
    expected = compute_terra_hmac_sha256(shared_secret, raw_body).lower()
    if not sig or not hmac.compare_digest(sig, expected):
        return False, 401, "INVALID_TERRA_SIGNATURE"

    return True, 200, "OK"


def verify_raven_twilio_callback(
    client_ip: str,
    headers: dict[str, str],
    full_callback_url: str,
    form_params: dict[str, str],
    twilio_auth_token: str,
) -> tuple[bool, int, str]:
    """Raven 自動架電ステータスコールバック (/callbacks/twilio) の3段検問"""
    if not is_ip_allowed(client_ip):
        return False, 403, "IP_NOT_ALLOWED"

    hdr_low = {k.lower(): str(v) for k, v in headers.items()}
    ua = hdr_low.get("user-agent", "")
    if not any(ua.startswith(pref) for pref in TWILIO_ALLOWED_UA_PREFIXES):
        return False, 403, "REJECTED_TWILIO_USER_AGENT"

    sig = hdr_low.get("x-twilio-signature", "").strip()
    expected = compute_twilio_signature(twilio_auth_token, full_callback_url, form_params)
    if not sig or not hmac.compare_digest(sig, expected):
        return False, 401, "INVALID_TWILIO_SIGNATURE"

    return True, 200, "OK"
```

---

## Step 3. 全8シナリオの検問テストを実行して PR セルフマージする！

```bash
python3 05_playground/scripts/test_mesa_pipeline.py   --mode guard   --guard-file mesa_work/canyon_guard.py
```

* 正規の `Canyon` アラート ＆ 正規の `TwilioProxy/` 署名付きコールバック：**通過（200 OK）**
* 非許可グローバルIP（`192.0.2.99`）・一般ブラウザ/curl UA・改ざんボディ・偽 Twilio パラメータ：**すべて 403 / 401 で完全遮断！**

`✅ PASS` を確認したらコミット＆プッシュし、PR セルフマージを行います。

```bash
git status
git add mesa_work/canyon_guard.py
git commit -m "Course 5 Vol.1 第2コマ：Canyon/Raven の IP制限・UA・X-Twilio-Signature 3段検問を実装"
git push -u origin feature/c5vol1-canyon-raven-guard
```
（※マージ後、`git checkout main && git pull origin main` で同期します。）
