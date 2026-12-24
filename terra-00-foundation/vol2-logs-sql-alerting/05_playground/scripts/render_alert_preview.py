#!/usr/bin/env python3
"""通知テンプレートJSONのプレースホルダー変数を展開してプレビュー表示し、初動対応情報の網羅性を検査するツール"""
import argparse
import json
from pathlib import Path
import re

SAMPLE_EVENT = {
    "timestamp": "2026-12-24T04:15:00Z",
    "severity": "CRITICAL",
    "env": "prd",
    "tenant": "terramart",
    "system": "beaver",
    "sys_code": "bvr",
    "host": "bvr-prd-wrk01",
    "value": "94.2",
    "threshold": "90.0",
    "error_code": "CPU_SUSTAINED_HIGH",
}

REQUIRED_VARS = ["{{severity}}", "{{env}}", "{{tenant}}", "{{sys_code}}", "{{host}}"]


def render_text(tmpl: str, ctx: dict) -> str:
    out = tmpl
    for k, v in ctx.items():
        out = out.replace("{{" + k + "}}", str(v))
    return out


def validate_template_dict(data: dict) -> list[str]:
    issues = []
    title_t = str(data.get("title_template", ""))
    body_t = str(data.get("body_template", ""))
    combined = title_t + "\n" + body_t

    for rv in REQUIRED_VARS:
        if rv not in combined:
            issues.append(f"必須テンプレート変数 `{rv}` がタイトルまたは本文に含まれていません。")

    if "{{value}}" not in combined and "{{error_code}}" not in combined:
        issues.append("事象の具体値（`{{value}}` または `{{error_code}}`）を通知に含めてください。")

    if len(body_t.strip()) < 80 or ("1." not in body_t and "初動" not in body_t):
        issues.append("本文（`body_template`）に受け手がすぐ動ける具体的な初動対応ステップ（`1. ...`）を記載してください。")

    target = str(data.get("notify_target", ""))
    if not ("@" in target or "#" in target):
        issues.append("`notify_target` にはチームメンション（`@platform-ops` 等）またはチャンネル名（`#alert-...`）を指定してください。")

    raw_emails = re.findall(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", combined + " " + target)
    real_emails = [e for e in raw_emails if not e.endswith("@example.com")]
    if real_emails:
        issues.append(f"個人の生メールアドレスと思しき文字列 {real_emails} が含まれています。")

    return issues


def main():
    parser = argparse.ArgumentParser(description="アラート通知テンプレート プレビュー＆品質検査")
    parser.add_argument("--template", required=True, help="通知テンプレート .json パス")
    args = parser.parse_args()

    data = json.loads(Path(args.template).read_text(encoding="utf-8"))
    print("=== 展開プレビュー ===")
    print("宛先  :", data.get("notify_target"))
    print("件名  :", render_text(data.get("title_template", ""), SAMPLE_EVENT))
    print("本文  :\n" + render_text(data.get("body_template", ""), SAMPLE_EVENT))
    print("======================")

    issues = validate_template_dict(data)
    if issues:
        print(f"\n❌ {len(issues)} 件の改善ポイントがあります:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)

    print("\n✅ PASS (即戦力の通知テンプレートです！)")


if __name__ == "__main__":
    main()
