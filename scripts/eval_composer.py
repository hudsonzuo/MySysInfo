import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mysysinfo.agent import Agent
from mysysinfo.treeindex import TreeIndex

CASES = [
    ("磁盘空间还剩多少？", "tool"),
    ("cpu 是什么型号？", "tool"),
    ("现在哪些网络端口在监听？", "tool"),
    ("系统默认启动到哪个运行级别？", "tool"),
    ("当前登录了哪些用户会话？", "tool"),
    ("这台机器内存条是什么规格？", "tool"),
    ("PAM 的四类阶段指什么？", "know"),
    ("网络排查有哪些方面？", "know"),
    ("今天天气怎么样？", "out"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=None)
    ap.add_argument("--full", action="store_true", help="打印完整四段式回复")
    args = ap.parse_args()

    if args.model:
        import mysysinfo.config as cfg

        cfg.MODEL = args.model

    ag = Agent(index=TreeIndex())
    fmt_ok = 0
    devs: list[float] = []
    conforms: list[int] = []
    n = 0
    for q, kind in CASES:
        n += 1
        cr = ag.chat(q)
        marks = ("【问题】", "【分析与工具调用】", "【回答】", "【符合度】")
        ok_fmt = all(m in cr.reply for m in marks)
        fmt_ok += 1 if ok_fmt else 0
        conforms.append(cr.conformity)
        line = f"{'✓' if ok_fmt else '✗'} [{kind:4}] 符合度{cr.conformity:>3}%  路径{cr.path_score} 工具{cr.tool_score} 自评{cr.self_score}  {'工具模式' if cr.tool_mode else '知识模式'}{'  [降级]' if cr.degraded else ''}  {q}"
        print(line, flush=True)
        if cr.tool_mode:
            execd = getattr(cr, "capability_notes", [])
            devs_note = ""
            print(f"    能力拓展：{execd if execd else '无'}", flush=True)
        if args.full:
            print("-" * 60)
            print(cr.reply)
            print("-" * 60, flush=True)
        else:
            answer_head = cr.answer.replace("\n", " ")[:80]
            print(f"    回答摘要：{answer_head}", flush=True)
    print("=" * 100)
    print(
        f"样本 {n}  四段式格式 {fmt_ok}/{n}  平均符合度 {sum(conforms) / n:.0f}%  "
        f"工具模式均分 {sum(c for c in conforms[:6]) / 6:.0f}%"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
