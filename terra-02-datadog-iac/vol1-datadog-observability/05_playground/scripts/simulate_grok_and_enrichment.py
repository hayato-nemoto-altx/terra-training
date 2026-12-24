#!/usr/bin/env python3
"""第3・4コマ用：Datadog Grok Parser + Date/Status/Service Remappers + Reference Table CSV Lookup ローカル検証エンジン"""
import argparse
import csv
import json
from pathlib import Path
import re

GROK_TOKEN_RE = re.compile(r'%\{([a-zA-Z0-9_]+)(?:\("[^"]*"\))?:([a-zA-Z0-9_.]+)(?::([a-zA-Z0-9_]+))?\}')


def compile_datadog_grok_rule(match_rules: str) -> tuple[re.Pattern, dict[str, str]]:
    """Datadog Grok パターンを厳密な Python 正規表現と型変換マップへコンパイルする
    ※ Datadog 仕様通り %{word:...} はハイフン '-' にマッチしない (\w+) ため、bsn-prd-api01 等には %{notSpace:...} が必須！
    """
    first_line = [l.strip() for l in match_rules.splitlines() if l.strip() and not l.strip().startswith("#")][0]
    parts = first_line.split(None, 1)
    if len(parts) != 2:
        raise ValueError(f"Grok match_rules は `<rule_name> <pattern>` の形式で記述してください: {first_line}")
    _, pattern_src = parts

    type_casts: dict[str, str] = {}
    regex_buf = ["^"]
    pos = 0
    for m in GROK_TOKEN_RE.finditer(pattern_src):
        literal = pattern_src[pos:m.start()]
        # Preserve escaped brackets like \[ and \] while escaping plain regex metacharacters
        i = 0
        while i < len(literal):
            if literal[i] == "\\" and i + 1 < len(literal):
                regex_buf.append(re.escape(literal[i + 1]))
                i += 2
            else:
                regex_buf.append(re.escape(literal[i]))
                i += 1

        matcher, attr_name, explicit_cast = m.group(1), m.group(2), m.group(3)
        py_group = attr_name.replace(".", "__")
        if matcher == "date":
            sub_re = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z"
            type_casts[attr_name] = "date"
        elif matcher == "word":
            sub_re = r"[A-Za-z0-9_]+"  # Intentionally excludes '-' just like Datadog Grok!
            type_casts[attr_name] = explicit_cast or "string"
        elif matcher == "notSpace":
            sub_re = r"\S+"
            type_casts[attr_name] = explicit_cast or "string"
        elif matcher == "integer":
            sub_re = r"-?\d+"
            type_casts[attr_name] = "integer"
        elif matcher in ("number", "float"):
            sub_re = r"-?\d+(?:\.\d+)?"
            type_casts[attr_name] = "float"
        elif matcher == "data":
            sub_re = r".*?"
            type_casts[attr_name] = explicit_cast or "string"
        else:
            raise ValueError(f"未対応の Grok マッチャーです: %{{{matcher}:{attr_name}}}")

        regex_buf.append(f"(?P<{py_group}>{sub_re})")
        pos = m.end()

    tail = pattern_src[pos:]
    i = 0
    while i < len(tail):
        if tail[i] == "\\" and i + 1 < len(tail):
            regex_buf.append(re.escape(tail[i + 1]))
            i += 2
        else:
            regex_buf.append(re.escape(tail[i]))
            i += 1
    regex_buf.append("$")
    return re.compile("".join(regex_buf)), type_casts


def load_reference_table(lookup_cfg: dict, base_dir: Path) -> tuple[str, dict[str, dict]]:
    csv_path = Path(lookup_cfg["source_csv"])
    if not csv_path.exists():
        csv_path = (base_dir / lookup_cfg["source_csv"]).resolve()
    pk = lookup_cfg["primary_key"]
    table: dict[str, dict] = {}
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            table[row[pk]] = row
    return pk, table


