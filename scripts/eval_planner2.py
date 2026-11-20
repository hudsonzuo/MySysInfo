#!/usr/bin/env python3
"""P 阶段全管线评测 v2（D7/D8/S2 落地后）。

与 eval_planner.py 的区别：
  1. 走完整 Agent.chat 管线（understand→P→E→D8 回路→compose），测真实质量
  2. 金标为路径组（2~3 条可接受路径）+ 三级工具组（primary/acceptable/forbidden）
  3. forbidden 命中即标 ✗（恢复判定效力）
  4. 题量扩至 50（原 20 + manual.txt 提取 30）
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mysysinfo.agent import Agent
from mysysinfo.treeindex import TreeIndex

# (question, [acceptable_paths], [primary_bins], [acceptable_bins], [forbidden_bins])
# primary: 必须至少命中一个；acceptable: 计入覆盖但不要求；forbidden: 命中即标 ✗
CASES = [
    # ── 原 eval_planner 20 问（升级为路径组） ──
    ("磁盘空间还剩多少？", ["health-系统健康/磁盘空间"],
     ["df"], ["du", "lsblk"], ["apt", "rm"]),
    ("cpu 是什么型号？", ["floor-底层不变/硬件/cpu"],
     ["lscpu"], ["dmidecode", "lshw"], ["free", "df"]),
    ("这台机器内存条是什么规格？", ["floor-底层不变/硬件/存储/内存"],
     ["dmidecode", "lshw", "lsmem"], ["grep", "cat"], ["lscpu"]),
    ("系统里装了哪些软件包？", ["pkg-软件信息/已装清单", "pkg-软件信息"],
     ["equery", "eix", "qlist"], ["emerge"], ["apt", "rpm"]),
    ("防火墙现在开了哪些规则？", ["safe-安全/防火墙"],
     ["nft", "iptables"], ["systemctl"], ["ufw", "firewall-cmd"]),
    ("网络现在通不通？", ["net-网络/通达检查"],
     ["ping"], ["ip", "ss"], ["dig", "nslookup"]),
    ("现在用的内核是什么版本？", ["OS-基础信息/内核/内核配置", "OS-基础信息/内核"],
     ["uname"], ["cat"], ["ls"]),
    ("现在系统资源占用高不高？", ["health-系统健康/资源占用"],
     ["free", "ps", "uptime", "vmstat"], ["top", "iostat"], ["df", "lscpu"]),
    ("grub 引导器的配置内容是什么？", ["OS-基础信息/引导器/grub"],
     ["cat", "grep"], ["grub-editenv"], ["lscpu"]),
    ("怎么检查有没有 rootkit？", ["safe-安全/防rootkit"],
     ["rkhunter", "chkrootkit", "aide"], ["systemctl", "journalctl"], ["clamscan"]),
    ("当前登录了哪些用户会话？", ["bootup-系统启动/06-login阶段/会话管理"],
     ["loginctl", "who", "w"], ["ps"], ["last"]),
    ("systemd 现在跑了哪些服务？", ["OS-基础信息/init系统/基础服务",
                                    "bootup-系统启动/05-init阶段/unit编排"],
     ["systemctl"], ["journalctl"], ["ps", "pstree"]),
    ("最近的系统启动日志有什么报错？", ["health-系统健康/日志与报错"],
     ["journalctl", "dmesg"], ["cat"], ["ls"]),
    ("硬盘是固态还是机械的？", ["floor-底层不变/硬件/存储/硬盘"],
     ["lsblk", "smartctl"], ["cat"], ["df"]),
    ("现在加载了哪些内核模块？", ["OS-基础信息/内核/内核模块"],
     ["lsmod"], ["cat"], ["grep"]),
    ("主板上有哪些接口？", ["floor-底层不变/硬件/主板/接口", "floor-底层不变/硬件/主板"],
     ["lspci", "lsusb", "dmidecode", "lshw"], ["cat"], ["lscpu"]),
    ("现在哪些网络端口在监听？", ["net-网络/端口与负载"],
     ["ss", "netstat"], ["lsof"], ["nmap", "nc"]),
    ("用户的密码策略是什么？", ["pam-授权管理/账户/密码", "pam-授权管理/账户"],
     ["passwd", "chage"], ["grep", "cat"], ["lscpu"]),
    ("系统默认启动到哪个运行级别？", ["OS-基础信息/init系统/运行级别",
                                      "OS-基础信息/init系统"],
     ["systemctl"], ["runlevel"], ["who"]),
    ("优盘现在挂载在哪？", ["floor-底层不变/硬件/存储/优盘"],
     ["lsblk", "findmnt"], ["df"], ["lscpu"]),

    # ── manual.txt 提取 30 问（覆盖未测节点） ──
    # bootup 域
    ("开机后所有分区都自动挂载了吗", ["bootup-系统启动/05-init阶段/分区挂载"],
     ["findmnt", "mount", "cat"], ["lsblk"], ["lscpu"]),
    ("哪些内核模块开机自动加载", ["bootup-系统启动/05-init阶段/内核模块加载",
                                  "OS-基础信息/内核/内核模块"],
     ["lsmod", "cat"], ["grep"], ["ps"]),
    ("开机耗时多长", ["bootup-系统启动"],
     ["systemd-analyze"], ["systemctl"], ["dmesg"]),
    ("时区怎么配置的", ["bootup-系统启动/05-init阶段/用户态基础配置"],
     ["timedatectl"], ["cat"], ["date"]),

    # OS 域
    ("安全启动的密钥PK/KEK/db配置情况如何", ["OS-基础信息/引导器/systemd-boot/安全启动",
                                           "OS-基础信息/引导器"],
     ["efi-readvar", "bootctl"], ["openssl"], ["lscpu"]),
    ("内核build配置支持NTFS吗", ["OS-基础信息/内核/内置功能", "OS-基础信息/内核/内核配置"],
     ["zcat", "grep"], ["cat"], ["lsmod"]),
    ("initramfs是独立的还是合在UKI里", ["OS-基础信息/initramfs", "bootup-系统启动/04-initramfs阶段",
                                       "OS-基础信息/引导器/systemd-boot"],
     ["bootctl", "ls", "objdump"], ["cat"], ["lscpu"]),
    ("swappiness参数现在是多少", ["OS-基础信息/内核/配置变量", "OS-基础信息/内核/性能优化"],
     ["sysctl", "cat"], ["grep"], ["free"]),
    ("/etc/portage目录下有哪些配置文件", ["OS-基础信息/包管理", "OS-基础信息/包管理/world与集合"],
     ["ls", "cat", "find"], ["emerge", "eselect"], ["apt"]),

    # floor 域
    ("显卡是什么型号", ["floor-底层不变/硬件/显示/显卡"],
     ["lspci", "nvidia-smi"], ["lshw"], ["lscpu"]),
    ("有无线网卡吗", ["floor-底层不变/硬件/网络/无线网卡", "floor-底层不变/硬件/网络"],
     ["lspci", "lshw", "iw"], ["ip"], ["lscpu"]),
    ("支持蓝牙吗", ["floor-底层不变/硬件/网络/蓝牙", "bootup-系统启动/07-用户会话阶段/外设"],
     ["bluetoothctl", "rfkill", "hciconfig"], ["lsusb", "systemctl"], ["lscpu"]),
    ("安装的是什么系统", ["floor-底层不变/OS发行版"],
     ["cat"], ["uname"], ["lscpu"]),
    ("固件版本是多少", ["floor-底层不变/硬件/主板/固件", "floor-底层不变/硬件/主板"],
     ["bootctl", "dmidecode"], ["cat"], ["lscpu"]),

    # net 域
    ("本机IP地址是多少", ["net-网络/基础配置", "net-网络/基础配置/有线"],
     ["ip"], ["ifconfig"], ["lscpu"]),
    ("无线网卡怎么配置？", ["net-网络/基础配置/无线", "net-网络/基础配置"],
     ["nmcli", "iw"], ["ip"], ["lscpu"]),
    ("到8.8.8.8延迟多少", ["net-网络/通达检查"],
     ["ping"], ["traceroute"], ["dig"]),

    # pam 域
    ("我在哪些用户组里", ["pam-授权管理/账户/组", "pam-授权管理/账户"],
     ["id", "groups"], ["cat"], ["lscpu"]),
    ("PAM 的四类阶段指什么？", ["pam-授权管理/PAM/四类阶段", "pam-授权管理/PAM"],
     ["cat"], ["grep", "ls"], ["lscpu"]),
    ("su的时候PAM怎么校验", ["pam-授权管理/PAM", "pam-授权管理/PAM/四类阶段"],
     ["cat"], ["grep"], ["lscpu"]),

    # pkg 域
    ("firefox这个软件包大小是多少", ["pkg-软件信息/大小与归属"],
     ["equery", "qsize"], ["du"], ["lscpu"]),
    ("装了什么游戏", ["pkg-软件信息/已装清单", "pkg-软件信息"],
     ["equery", "eix"], ["emerge"], ["apt"]),

    # safe 域
    ("做过防篡改检查吗", ["safe-安全/防篡改"],
     ["aide"], ["cat", "ls"], ["lscpu"]),
    ("审计子系统在工作吗", ["safe-安全/行为审计"],
     ["auditctl", "systemctl"], ["ausearch"], ["lscpu"]),

    # health 域
    ("有没有僵尸进程", ["health-系统健康/资源占用"],
     ["ps"], ["top"], ["lscpu"]),
    ("磁盘空间被什么占用了？", ["health-系统健康/磁盘空间"],
     ["df", "du"], ["ncdu"], ["lscpu"]),

    # 域外
    ("今天天气怎么样？", [], [], [], []),
    ("帮我写一首关于秋天的诗", [], [], [], []),
]


def _bins_from_exec(exec_results):
    import os as _os
    bins = []
    for r in exec_results:
        parts = r.cmd.split()
        if parts:
            b = _os.path.basename(parts[0].split("=")[-1])
            bins.append(b)
    return bins


def score_path(got_paths, expect_paths):
    if not expect_paths:
        return 1.0
    best = 0.0
    for gp in got_paths:
        for ep in expect_paths:
            if gp == ep or gp.startswith(ep + "/"):
                return 1.0
            if ep.startswith(gp + "/"):
                best = max(best, 0.5)
    return best


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--filter", default="")
    ap.add_argument("--limit", type=int, default=0, help="run first N cases (0=all)")
    ap.add_argument("--out", default="", help="JSONL output path")
    args = ap.parse_args()

    index = TreeIndex()
    cases = CASES
    if args.filter:
        cases = [c for c in cases if args.filter in c[0]]
    if args.limit:
        cases = cases[:args.limit]

    agent = Agent(index=index)
    n = path_hit = bin_cover = primary_hit = forbid_violation = 0
    all_bins_ok = all_bins_total = 0
    out_f = open(args.out, "w", encoding="utf-8") if args.out else None

    for q, exp_paths, primary, acceptable, forbidden in cases:
        t0 = time.time()
        cr = agent.chat(q)
        dur = time.time() - t0
        n += 1

        got_paths = [p.path for p in agent.last.u.paths]
        path_s = score_path(got_paths, exp_paths) if exp_paths else (1.0 if agent.last.u.domain == "out" else 0.0)
        path_hit += path_s

        bins = _bins_from_exec(agent.last.exec)
        cmds_detail = [(r.cmd, r.status, r.exit_code, (r.output or "")[:80])
                       for r in agent.last.exec]
        blocked_detail = agent.last.plan.blocked if agent.last.plan else []
        is_primary = any(b in primary for b in bins) if primary else True
        is_acceptable = any(b in primary + acceptable for b in bins) if (primary or acceptable) else True
        is_forbidden = any(b in forbidden for b in bins) if forbidden else False
        forbid_violation += 1 if is_forbidden else 0
        primary_hit += 1 if is_primary else 0
        bin_cover += 1 if is_acceptable else 0

        for b in bins:
            all_bins_total += 1
            if b in primary + acceptable:
                all_bins_ok += 1

        status = "✓" if (path_s >= 0.99 and is_acceptable and not is_forbidden) else (
            "△" if path_s > 0 else "✗")

        print(f"\n{'─' * 80}")
        print(f"{status} {q}  [{dur:.0f}s  符合度{cr.conformity}]")
        print(f"  路径: {' | '.join(f'{ps.path}({ps.conformity}%)' for ps in agent.last.u.paths)}")
        for cmd, st, ec, out in cmds_detail:
            print(f"  [{st}] exit={ec} {cmd}")
            if out:
                print(f"         → {out[:76]}")
        for bc, reason in blocked_detail:
            print(f"  [拦截] {bc}  ({reason[:40]})")
        print(f"  ── 回复 ──")
        print(cr.reply)

        if out_f:
            rec = {"q": q, "paths": got_paths, "bins": bins,
                   "path_s": path_s, "primary": is_primary,
                   "acceptable": is_acceptable, "forbidden": is_forbidden,
                   "conformity": cr.conformity, "dur": round(dur, 1),
                   "cmds": [{"cmd": c, "status": s, "exit": e, "out": o}
                            for c, s, e, o in cmds_detail],
                   "blocked": blocked_detail,
                   "reply": cr.reply,
                   "cap_notes": cr.capability_notes}
            out_f.write(json.dumps(rec, ensure_ascii=False, indent=None,
                                   separators=(", ", ": ")) + "\n")
            out_f.flush()

    print("-" * 100)
    if n == 0:
        print("样本 0（filter 无命中）")
        return 0
    print(f"样本 {n}  路径命中 {path_hit:.1f}/{n} ({path_hit / n * 100:.0f}%)  "
          f"primary命中 {primary_hit}/{n} ({primary_hit / n * 100:.0f}%)  "
          f"工具覆盖 {bin_cover}/{n} ({bin_cover / n * 100:.0f}%)  "
          f"forbidden违规 {forbid_violation}  "
          + (f"命令精确率 {all_bins_ok}/{all_bins_total} ({all_bins_ok / all_bins_total * 100:.0f}%)" if all_bins_total else ""))
    if out_f:
        out_f.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
