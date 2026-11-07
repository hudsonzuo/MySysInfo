#!/usr/bin/env python3
"""keys.md v1 → v2 迁移（详设 v1.2 D6：词类分字段、route 结构化、keys[0] 去段名冗余）。

规则：
- keys[0] == 节点段名 → 删除（K3）
- 纯 ASCII 词 → keys:（工具/来源词）
- 命中意图词表 → intent:；命中主语词表 → subject:（精确匹配）
- 其余（含中文概念/口语）→ alias:
- not 散文中 （→ X） 提取 route: 排除词→绝对路径；X 按 存在性探测 解析
  （锚点尝试：本节点/父目录/根；纯段名做后缀唯一匹配），失败跳过并记录
- scope/not 散文原样保留；README 不动
用法：python3 migrate_keys_v2.py [--apply]（默认 dry-run）
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "tree"

INTENT_WORDS = {
    "多大", "大小", "占多大空间", "多少", "清单", "版本", "运行态", "运行状态",
    "状态", "归属", "文件归属", "剩余", "剩多少空间", "占用", "水位", "耗时",
    "型号", "规格", "启动耗时", "开机耗时", "清单盘点",
}
SUBJECT_WORDS = {
    "内核", "网卡", "内存", "防火墙", "网关", "磁盘", "日志", "端口", "服务",
    "进程", "会话", "用户", "软件包", "网络", "声卡", "显卡", "键盘", "鼠标",
    "蓝牙", "电池", "CPU", "负载",
}
ASCII_RE = re.compile(r"^[\x20-\x7e]+$")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
FIELD_RE = re.compile(r"^(subject|intent|keys|alias|scope|not|route):\s?(.*)$")


def nospace(s: str) -> str:
    return re.sub(r"\s+", "", s)


def load_tree() -> set[str]:
    paths = set()
    for p in ROOT.rglob("*"):
        if p.is_dir():
            rel = p.relative_to(ROOT).as_posix()
            if rel != ".":
                paths.add(rel)
    return paths


def resolve_ref(ref: str, node: str, tree: set[str]) -> str | None:
    """把 not 箭头目标解析为绝对路径；多锚点存在性探测。"""
    ref = ref.strip().strip("`").rstrip("）)").strip()
    if not ref or ref in {"README"}:
        return None
    # “同目录/../README 即 X/Y” 形态：取 即 后的绝对路径
    if " 即 " in ref:
        ref = ref.split(" 即 ", 1)[1].strip()
    parts = [p for p in ref.split("/") if p]
    if not parts:
        return None
    if parts[0] == "同目录":
        anchors = [node, "/".join(node.split("/")[:-1])]
        rest = parts[1:]
        outs = []
        for a in anchors:
            seg = a.split("/")
            ok = True
            for p in rest:
                if p == "..":
                    if len(seg) <= 1:
                        ok = False
                        break
                    seg.pop()
                else:
                    seg.append(p)
            if ok:
                outs.append("/".join(seg))
        outs.append("/".join(rest))  # 根锚点
        for o in outs:
            if o in tree:
                return o
        return None
    cand = "/".join(parts)
    if cand in tree:
        return cand
    # 纯段名/相对名：后缀唯一匹配
    tail = parts[-1]
    suf = [p for p in tree if p.split("/")[-1] == tail]
    if len(suf) == 1 and len(parts) <= 2:
        return suf[0]
    if len(parts) == 1:
        first = [p for p in tree if p.split("/")[0] == parts[0]]
        if len(first) == 1:
            return first[0]
    return None


def split_alternatives(target: str) -> list[str]:
    """“A 与 B”“A 或 B”拆分为多个目标。"""
    out = [target]
    for sep in (" 与 ", " 或 ", " and "):
        nxt = []
        for t in out:
            nxt.extend(x.strip() for x in t.split(sep))
        out = nxt
    return [t for t in out if t]


def extract_routes(not_text: str, node: str, tree: set[str]) -> tuple[list[str], list[str]]:
    routes: list[str] = []
    unresolved: list[str] = []
    for clause in re.split(r"[；;。]", not_text):
        m = re.search(r"(.+?)[（(]→\s*(.+?)[）)]\s*$", clause.strip())
        if not m:
            continue
        phrase = m.group(1).strip(" ，,")
        for ref in split_alternatives(m.group(2)):
            resolved = resolve_ref(ref, node, tree)
            if resolved:
                routes.append(f"{phrase}→{resolved}")
            else:
                unresolved.append(f"{node}: {phrase!r} → {ref!r}")
    return routes, unresolved


def classify(words: list[str], segment: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"subject": [], "intent": [], "alias": [], "keys": []}
    for w in words:
        w = w.strip()
        if not w:
            continue
        if nospace(w) == nospace(segment):
            continue  # K3：段名冗余
        if w in SUBJECT_WORDS:
            out["subject"].append(w)
        elif w in INTENT_WORDS:
            out["intent"].append(w)
        elif ASCII_RE.match(w) and not CJK_RE.search(w):
            out["keys"].append(w)
        else:
            out["alias"].append(w)
    return out


def migrate(apply: bool) -> None:
    tree = load_tree()
    stats = {"files": 0, "dropped_seg": 0, "routes": 0}
    unresolved_all: list[str] = []
    for kf in sorted(ROOT.rglob("keys.md")):
        node = kf.parent.relative_to(ROOT).as_posix()
        segment = node.split("/")[-1]
        lines = kf.read_text(encoding="utf-8").splitlines()
        fields: dict[str, str] = {}
        order: list[str] = []
        for line in lines:
            m = FIELD_RE.match(line.strip())
            if m and m.group(1) not in fields:
                fields[m.group(1)] = m.group(2).strip()
                order.append(m.group(1))
        keys_v1 = [t.strip() for t in fields.get("keys", "").replace("，", ",").split(",") if t.strip()]
        alias_v1 = [t.strip() for t in fields.get("alias", "").replace("，", ",").split(",") if t.strip()]
        if any(nospace(k) == nospace(segment) for k in keys_v1[:1]):
            stats["dropped_seg"] += 1
        cls = classify(keys_v1 + alias_v1, segment)
        # 重跑幂等：保留已迁移文件中人工/先前判定的 subject/intent
        for name in ("subject", "intent"):
            keep = [t.strip() for t in fields.get(name, "").replace("，", ",").split(",") if t.strip()]
            for w in keep:
                if w not in cls[name]:
                    cls[name].append(w)
        routes, unresolved = extract_routes(fields.get("not", ""), node, tree)
        unresolved_all.extend(unresolved)
        stats["routes"] += len(routes)
        stats["files"] += 1

        out_lines: list[str] = []
        for name in ("subject", "intent", "alias", "keys"):
            if cls[name]:
                out_lines.append(f"{name}: " + ", ".join(cls[name]))
        if routes:
            out_lines.append("route: " + "; ".join(routes))
        for name in ("scope", "not"):
            if name in fields:
                out_lines.append(f"{name}: {fields[name]}")
        new_text = "\n".join(out_lines) + "\n"
        if apply:
            kf.write_text(new_text, encoding="utf-8")
        else:
            print(f"== {node} ==")
            print(new_text)
    print(f"\n[{'APPLIED' if apply else 'DRY-RUN'}] files={stats['files']} "
          f"dropped_segname={stats['dropped_seg']} routes={stats['routes']} "
          f"unresolved_routes={len(unresolved_all)}")
    for u in unresolved_all:
        print("  UNRESOLVED", u)


if __name__ == "__main__":
    migrate(apply="--apply" in sys.argv)
