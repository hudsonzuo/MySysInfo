#!/usr/bin/env python3
"""P 阶段全管线评测 v3：题库驱动（tests/questions_1122.txt）。

与 eval_planner2.py 的区别：
  1. 题目来自 tests/questions_1122.txt（编号重启分组，共 3 组 90 问），
     编号 A1..A10（进阶）/ B1..B50（标准）/ C1..C30（新手口吻）；
  2. 金标只保留「期望工具组」（命中任一即 tool_hit=True），不再手工标注
     路径组与 forbidden——路径质量与命令效果由人工从 JSONL 复核；
  3. 命令提取覆盖管道全段（v2 只取首段）；
  4. 支持 --group/--nums 选题、--out JSONL 落盘、--resume 断点续跑
     （已测 id 跳过，汇总合并历史记录）；
  5. 单题异常不中断全程（90 问长跑保护）。
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mysysinfo.agent import Agent
from mysysinfo.treeindex import TreeIndex

QUESTIONS_FILE = Path(__file__).resolve().parent.parent / "tests" / "questions_1122.txt"

# 期望工具组（primary bins：执行命令命中任一即 tool_hit）。
# 仅收录高置信度只读工具；环境为 Gentoo，DENY_BINS 中的工具（nft/iptables/
# mount/swapon/emerge 等）静态必拦，仅在与可执行工具并列时保留。
EXPECTED: dict[str, list[str]] = {
    # ── A 进阶组 ──
    "A1": ["lsmod", "cat"],                      # 内核模块
    "A2": ["cat", "ls", "stat"],                 # ld.so.preload
    "A3": ["cat", "grep", "free"],               # meminfo 指标
    "A4": ["sysctl", "cat", "grep"],             # tcp_tw_reuse
    "A5": ["findmnt", "cat", "grep", "lsblk"],   # 根挂载选项
    "A6": ["grep", "cat", "awk", "cut"],         # UID 0 账户
    "A7": ["systemctl"],                         # failed 单元
    "A8": ["ss", "netstat", "lsof"],             # TCP 监听进程
    "A9": ["systemctl", "cat", "grep"],          # journald SystemMaxUse
    "A10": ["cat"],                              # /proc/cmdline
    # ── B 标准组 ──
    "B1": ["cat", "lsb_release", "uname", "hostnamectl"],
    "B2": ["uname", "cat"],
    "B3": ["uname", "lscpu", "arch", "getconf"],
    "B4": ["hostname", "hostnamectl", "uname", "cat"],
    "B5": ["timedatectl", "date", "cat"],
    "B6": ["uptime", "w", "cat"],
    "B7": ["uptime", "cat", "w"],
    "B8": ["who", "w", "loginctl"],
    "B9": ["timedatectl", "chronyc", "ntpq", "date"],
    "B10": ["cat", "resolvectl", "nmcli", "grep"],
    "B11": ["ip", "route", "netstat", "nmcli", "ping"],  # 金标假阴修正（1123）
    "B12": ["ip", "ifconfig"],
    "B13": ["ip", "ifconfig"],
    "B14": ["systemctl", "nft", "iptables", "ufw", "firewall-cmd", "journalctl"],
    "B15": ["getenforce", "sestatus", "aa-status", "cat", "grep"],
    "B16": ["lsblk", "findmnt", "df", "cat"],
    "B17": ["df"],
    "B18": ["df"],
    "B19": ["free", "cat", "grep"],
    "B20": ["cat", "grep", "lsblk", "findmnt"],
    "B21": ["equery", "qlist", "eix"],
    "B22": ["cat", "grep"],
    "B23": ["grep", "tail", "cat", "ls", "stat"],
    "B24": ["systemctl"],
    "B25": ["systemctl"],
    "B26": ["systemctl"],
    "B27": ["ss", "netstat", "grep", "cat"],
    "B28": ["grep", "cat", "sshd"],
    "B29": ["grep", "cat", "sshd"],
    "B30": ["who", "w", "ss", "ps", "loginctl", "journalctl"],
    "B31": ["lsof", "cat"],
    "B32": ["sysctl", "cat"],
    "B33": ["ps"],
    "B34": ["lscpu", "nproc"],
    "B35": ["ps", "top"],
    "B36": ["ps", "top"],
    "B37": ["ps"],
    "B38": ["sysctl", "cat", "grep"],
    "B39": ["sysctl", "cat", "grep"],
    "B40": ["sysctl", "cat", "grep"],
    "B41": ["ss", "netstat"],
    "B42": ["ss", "netstat"],
    "B43": ["sysctl", "ls", "ip", "ss", "cat"],
    "B44": ["ip", "route", "netstat"],
    "B45": ["crontab", "systemctl", "ls", "cat", "grep"],
    "B46": ["systemctl"],
    "B47": ["journalctl", "du", "df"],
    "B48": ["du", "ls", "find"],
    "B49": ["systemctl", "auditctl", "grep"],
    "B50": ["uname", "ls", "equery", "eselect", "readlink", "qlist"],
    # ── C 新手组 ──
    "C1": ["cat", "lsb_release", "uname", "hostnamectl"],
    "C2": ["uname", "lscpu", "arch", "getconf"],
    "C3": ["hostname", "hostnamectl", "uname", "cat"],
    "C4": ["uptime", "w", "cat"],
    "C5": ["who", "w", "loginctl"],
    "C6": ["uptime", "w", "top", "free", "vmstat", "ps"],
    "C7": ["lscpu", "nproc", "getconf"],
    "C8": ["ps", "top"],
    "C9": ["ps", "top"],
    "C10": ["free", "cat", "grep"],
    "C11": ["df", "lsblk"],
    "C12": ["du", "ncdu", "ls"],
    "C13": ["timedatectl", "date", "chronyc", "ntpq"],
    "C14": ["cat", "resolvectl", "nmcli", "grep"],
    "C15": ["ip", "ifconfig"],
    "C16": ["ip", "route", "netstat"],
    "C17": ["ip", "ifconfig"],
    "C18": ["systemctl", "nft", "iptables", "ufw", "firewall-cmd", "journalctl"],
    "C19": ["equery", "qlist", "eix"],
    "C20": ["grep", "tail", "cat", "ls", "stat"],
    "C21": ["ss", "netstat", "grep", "cat"],
    "C22": ["grep", "cat", "sshd"],
    "C23": ["systemctl", "ps"],
    "C24": ["systemctl"],
    "C25": ["crontab", "systemctl", "ls", "cat", "grep"],
    "C26": ["journalctl", "du", "df", "ls"],
    "C27": ["lsblk", "findmnt", "df", "cat"],
    "C28": ["free", "cat", "grep"],
    "C29": ["ps"],
    "C30": ["uname", "ls", "equery", "eselect", "readlink", "qlist"],
}

_QRE = re.compile(r"^\s*(\d+)[.、)]\s*(.+?)\s*$")
_GROUP_DEFAULT_NAMES = ["进阶组", "标准组", "新手组"]


def load_questions(path: Path) -> list[tuple[str, str, int, str]]:
    """解析题库：编号重启即新组；组名取最近的散文行（如 C 组标题），否则默认名。"""
    letters = "ABCDE"
    groups: list[dict] = []
    header = ""
    for raw in path.read_text(encoding="utf-8").splitlines():
        m = _QRE.match(raw)
        if m is None:
            if raw.strip():
                header = raw.strip()
            continue
        num = int(m.group(1))
        text = m.group(2).replace("`", "").strip()
        if not text or num < 1:
            continue
        if num == 1 and groups and groups[-1]["items"]:
            groups.append({"letter": letters[len(groups)], "name": "", "items": []})
        if not groups:
            groups.append({"letter": letters[0], "name": "", "items": []})
        if not groups[-1]["name"]:
            idx = len(groups) - 1
            short = header.removeprefix("以下是").rstrip("：: ")
            name = short if 0 < len(short) <= 16 else ""
            groups[-1]["name"] = name or (_GROUP_DEFAULT_NAMES[idx]
                                          if idx < len(_GROUP_DEFAULT_NAMES) else f"组{letters[idx]}")
        header = ""
        groups[-1]["items"].append((num, text))
    cases = []
    for g in groups:
        for num, q in g["items"]:
            cases.append((f"{g['letter']}{num}", g["letter"], g["name"], q))
    return cases


def expand_nums(spec: str, valid: set[str]) -> set[str]:
    out: set[str] = set()
    for tok in spec.split(","):
        tok = tok.strip().upper()
        if not tok:
            continue
        m = re.fullmatch(r"([A-Z])(\d+)-([A-Z])(\d+)", tok)
        if m and m.group(1) == m.group(3):
            out.update(f"{m.group(1)}{n}" for n in range(int(m.group(2)), int(m.group(4)) + 1))
        elif tok in valid:
            out.add(tok)
    return out


def _bins_from_exec(exec_results) -> list[str]:
    bins: list[str] = []
    for r in exec_results:
        bare = re.sub(r"'[^']*'|\"[^\"]*\"", "''", r.cmd)  # 剥离引号内容，防引号内 | 干扰切分
        for seg in bare.split("|"):
            parts = seg.split()
            if parts and re.fullmatch(r"[\w.]+=\S*", parts[0]):  # 环境变量前缀，取实际命令
                parts = parts[1:]
            if parts:
                b = os.path.basename(parts[0])
                if b not in bins:
                    bins.append(b)
    return bins


def run_case(agent: Agent, qid: str, letter: str, gname: str, q: str) -> dict:
    t0 = time.time()
    try:
        cr = agent.chat(q)
        dur = time.time() - t0
        paths = [(p.path, p.conformity, p.leaf) for p in agent.last.u.paths]
        bins = _bins_from_exec(agent.last.exec)
        cmds = [{"cmd": r.cmd, "status": r.status, "exit": r.exit_code,
                 "out": (r.output or "")[:4096]} for r in agent.last.exec]  # 全量复盘（1123：120 字符截断致 B17/B27 需人工复测）
        blocked = agent.last.plan.blocked if agent.last.plan else []
        expected = EXPECTED.get(qid.split("#")[0], [])
        tool_hit = any(b in expected for b in bins) if expected else None
        domain = agent.last.u.domain
        conformity = cr.conformity
        reply = cr.reply
        cap_notes = cr.capability_notes
    except Exception as e:  # 单题失败不中断长跑
        return {"id": qid, "group": letter, "gname": gname, "q": q,
                "error": f"{type(e).__name__}: {e}", "dur": round(time.time() - t0, 1)}
    n_zero = sum(1 for c in cmds if c["exit"] == 0)
    return {"id": qid, "group": letter, "gname": gname, "q": q,
            "expected": expected, "tool_hit": tool_hit, "bins": bins,
            "paths": [p[0] for p in paths],
            "path_confs": [p[1] for p in paths],
            "leaf": any(p[2] for p in paths), "domain": domain,
            "conformity": conformity, "dur": round(dur, 1),
            "cmds": cmds, "n_zero": n_zero, "blocked": blocked,
            "reply": reply, "cap_notes": cap_notes}


def print_case(rec: dict, full: bool) -> None:
    if "error" in rec:
        print(f"\n{'─' * 80}")
        print(f"[{rec['id']}] ✗ 异常  {rec['error']}")
        return
    mark = "✓" if rec["tool_hit"] else ("△" if rec["tool_hit"] is None else "✗")
    tool_desc = "未标金标" if rec["tool_hit"] is None else (
        "✓" + next((b for b in rec["bins"] if b in rec["expected"]), "")
        if rec["tool_hit"] else "✗ " + "/".join(rec["bins"][:4]))
    print(f"\n{'─' * 80}")
    print(f"[{rec['id']}] {mark} {rec['q']}  [{rec['dur']:.0f}s 符合度{rec['conformity']}"
          f"  tool{tool_desc}  {len(rec['cmds'])}c/{rec['n_zero']}z]")
    print(f"  路径: {' | '.join(f'{p}({c}%)' for p, c in zip(rec['paths'], rec['path_confs']))}"
          f"  domain={rec['domain']}")
    for c in rec["cmds"]:
        print(f"  [{c['status']}] exit={c['exit']} {c['cmd']}")
        if c["out"]:
            print(f"         → {c['out'][:76]}")
    for bc, reason in rec["blocked"]:
        print(f"  [拦截] {bc}  ({reason[:40]})")
    print(f"  ── 回复 ──")
    print(rec["reply"] if full else (rec["reply"][:400] + ("…" if len(rec["reply"]) > 400 else "")))


def summarize(records: list[dict], label: str) -> None:
    print("═" * 100)
    print(label)
    by_group: dict[str, list[dict]] = {}
    for r in records:
        by_group.setdefault(r["group"], []).append(r)
    tot_n = tot_hit = tot_scored = tot_cmds = tot_zero = 0
    conf_sum = conf_n = 0
    for letter in sorted(by_group):
        rs = [r for r in by_group[letter] if "error" not in r]
        errs = len(by_group[letter]) - len(rs)
        scored = [r for r in rs if r["tool_hit"] is not None]
        hit = sum(1 for r in scored if r["tool_hit"])
        ncmd = sum(len(r["cmds"]) for r in rs)
        nzero = sum(r["n_zero"] for r in rs)
        conf = [r["conformity"] for r in rs if isinstance(r.get("conformity"), (int, float))]
        gname = by_group[letter][0]["gname"]
        line = f"  组{letter} {gname}: n={len(by_group[letter])}"
        if errs:
            line += f"(异常{errs})"
        if scored:
            line += f"  tool命中 {hit}/{len(scored)} ({hit / len(scored) * 100:.0f}%)"
        print(line)
        if conf:
            print(f"    符合度均值 {sum(conf) / len(conf):.0f}  命令 {ncmd} 条 exit0 {nzero}/{ncmd}")
        tot_n += len(by_group[letter])
        tot_hit += hit
        tot_scored += len(scored)
        tot_cmds += ncmd
        tot_zero += nzero
        conf_sum += sum(conf)
        conf_n += len(conf)
    tail = (f"tool命中 {tot_hit}/{tot_scored} ({tot_hit / tot_scored * 100:.0f}%)  "
            if tot_scored else "")
    print(f"  总计: n={tot_n}  {tail}"
          f"符合度均值 {conf_sum / conf_n:.0f}  exit0 {tot_zero}/{tot_cmds}"
          + (f" ({tot_zero / tot_cmds * 100:.0f}%)" if tot_cmds else ""))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--group", default="ABC", help="组选择，如 A / BC / ABC")
    ap.add_argument("--nums", default="", help="题号选择，如 A1,B3-B5（覆盖 --group）")
    ap.add_argument("--filter", default="", help="按题面子串过滤")
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 问（0=全部）")
    ap.add_argument("--repeat", type=int, default=1, help="每题重复次数（>1 时 id 加 #k 后缀，判稳态）")
    ap.add_argument("--out", default="", help="JSONL 输出路径")
    ap.add_argument("--resume", action="store_true", help=f"配合 --out：跳过已测 id 并合并汇总")
    ap.add_argument("--full", action="store_true", help="完整打印回复（默认截断 400 字）")
    args = ap.parse_args()

    if not QUESTIONS_FILE.exists():
        print(f"题库不存在: {QUESTIONS_FILE}")
        return 1
    cases = load_questions(QUESTIONS_FILE)
    valid_ids = {c[0] for c in cases}

    if args.nums:
        picked = expand_nums(args.nums, valid_ids)
        cases = [c for c in cases if c[0] in picked]
    else:
        cases = [c for c in cases if c[1] in args.group.upper()]
    if args.filter:
        cases = [c for c in cases if args.filter in c[2] or args.filter in c[3]]
    if args.limit:
        cases = cases[:args.limit]
    if not cases:
        print("样本 0（选择条件无命中）")
        return 0

    out_f = None
    prior: list[dict] = []
    if args.out:
        out_path = Path(args.out)
        if out_path.exists() and args.resume:
            with open(out_path, encoding="utf-8") as f:
                for ln in f:
                    try:
                        prior.append(json.loads(ln))
                    except json.JSONDecodeError:
                        continue
            done = {r.get("id") for r in prior}
            skipped = [c for c in cases if c[0] in done]
            cases = [c for c in cases if c[0] not in done]
            if skipped:
                print(f"[resume] 载入历史 {len(prior)} 条，跳过已测 {len(skipped)} 问")
            if not cases:
                summarize(prior, "全部已测（--resume 无新题）")
                return 0
            out_f = open(out_path, "a", encoding="utf-8")
        elif out_path.exists():
            print(f"输出文件已存在: {out_path}（加 --resume 续跑，或换路径/删除）")
            return 1
        else:
            out_f = open(out_path, "w", encoding="utf-8")

    index = TreeIndex()
    agent = Agent(index=index)
    if args.repeat > 1:
        cases = [(f"{c[0]}#{k}", *c[1:]) for c in cases for k in range(1, args.repeat + 1)]
    records: list[dict] = []
    t_start = time.time()
    try:
        for i, (qid, letter, gname, q) in enumerate(cases, 1):
            rec = run_case(agent, qid, letter, gname, q)
            records.append(rec)
            print(f"[{i}/{len(cases)}]", end="")
            print_case(rec, args.full)
            if out_f:
                out_f.write(json.dumps(rec, ensure_ascii=False,
                                       separators=(", ", ": ")) + "\n")
                out_f.flush()
    except KeyboardInterrupt:
        print("\n[中断] 已完成部分如下")
    finally:
        if out_f:
            out_f.close()

    summarize(prior + records, f"评测汇总（新测 {len(records)} 问，历史 {len(prior)} 问，"
                               f"耗时 {time.time() - t_start:.0f}s）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
