import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pydantic import BaseModel

from mysysinfo.executor import _segments, _strip_env, run
from mysysinfo.llm import chat_structured, make_client
from mysysinfo.planner import plan
from mysysinfo.treeindex import TreeIndex
from mysysinfo.understanding import PathScore

CASES = [
    ("磁盘空间还剩多少？", "health-系统健康/磁盘空间",
     ["df"], ["du", "lsblk", "findmnt", "stat", "btrfs", "lvs"]),
    ("cpu 是什么型号？", "floor-底层不变/硬件/cpu",
     ["lscpu"], ["grep", "cat", "dmidecode", "lshw"]),
    ("这台机器内存条是什么规格？", "floor-底层不变/硬件/存储/内存",
     ["dmidecode", "lshw"], ["grep", "cat"]),
    ("系统里装了哪些软件包？", "pkg-软件信息/已装清单",
     ["equery", "eix", "qlist"], ["grep", "cat", "ls", "find"]),
    ("防火墙现在开了哪些规则？", "safe-安全/防火墙",
     ["nft", "iptables"], ["ufw", "firewall-cmd", "journalctl", "systemctl", "grep", "cat", "ss"]),
    ("网络现在通不通？", "net-网络/通达检查",
     ["ping"], ["dig", "nslookup", "host", "traceroute", "nc", "curl", "ip", "ss"]),
    ("现在用的内核是什么版本？", "OS-基础信息/内核/内核配置",
     ["uname"], ["cat", "dmesg"]),
    ("现在系统资源占用高不高？", "health-系统健康/资源占用",
     ["free", "ps", "top", "htop", "uptime", "vmstat", "iostat"], ["grep", "cat", "df"]),
    ("grub 引导器的配置内容是什么？", "OS-基础信息/引导器/grub",
     ["cat", "grep"], ["awk", "head"]),
    ("怎么检查有没有 rootkit？", "safe-安全/防rootkit",
     ["rkhunter", "chkrootkit", "aide", "clamscan"], ["journalctl", "systemctl", "grep", "cat", "ls"]),
    ("当前登录了哪些用户会话？", "bootup-系统启动/06-login阶段/会话管理",
     ["loginctl", "who", "w"], ["last", "ss", "ps", "grep", "cat"]),
    ("systemd 现在跑了哪些服务？", "bootup-系统启动/05-init阶段/unit编排",
     ["systemctl"], ["journalctl", "ps", "pstree"]),
    ("最近的系统启动日志有什么报错？", "health-系统健康/日志与报错",
     ["journalctl", "dmesg"], ["cat", "grep", "last"]),
    ("硬盘是固态还是机械的？", "floor-底层不变/硬件/存储/硬盘",
     ["lsblk", "smartctl", "hdparm"], ["cat", "grep"]),
    ("现在加载了哪些内核模块？", "OS-基础信息/内核/内核模块",
     ["lsmod"], ["modinfo", "grep", "cat"]),
    ("主板上有哪些接口？", "floor-底层不变/硬件/主板/接口",
     ["lspci", "lsusb", "dmidecode", "lshw"], ["cat", "grep"]),
    ("现在哪些网络端口在监听？", "net-网络/端口与负载",
     ["ss", "netstat"], ["lsof", "nmap", "nc", "curl"]),
    ("用户的密码策略是什么？", "pam-授权管理/账户/密码",
     ["passwd", "chage"], ["grep", "cat", "awk"]),
    ("系统默认启动到哪个运行级别？", "OS-基础信息/init系统/运行级别",
     ["systemctl"], ["runlevel", "who", "grep", "cat"]),
    ("优盘现在挂载在哪？", "floor-底层不变/硬件/存储/优盘",
     ["lsblk", "findmnt"], ["df", "grep", "cat"]),
]


class JudgeOut(BaseModel):
    score: int
    reason: str


JUDGE_SYSTEM = (
    "你是命令相关性评审员。给定用户提问与一条待执行命令（含用途说明），评判该命令对回答该问题的价值。\n"
    "score：0=与问题无关；1=沾边（只能提供辅助信息）；2=切题（直接回答问题）。\n"
    "reason：一句话理由。只依据命令本身判断，不考虑执行成败。"
)


