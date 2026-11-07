import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mysysinfo.treeindex import TreeIndex
from mysysinfo.understanding import understand

CASES = [
    ("q", "现在用的内核配置是什么样的？", ["OS-基础信息/内核/内核配置"], "in", None),
    ("q", "grub 引导器配置在哪里看？", ["OS-基础信息/引导器/grub", "bootup-系统启动/02-bootloader阶段"], "in", None),
    ("q", "开机后图形登录是怎么配置的？", ["bootup-系统启动/06-login阶段/图形登录"], "in", None),
    ("q", "系统启动时内核怎么管理内存？", ["bootup-系统启动/03-内核阶段/内存管理"], "in", False),
    ("q", "cpu 是什么型号？", ["floor-底层不变/硬件/cpu"], "in", True),
    ("q", "这台机器内存条是什么规格？", ["floor-底层不变/硬件/存储/内存"], "in", True),
    ("q", "磁盘空间还剩多少？", ["health-系统健康/磁盘空间"], "in", True),
    ("q", "现在系统资源占用高不高？", ["health-系统健康/资源占用"], "in", True),
    ("q", "网络不通该怎么排查？", ["net-网络/通达检查"], "in", None),
    ("q", "无线网卡怎么配置？", ["net-网络/基础配置/无线"], "in", None),
    ("q", "sudo 的权限模型是怎样的？", ["pam-授权管理/权限模型/sudo"], "in", False),
    ("q", "PAM 的四类阶段指什么？", ["pam-授权管理/PAM/四类阶段"], "in", False),
    ("q", "系统里装了哪些软件包？", ["pkg-软件信息/已装清单"], "in", True),
    ("q", "怎么搜索软件包？", ["pkg-软件信息/检索"], "in", False),
    ("q", "防火墙现在开了哪些规则？", ["safe-安全/防火墙"], "in", True),
    ("q", "怎么检查有没有 rootkit？", ["safe-安全/防rootkit"], "in", None),
    ("q", "今天天气怎么样？", [], "out", None),
    ("q", "帮我写一首关于秋天的诗", [], "out", None),
    # v1.1（D4' 验收）：运行态实体类提问 + 内核有多大回归
    ("q", "现在跑了哪些服务？", ["OS-基础信息/init系统/基础服务"], "in", True),
    ("q", "哪些进程在跑？", ["health-系统健康/资源占用"], "in", True),
    ("q", "哪些用户登录着？", ["bootup-系统启动/06-login阶段/会话管理"], "in", True),
    ("q", "现在开了哪些会话？", ["bootup-系统启动/06-login阶段/会话管理"], "in", True),
    ("q", "本机监听了哪些端口？", ["net-网络/端口与负载"], "in", True),
    ("q", "安装的内核有多大？", ["pkg-软件信息/大小与归属"], "in", True),
    ("q", "系统日志有什么报错？", ["health-系统健康/日志与报错"], "in", True),
    ("q", "有哪些服务启动失败了？", ["health-系统健康"], "in", True),
    ("q", "磁盘空间被什么占用了？", ["health-系统健康/磁盘空间"], "in", True),
]


def score_one(got: str, expect: str) -> float:
    if got == expect:
        return 1.0
    if got.startswith(expect + "/"):
        return 1.0
    if expect.startswith(got + "/"):
        return 0.5
    return 0.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--filter", default="", help="substring filter on question")
    args = ap.parse_args()

    index = TreeIndex()
    cases = CASES
    if args.filter:
        cases = [c for c in cases if args.filter in c[1]]
    if args.limit:
        cases = cases[: args.limit]

    kw = {}
    if args.model:
        import mysysinfo.config as cfg

        cfg.MODEL = args.model

    path_total = domain_total = leaf_total = 0.0
    leaf_n = 0
    n = 0
    print(f"{'问题':<28} 期望路径 → 实得路径  域  路径分 域分  耗时")
    for kind, q, expects, want_domain, want_leaf in cases:
        t0 = time.time()
        out = understand(q, index, **kw)
        dt = time.time() - t0
        n += 1
        domain_ok = out.domain == want_domain
        domain_total += 1.0 if domain_ok else 0.0
        if want_leaf is not None and out.paths:
            top = out.paths[0]
            leaf_total += 1.0 if top.leaf == want_leaf else 0.0
            leaf_n += 1
        if not expects:
            path_score = 1.0 if out.domain == "out" else 0.0
            got_s = "-"
        else:
            path_score = max((score_one(p.path, e) for p in out.paths for e in expects), default=0.0)
            got_s = "、".join(f"{p.path}({p.conformity},{'叶' if p.leaf else '粗'})" for p in out.paths) or "-"
        path_total += path_score
        mark = "✓" if path_score >= 0.99 else ("△" if path_score > 0 else "✗")
        print(f"{mark} {q:<26} {'/'.join(expects[0].split('/')[1:]) if expects else '(域外)'} → {got_s}  {out.domain}  {path_score:.1f}  {domain_ok}  {dt:.1f}s", flush=True)
    print("-" * 100)
    print(
        f"样本 {n}  路径命中 {path_total:.1f}/{n} ({path_total / n * 100:.0f}%)  "
        f"域判定 {domain_total:.0f}/{n} ({domain_total / n * 100:.0f}%)  "
        + (f" leaf判定 {leaf_total:.0f}/{leaf_n} ({leaf_total / leaf_n * 100:.0f}%)" if leaf_n else "")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
