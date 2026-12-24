#!/usr/bin/env python3
"""Python 3 標準ライブラリのみで動作する Ansible INI Inventory ＆ Playbook YAML サブセットパーサ
外部パッケージ (PyYAML / ansible) がインストールされていない制限PCでも正確に構造解析・シミュレーションを行えます。
"""
from pathlib import Path
import re


def parse_ini_inventory(ini_path: Path) -> dict:
    """INI 形式の Ansible Inventory を解析し、groups / children / all_vars / hosts を返す"""
    raw = ini_path.read_text(encoding="utf-8")
    groups: dict[str, list[str]] = {}
    children_map: dict[str, list[str]] = {}
    group_vars: dict[str, dict[str, str]] = {}
    host_vars: dict[str, dict[str, str]] = {}

    section_type = "group"
    current_sec = "ungrouped"

    for idx, line in enumerate(raw.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith(";") or s.startswith("#"):
            continue
        if s.startswith("[") and s.endswith("]"):
            inner = s[1:-1].strip()
            if inner.endswith(":children"):
                section_type = "children"
                current_sec = inner[:-len(":children")]
                children_map.setdefault(current_sec, [])
            elif inner.endswith(":vars"):
                section_type = "vars"
                current_sec = inner[:-len(":vars")]
                group_vars.setdefault(current_sec, {})
            else:
                section_type = "group"
                current_sec = inner
                groups.setdefault(current_sec, [])
            continue

        if section_type == "children":
            children_map[current_sec].append(s)
        elif section_type == "vars":
            if "=" not in s:
                raise ValueError(f"[{ini_path}:{idx}] Invalid [*:vars] entry: {s}")
            k, v = s.split("=", 1)
            group_vars[current_sec][k.strip()] = v.strip().strip('"').strip("'")
        else:
            tokens = s.split()
            hname = tokens[0]
            groups.setdefault(current_sec, [])
            if hname not in groups[current_sec]:
                groups[current_sec].append(hname)
            hdict = host_vars.setdefault(hname, {})
            for tok in tokens[1:]:
                if "=" in tok:
                    k, v = tok.split("=", 1)
                    hdict[k.strip()] = v.strip().strip('"').strip("'")

    # Expand :children groups
    def resolve_group_hosts(gname: str, visited: set[str] | None = None) -> list[str]:
        visited = visited or set()
        if gname in visited:
            return []
        visited.add(gname)
        acc = list(groups.get(gname, []))
        for child in children_map.get(gname, []):
            for h in resolve_group_hosts(child, visited):
                if h not in acc:
                    acc.append(h)
        return acc

    all_group_names = set(groups.keys()) | set(children_map.keys())
    resolved_groups = {g: resolve_group_hosts(g) for g in all_group_names}
    all_hosts = []
    for h in host_vars.keys():
        if h not in all_hosts:
            all_hosts.append(h)
    resolved_groups["all"] = all_hosts

    # Merge [all:vars] + group vars + host vars per host
    effective_hosts = {}
    base_all_vars = dict(group_vars.get("all", {}))
    for h in all_hosts:
        merged = dict(base_all_vars)
        for g, hlist in resolved_groups.items():
            if g != "all" and h in hlist and g in group_vars:
                merged.update(group_vars[g])
        merged.update(host_vars.get(h, {}))
        merged["inventory_hostname"] = h
        effective_hosts[h] = merged

    return {
        "groups": resolved_groups,
        "all_vars": base_all_vars,
        "hosts": effective_hosts,
    }


def _strip_yaml_comment(line: str) -> str:
    in_s, in_d = False, False
    for i, ch in enumerate(line):
        if ch == "'" and not in_d:
            in_s = not in_s
        elif ch == '"' and not in_s:
            in_d = not in_d
        elif ch == "#" and not in_s and not in_d:
            if i == 0 or line[i - 1].isspace():
                return line[:i].rstrip()
    return line.rstrip()


def _parse_scalar(val: str):
    val = val.strip()
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        return val[1:-1]
    low = val.lower()
    if low in ("true", "yes"):
        return True
    if low in ("false", "no"):
        return False
    if low in ("null", "none", "~"):
        return None
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(x) for x in inner.split(",")]
    return val


