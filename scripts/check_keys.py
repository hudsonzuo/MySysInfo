#!/usr/bin/env python3
"""keys.md v2 结构校验（详设 v1.2 §11 D6 验收项）。

验收：
  R1 route 可解析率 100%（route 目标必须是树内存在的绝对路径）
  R2 裸主语词全覆盖（服务/进程/会话/端口/用户/磁盘/日志/软件包 各≥1 节点 subject 认领）
  R3 keys[0] 无段名冗余（首词 != 节点段名及其去latin变体）
  R4 字段顺序约定 subject,intent,alias,keys,route,scope,not（乱序告警不计失败）
  R5 未知字段/空文件告警
  R7 route 短语禁裸主题词（≤2字或恰为节点段名→FAIL；==目标自身段名之外的节点名→WARN）
  R8 交叉 route 对告警（A→B 且 B→A，V1 中心语命中制下允许但需人工确认）
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "tree"
ORDER = ["subject", "intent", "alias", "keys", "route", "scope", "not"]
BARE_SUBJECTS = ["服务", "进程", "会话", "端口", "用户", "磁盘", "日志", "软件包"]
# D5 受控意图词表（问式为主，供召回路2字面命中）
INTENT_VOCAB = {
    "哪些", "清单", "多少", "多大", "归属", "版本", "型号", "规格", "状态",
    "占用", "水位", "剩余", "耗时", "开机耗时", "在跑", "开着", "正常吗",
    "报错", "日志", "配置", "排查", "原理", "方法", "区别",
    "厂家", "品牌", "序列号", "几根", "几个",  # 2026-11-07 人工策展纳入
    "状态查看", "配置修改方法",  # 2026-11-09 补收（76545d3 手改策展）
}


def nospace(s: str) -> str:
    return re.sub(r"\s+", "", s)


def seg_variants(seg: str) -> set[str]:
    out = {nospace(seg)}
    if "-" in seg:
        out.add(nospace(seg.split("-", 1)[1]))
    return out


def main() -> int:
    tree = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_dir()}
    node_names: set[str] = set()
    for p in tree:
        for seg in p.split("/"):
            node_names |= seg_variants(seg)
    routes_map: dict[str, list[tuple[str, str]]] = {}
    failures: list[str] = []
    warns: list[str] = []
    subject_owner: dict[str, set[str]] = {w: set() for w in BARE_SUBJECTS}
    n = 0
    for kf in sorted(ROOT.rglob("keys.md")):
        n += 1
        node = kf.parent.relative_to(ROOT).as_posix()
        fields: dict[str, str] = {}
        order_seen: list[str] = []
        for line in kf.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^([a-z_]+):\s?(.*)$", line)
            if not m:
                warns.append(f"{node}: 无法解析行 {line[:30]!r}")
                continue
            name, val = m.group(1), m.group(2).strip()
            if name not in fields:
                fields[name] = val
                order_seen.append(name)
            if name not in ORDER:
                warns.append(f"{node}: 未知字段 {name}")
        # R1 route
        for entry in fields.get("route", "").split(";"):
            entry = entry.strip()
            if not entry:
                continue
            if "→" not in entry:
                failures.append(f"R1 {node}: route 条目缺箭头 {entry!r}")
                continue
            phrase, target = entry.rsplit("→", 1)
            phrase, target = phrase.strip(), target.strip()
            routes_map.setdefault(node, []).append((phrase, target))
            if target not in tree:
                failures.append(f"R1 {node}: route 目标不存在 {target!r}")
                continue
            # R7 裸主题词
            tgt_segs = seg_variants(target.split("/")[-1])
            for branch in re.split(r"[与或和、/]", nospace(phrase)):
                branch = branch.strip()
                if not branch or branch in INTENT_VOCAB:
                    continue
                if branch in node_names:
                    if len(branch) <= 2:
                        failures.append(f"R7 {node}: route 短语裸主题词 {branch!r}（≤2字主题词，须带区分词）")
                    elif branch not in tgt_segs:
                        warns.append(f"R7 {node}: route 短语为他节点段名 {branch!r}（需人工确认）")
                elif len(branch) <= 2:
                    warns.append(f"R7 {node}: route 短语短分支 {branch!r}（建议带区分词）")
        # R2 subject 认领
        for w in [t.strip() for t in fields.get("subject", "").replace("，", ",").split(",") if t.strip()]:
            if w in subject_owner:
                subject_owner[w].add(node)
        # R6 intent 全覆盖 + 受控词表
        intents = [t.strip() for t in fields.get("intent", "").replace("，", ",").split(",") if t.strip()]
        if not intents:
            failures.append(f"R6 {node}: intent 为空")
        for w in intents:
            if w not in INTENT_VOCAB:
                failures.append(f"R6 {node}: intent 词 {w!r} 不在受控词表")
        # R3 keys[0] 段名冗余
        keys = [t.strip() for t in fields.get("keys", "").replace("，", ",").split(",") if t.strip()]
        segs = seg_variants(node.split("/")[-1])
        if keys and nospace(keys[0]) in segs:
            failures.append(f"R3 {node}: keys[0]==段名 {keys[0]!r}")
        # R4 顺序
        idx = [ORDER.index(f) for f in order_seen if f in ORDER]
        if idx != sorted(idx):
            warns.append(f"{node}: 字段顺序 {order_seen} 不符约定")
        # R5
        if not fields:
            warns.append(f"{node}: 空 keys.md")
    for w, owners in subject_owner.items():
        if not owners:
            failures.append(f"R2 裸主语词 {w!r} 无节点认领")
    edges = {(src, tgt) for src, entries in routes_map.items() for _, tgt in entries}
    seen_pairs: set[tuple[str, str]] = set()
    for a, b in sorted(edges):
        if a < b and (b, a) in edges and (min(a, b), max(a, b)) not in seen_pairs:
            seen_pairs.add((min(a, b), max(a, b)))
            warns.append(f"R8 交叉route对: {a} ↔ {b}")
    print(f"keys.md 共 {n} 份")
    print(f"[R2] 裸主语词认领：")
    for w, owners in subject_owner.items():
        print(f"   {w}: {len(owners)} 节点 e.g. {sorted(owners)[:2]}")
    for f in failures:
        print("FAIL", f)
    for w in warns:
        print("WARN", w)
    print(f"\n结果：{'通过' if not failures else f'失败 {len(failures)} 项'}（告警 {len(warns)} 条）")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
