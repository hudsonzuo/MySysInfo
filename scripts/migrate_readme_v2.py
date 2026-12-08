#!/usr/bin/env python3
"""T1-A 批量迁移（2026-12-02 第三阶段收尾）：README 快照类分区标准化为 v2 格式。

- 识别快照类分区：标题含 实测/现状/快照，或 "## 本机" 前缀（已标准化的跳过）
- 标题改写为 "## 历史实测（快照，勿作现状）"；原标题携带额外信息时以 "> 原分区：…" 保留
- 分区首插入 "快照日期：…"（标题内日期 > 分区内日期 > 前言"验证："行）
- 幂等：已含 "历史实测（快照" 的分区不再改写
- 不动：命令样行/围栏块/修正注记（双记录人工处理）——本脚本只做机械标准化

用法：
  python scripts/migrate_readme_v2.py            # dry-run，打印将改动的文件
  python scripts/migrate_readme_v2.py --apply    # 实际写回
"""
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
TREE = BASE / "tree"

GENERIC_HEADERS = {"## 当前环境实测", "## 本机实测", "## 实测", "## 原始快照", "## 工具面实测"}
SNAP_LIKE = re.compile(r"实测|现状|快照")
BENJI = re.compile(r"^##\s*本机")
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
SNAP_DATE_LINE = re.compile(r"^快照日期[:：]\s*(\d{4}-\d{2}-\d{2})")
VERIFY = re.compile(r"^验证[:：]\s*(\d{4}-\d{2}-\d{2})", re.M)
STD_HEADER = "## 历史实测（快照，勿作现状）"


def migrate(text: str) -> tuple[str, int]:
    lines = text.splitlines()
    fm_date = None
    m = VERIFY.search(text)
    if m:
        fm_date = m.group(1)
    out: list[str] = []
    changed = 0
    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i]
        if ln.startswith("## ") and "历史实测（快照" not in ln:
            header = ln.rstrip()
            j = i + 1
            while j < n and not lines[j].startswith("## "):
                j += 1
            body = lines[i + 1: j]
            if SNAP_LIKE.search(header) or BENJI.match(header):
                date = None
                dm = DATE_RE.search(header)
                if dm:
                    date = dm.group(1)
                if date is None:
                    for b in body:
                        bm = SNAP_DATE_LINE.match(b.strip())
                        if bm:
                            date = bm.group(1)
                            break
                if date is None:
                    date = fm_date
                out.append(STD_HEADER)
                if header not in GENERIC_HEADERS:
                    out.append(f"> 原分区：{header[3:].strip()}")
                if date:
                    out.append(f"快照日期：{date}")
                out.extend(body)
                changed += 1
                i = j
                continue
        out.append(ln)
        i += 1
    tail = "\n" if text.endswith("\n") else ""
    return "\n".join(out) + tail, changed


def main() -> int:
    apply = "--apply" in sys.argv
    total_files = total_secs = 0
    undated: list[str] = []
    for f in sorted(TREE.rglob("README.md")):
        text = f.read_text(encoding="utf-8", errors="replace")
        new, n = migrate(text)
        if n == 0:
            continue
        total_files += 1
        total_secs += n
        rel = f.relative_to(BASE).as_posix()
        if "快照日期" not in "\n".join(new.splitlines()[new.splitlines().index(STD_HEADER):STD_HEADER and new.splitlines().index(STD_HEADER) + 3] or []) and not VERIFY.search(new):
            undated.append(rel)
        print(f"{'改写' if apply else 'dry'} {rel}（{n} 个快照分区）")
        if apply:
            f.write_text(new, encoding="utf-8")
    print(f"\n共 {total_files} 份文件、{total_secs} 个快照分区{'（已写回）' if apply else '（dry-run，加 --apply 执行）'}")
    if undated:
        print("无日期可提取的文件（注入端将按'日期未知'重标注）：")
        for u in undated:
            print(f"  - {u}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
