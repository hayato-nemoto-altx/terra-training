#!/usr/bin/env python3
"""第1コマ用：Datadog API Key & DD_SITE 疎通診断 (/api/v1/validate) ＆ サイトプロファイル台帳検査ツール"""
import argparse
import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.request

VALID_DD_SITES = {
    "datadoghq.com",
    "ap1.datadoghq.com",
    "us3.datadoghq.com",
    "us5.datadoghq.com",
    "datadoghq.eu",
    "ddog-gov.com",
}
HEX32_RE = re.compile(r"\b[0-9a-fA-F]{32}\b")


def verify_profile_json(profile_path: Path) -> list[str]:
    if not profile_path.exists():
        return [f"ファイルが見つかりません: {profile_path}"]
    raw = profile_path.read_text(encoding="utf-8")
    issues = []
    if HEX32_RE.search(raw):
        issues.append(f"[{profile_path}] 32文字の API キーと思しき文字列がファイル内に混入しています！絶対に削除してください。")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return [f"[{profile_path}] JSON構文エラー: {exc}"]

    site = data.get("dd_site", "")
    if site not in VALID_DD_SITES:
        issues.append(f"[{profile_path}] `dd_site` ('{site}') が不正です。`app.` 等を除いた {sorted(VALID_DD_SITES)} のいずれかを指定してください。")
    req_tags = {"tenant", "system", "sys_code", "env", "managed_by"}
    missing = req_tags - set(data.get("mandatory_tags", []))
    if missing:
        issues.append(f"[{profile_path}] `mandatory_tags` に必須タグ {sorted(missing)} が不足しています。")
    return issues


def main():
    parser = argparse.ArgumentParser(description="Datadog API Key & DD_SITE Connectivity Checker")
    parser.add_argument("--offline", action="store_true", help="外部API通信を行わずローカル環境変数フォーマットのみ検証する")
    parser.add_argument("--verify-profile", help="configs/dd_site_profile.json の検査を実行する")
    args = parser.parse_args()

    if args.verify_profile:
        issues = verify_profile_json(Path(args.verify_profile))
        if issues:
            print("❌ サイトプロファイル検査エラー:")
            for iss in issues:
                print(f"  ・{iss}")
            raise SystemExit(1)
        print(f"✅ PASS: サイトプロファイル ({args.verify_profile}) の構文・リージョン・機密未混入を確認しました！")
        return

    site = os.environ.get("DD_SITE", "").strip()
    api_key = os.environ.get("DD_API_KEY", "").strip()

    if site not in VALID_DD_SITES:
        raise SystemExit(f"❌ DD_SITE='{site}' が未設定または不正です（有効値: {sorted(VALID_DD_SITES)}）。`set -a && source .env && set +a` を確認してください。")
    if len(api_key) < 16:
        raise SystemExit("❌ DD_API_KEY が未設定または短すぎます。")

    masked = "*" * (len(api_key) - 4) + api_key[-4:]
    print(f"=== Datadog 接続診断 (DD_SITE={site}, DD_API_KEY={masked}) ===")

    if args.offline:
        print("✅ [OFFLINE MODE] 環境変数 DD_SITE と DD_API_KEY のフォーマット・マスク分離確認OK！")
        return

    url = f"https://api.{site}/api/v1/validate"
    req = urllib.request.Request(url, headers={"DD-API-KEY": api_key}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            if body.get("valid") is True:
                print("✅ Datadog API 接続確認OK (valid=true)！正しいリージョンとAPIキーで認証されました。")
            else:
                raise SystemExit(f"❌ API応答で valid=false が返りました: {body}")
    except urllib.error.HTTPError as he:
        raise SystemExit(
            f"❌ HTTP {he.code} エラー: APIキーが誤っているか、DD_SITE='{site}' がトライアル組織のリージョン（ap1 / us5 / datadoghq.com 等）と一致していません！"
        )
    except Exception as exc:
        raise SystemExit(f"❌ 通信エラー ({exc})。社内プロキシ環境の場合は `--offline` を付けて進めてください。")


if __name__ == "__main__":
    main()