def main():
    parser = argparse.ArgumentParser(description="Datadog Grok Pipeline & Reference Table Lookup Simulator")
    parser.add_argument("--pipeline", required=True, help="pipelines/bison_legacy_grok.json")
    parser.add_argument("--samples", required=True, help="sample_data/legacy_gateway_samples.txt")
    parser.add_argument("--lookup", help="pipelines/error_lookup_mapping.json (第4コマで指定)")
    args = parser.parse_args()

    pipe = json.loads(Path(args.pipeline).read_text(encoding="utf-8"))
    procs = pipe.get("processors", [])
    proc_types = [p.get("type") for p in procs]

    issues = []
    for req_t in ("grok-parser", "date-remapper", "status-remapper", "service-remapper"):
        if req_t not in proc_types:
            issues.append(f"パイプラインに必須プロセッサ `{req_t}` が含まれていません。")
    if "grok-parser" in proc_types and proc_types[0] != "grok-parser":
        issues.append("`grok-parser` は Remapper より先（先頭）に配置する必要があります。")
    if issues:
        for iss in issues:
            print("  ・" + iss)
        raise SystemExit(1)

    grok_proc = next(p for p in procs if p["type"] == "grok-parser")
    compiled_re, type_casts = compile_datadog_grok_rule(grok_proc["grok"]["match_rules"])

    lookup_cfg = json.loads(Path(args.lookup).read_text(encoding="utf-8")) if args.lookup else None
    ref_table = load_reference_table(lookup_cfg, Path.cwd())[1] if lookup_cfg else {}

    lines = [l.strip() for l in Path(args.samples).read_text(encoding="utf-8").splitlines() if l.strip()]
    parsed_events = []

    for idx, line in enumerate(lines, 1):
        m = compiled_re.match(line)
        if not m:
            raise SystemExit(f"❌ Grok パース失敗 (行 {idx}): {line}\nヒント: ハイフンを含むホスト名やコードに %{{word}} ではなく %{{notSpace}} を使っているか確認してください！")

        attrs = {}
        for k, v in m.groupdict().items():
            orig_k = k.replace("__", ".")
            cast = type_casts.get(orig_k, "string")
            attrs[orig_k] = int(v) if cast == "integer" else (float(v) if cast == "float" else v)

        # Apply remappers
        official = {}
        for p in procs[1:]:
            ptype = p["type"]
            src_key = next((s for s in p.get("sources", []) if s in attrs), None)
            if ptype == "date-remapper" and src_key:
                official["@timestamp"] = attrs[src_key]
            elif ptype == "status-remapper" and src_key:
                official["status"] = str(attrs[src_key]).lower()
            elif ptype == "service-remapper" and src_key:
                official["service"] = attrs[src_key]

        # Apply Reference Table lookups if provided
        if lookup_cfg:
            for lp in lookup_cfg.get("lookup_processors", []):
                s_val = str(attrs.get(lp["source_attribute"], ""))
                matched_row = ref_table.get(s_val)
                if matched_row and lp["lookup_column"] in matched_row:
                    attrs[lp["target_attribute"]] = matched_row[lp["lookup_column"]]
                else:
                    attrs[lp["target_attribute"]] = lp.get("default_value", "")

        event_out = {**official, "attributes": attrs}
        parsed_events.append(event_out)
        print(f"  [Line {idx}] {json.dumps(event_out, ensure_ascii=False)}")

    # Verify integer cast on latency_ms and remapper fields
    first_ev = parsed_events[0]
    if not isinstance(first_ev["attributes"].get("latency_ms"), int):
        raise SystemExit("❌ `latency_ms` が整数型(integer)として抽出されていません（`%{integer:latency_ms}` を使用してください）。")
    for req_off in ("@timestamp", "status", "service"):
        if req_off not in first_ev:
            raise SystemExit(f"❌ Remapper による公式属性 `{req_off}` の昇格が確認できませんでした。")

    if lookup_cfg:
        for req_enr in ("owner_team", "runbook_id", "customer_impact", "auto_call"):
            if req_enr not in first_ev["attributes"]:
                raise SystemExit(f"❌ Reference Table Lookup による属性 `{req_enr}` が付与されていません。")
        print("\n✅ PASS: Grok パース ＋ 3種 Remapper ＋ Reference Table エラーカタログ結合が 100% 成功しました！")
    else:
        print("\n✅ PASS: 全サンプルログの Grok パースおよび Date/Status/Service Remapper 適用が 100% 成功しました！")


if __name__ == "__main__":
    main()