def _split_kv(text: str) -> tuple[str, str | None]:
    in_s, in_d = False, False
    for i, ch in enumerate(text):
        if ch == "'" and not in_d:
            in_s = not in_s
        elif ch == '"' and not in_s:
            in_d = not in_d
        elif ch == ":" and not in_s and not in_d:
            if i + 1 == len(text) or text[i + 1].isspace():
                key = text[:i].strip().strip('"').strip("'")
                rest = text[i + 1:].strip()
                return key, (rest if rest != "" else None)
    raise ValueError(f"YAML キー・値の区切り ':' が不正です: {text}")


def parse_yaml_playbook(yaml_path: Path):
    """タブ文字検査付きの純粋 Python YAML パーサ（Ansible Playbook 構造を完全サポート）"""
    raw = yaml_path.read_text(encoding="utf-8")
    tokens: list[tuple[int, int, str]] = []
    for lno, raw_line in enumerate(raw.splitlines(), 1):
        if "\t" in raw_line:
            raise ValueError(f"[{yaml_path}:{lno}] YAML ではタブ文字(Tab)は禁止です。半角スペースを使用してください。")
        cleaned = _strip_yaml_comment(raw_line)
        stripped = cleaned.strip()
        if not stripped or stripped in ("---", "..."):
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        tokens.append((lno, indent, stripped))

    if not tokens:
        return []

    def parse_node(idx: int, min_indent: int):
        _, indent, text = tokens[idx]
        if text.startswith("- ") or text == "-":
            return parse_seq(idx, indent)
        return parse_map(idx, indent)

    def parse_seq(idx: int, seq_indent: int):
        arr = []
        n = len(tokens)
        while idx < n:
            lno, indent, text = tokens[idx]
            if indent < seq_indent:
                break
            if indent > seq_indent or not (text.startswith("- ") or text == "-"):
                raise ValueError(f"[{yaml_path}:{lno}] リストのインデント({indent})が不正です（期待: {seq_indent}）: {text}")

            after_dash = text[2:].strip() if text.startswith("- ") else ""
            idx += 1
            if not after_dash:
                if idx < n and tokens[idx][1] > seq_indent:
                    child, idx = parse_node(idx, tokens[idx][1])
                    arr.append(child)
                else:
                    arr.append(None)
                continue

            # Check if `- key: val` starts an inline mapping item
            is_inline_map = False
            try:
                k, v_rest = _split_kv(after_dash)
                is_inline_map = True
            except ValueError:
                is_inline_map = False

            if is_inline_map:
                item_dict = {}
                if v_rest is not None:
                    item_dict[k] = _parse_scalar(v_rest)
                else:
                    if idx < n and tokens[idx][1] > seq_indent:
                        child, idx = parse_node(idx, tokens[idx][1])
                        item_dict[k] = child
                    else:
                        item_dict[k] = None

                # Consume sibling keys belonging to this list-item mapping (indented > seq_indent)
                if idx < n and tokens[idx][1] > seq_indent:
                    item_indent = tokens[idx][1]
                    more_map, idx = parse_map(idx, item_indent)
                    item_dict.update(more_map)
                arr.append(item_dict)
            else:
                arr.append(_parse_scalar(after_dash))
        return arr, idx

    def parse_map(idx: int, map_indent: int):
        mapping = {}
        n = len(tokens)
        while idx < n:
            lno, indent, text = tokens[idx]
            if indent < map_indent:
                break
            if text.startswith("- ") or text == "-":
                break
            if indent != map_indent:
                raise ValueError(f"[{yaml_path}:{lno}] マップのインデント({indent})が揃っていません（期待: {map_indent}）: {text}")
            k, v_rest = _split_kv(text)
            idx += 1
            if v_rest is not None:
                mapping[k] = _parse_scalar(v_rest)
            else:
                if idx < n and tokens[idx][1] > map_indent:
                    child, idx = parse_node(idx, tokens[idx][1])
                    mapping[k] = child
                else:
                    mapping[k] = None
        return mapping, idx

    result, next_i = parse_node(0, tokens[0][1])
    if next_i != len(tokens):
        lno, _, txt = tokens[next_i]
        raise ValueError(f"[{yaml_path}:{lno}] 解析できない末尾ブロックがあります: {txt}")
    return result
