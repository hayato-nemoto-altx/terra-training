#!/usr/bin/env python3
"""Course 2 / Vol.2 環境準備用：DD_SITE + DD_API_KEY + DD_APP_KEY ダブル認証疎通チェッカー (--offline 対応)"""
import argparse
import json
import os
import urllib.error
import urllib.request

VALID_SITES = {"datadoghq.com", "ap1.datadoghq.com", "us3.datadoghq.com", "us5.datadoghq.com", "datadoghq.eu", "ddog-gov.com"}


def mask(s: str) -> str:
    return ("*" * max(0, len(s) - 4)) + s[-4:] if len(s) >= 8 else "(unset)"


def main():
    parser = argparse.ArgumentParser(description="Validate Datadog API Key & Application Key for Terraform Provider v4")
    parser.add_argument("--offline", action="store_true", help="外部通信を行わず環境変数のセット状態のみ確認する")
    args = parser.parse_args()

    site = os.environ.get("DD_SITE", "").strip()
    api_key = os.environ.get("DD_API_KEY", "").strip()
    app_key = os.environ.get("DD_APP_KEY", "").strip()
    wh_tok = os.environ.get("TF_VAR_canyon_webhook_token", "").strip()

    if site not in VALID_SITES:
        raise SystemExit(f"❌ DD_SITE='{site}' が不正です（有効値: {sorted(VALID_SITES)}）。`set -a && source .env && set +a` を実行してください。")
    if len(api_key) < 16 or len(app_key) < 20:
        raise SystemExit("❌ DD_API_KEY または DD_APP_KEY が未設定・文字数不足です。")
    if len(wh_tok) < 8:
        raise SystemExit("❌ TF_VAR_canyon_webhook_token が環境変数に設定されていません。")

    print(f"=== Datadog Terraform 認証チェック (site={site}, api={mask(api_key)}, app={mask(app_key)}) ===")
    if args.offline:
        print("✅ [OFFLINE MODE] DD_SITE / DD_API_KEY / DD_APP_KEY / TF_VAR_canyon_webhook_token の環境変数分離セット確認OK！")
        return

    # Check both API Key & Application Key via /api/v1/monitor?page_size=1
    url = f"https://api.{site}/api/v1/monitor?page_size=1"
    req = urllib.request.Request(
        url,
        headers={"DD-API-KEY": api_key, "DD-APPLICATION-KEY": app_key},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            json.loads(resp.read().decode("utf-8"))
            print(f"✅ Datadog API Key & Application Key 認証確認OK (HTTP {resp.status})！Terraform Provider v4 から操作可能です。")
    except urllib.error.HTTPError as he:
        raise SystemExit(f"❌ HTTP {he.code} エラー: DD_API_KEY / DD_APP_KEY または DD_SITE='{site}' を確認してください。")
    except Exception as exc:
        raise SystemExit(f"❌ 通信エラー ({exc})。プロキシ制限環境の場合は `--offline` を使用してください。")


if __name__ == "__main__":
    main()