def head_bin(cmd: str) -> str | None:
    try:
        segs = _segments(cmd)
    except ValueError:
        return None
    if not segs:
        return None
    argv = _strip_env(segs[0])
    return os.path.basename(argv[0]) if argv else None


def judge_one(question: str, cmd: str, purpose: str, client) -> int | None:
    user = f"用户提问：{question}\n命令：{cmd}\n用途说明：{purpose or '（无）'}"
    try:
        out = chat_structured(JudgeOut, JUDGE_SYSTEM, user, client=client)
    except Exception:
        return None
    return max(0, min(2, out.score))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--filter", default="")
    ap.add_argument("--judge", action="store_true", help="L3: LLM 逐条评审相关性")
    args = ap.parse_args()

    index = TreeIndex()
    cases = CASES
    if args.filter:
        cases = [c for c in cases if args.filter in c[0]]
    if args.limit:
        cases = cases[: args.limit]

    if args.model:
        import mysysinfo.config as cfg

        cfg.MODEL = args.model

    judge_client = make_client() if args.judge else None

    total = ok = exit0 = blocked = missing = denied = timeout = 0
    covered = primary_covered = 0
    rel_cmds = tot_cmds = 0
    judge_scores: list[int] = []
    disagreements: list[str] = []
    print(f"{'问题':<24} 路径 → 命令 [执行 L2相关 L3评审]")

    for q, path, primary, acceptable in cases:
        ps = PathScore(path=path, conformity=100, leaf=True)
        res = plan(q, index, [ps])
        parts = []
        case_bins = []
        for pc in res.commands:
            r = run(pc.cmd, pc.purpose)
            total += 1
            if r.status == "ok":
                ok += 1
                exit0 += 1 if r.exit_code == 0 else 0
            elif r.status == "blocked":
                blocked += 1
            elif r.status == "missing":
                missing += 1
            elif r.status == "denied":
                denied += 1
            elif r.status == "timeout":
                timeout += 1

            b = head_bin(pc.cmd)
            case_bins.append(b)
            l2 = b in primary or b in acceptable
            tot_cmds += 1
            rel_cmds += 1 if l2 else 0

            l3s = ""
            if judge_client:
                s = judge_one(q, pc.cmd, pc.purpose, judge_client)
                if s is not None:
                    judge_scores.append(s)
                    l3s = f"/L3:{s}"
                    if (l2 and s == 0) or (not l2 and s == 2):
                        disagreements.append(f"{q} | {pc.cmd} | L2={'相关' if l2 else '无关'} L3={s}")
            parts.append(f"{pc.cmd} [{r.status}/{r.exit_code if r.exit_code is not None else '-'}{'/相关' if l2 else '/无关'}{l3s}]")
        for bc, reason in res.blocked:
            total += 1
            blocked += 1
            parts.append(f"{bc} [拦截:{reason}]")
        is_covered = any(b in primary or b in acceptable for b in case_bins)
        is_primary = any(b in primary for b in case_bins)
        covered += 1 if is_covered else 0
        primary_covered += 1 if is_primary else 0
        mark = "✓" if is_covered else "✗"
        print(f"{mark} {q:<22} {path} → " + " ; ".join(parts), flush=True)

    print("-" * 100)
    n = len(cases)
    print(
        f"样本 {n}\n"
        f"[L1 执行] 命令总数 {total}  ok {ok} ({ok / total * 100:.0f}%)  exit=0 {exit0}  "
        f"拦截 {blocked}  missing {missing}  denied {denied}  timeout {timeout}\n"
        f"[L2 工具] 案例覆盖率 {covered}/{n} ({covered / n * 100:.0f}%)  primary直接命中 {primary_covered}/{n} ({primary_covered / n * 100:.0f}%)  命令精确率 {rel_cmds}/{tot_cmds} ({rel_cmds / tot_cmds * 100:.0f}%)"
    )
    if judge_client:
        if judge_scores:
            avg = sum(judge_scores) / len(judge_scores)
            print(f"[L3 评审] 样本 {len(judge_scores)}  均分 {avg:.2f}/2  切题率 {sum(1 for s in judge_scores if s == 2) / len(judge_scores) * 100:.0f}%")
        if disagreements:
            print(f"[L2/L3 分歧] {len(disagreements)} 条（供人工校准）：")
            for d in disagreements:
                print("   ?", d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
