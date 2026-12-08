#!/usr/bin/env python3
"""P 阶段全管线评测 v4：1129 题库 + 外置 Ground Truth 金标（240 问长跑）。

与 eval_planner3.py 的区别：
  1. 题目来自 tests/questions_1129.txt：tree 八个一级节点分组、每组 30 问
     （1-10 专业向长句、11-30 门外汉短句），编号如 bootup-1 / OS-14；
  2. 金标来自 tests/questions_1129.GroudTruth（组|序号|问题|预期路径|预期工具|类型），
     不再在脚本内手工维护 EXPECTED 表——题库与金标同源演进；
  3. 评分三维 + 类型一维：
     - route：组路由命中（金标路径首节点出现在 agent 路径首节点集；
       pkg-10 跨组路由题按金标组 OS 计，考察改道能力）；
     - path：路径命中（同 v2 口径：等同或更细=1.0、更粗=0.5、未中=0）；
     - tool：工具命中（金标命令首二进制，执行命令命中任一即 True；
       命令提取覆盖管道全段，金标 which/qlist 这类斜杠复合首段全部拆开）；
     - type：知识型（工具列=-）考察「零工具调用」纪律——非叶子粗粒度问题
       按设计应 LLM-only 作答（agent纪律2例外路径）；
  4. --dry 金标自检：解析题库/金标、核对路径存在性与覆盖完整性，
     不初始化 agent、不发 LLM 请求；
  5. 保留 v3 的 --group/--nums/--filter/--limit/--repeat/--out/--resume/--full，
     新增 --type 过滤；--nums 支持 bootup:1-5 / net-21 / 3-5（作用于所选组）。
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

BASE = Path(__file__).resolve().parent.parent
QUESTIONS_FILE = BASE / "tests" / "questions_1129.txt"
GT_FILE = BASE / "tests" / "questions_1129.GroudTruth"

TYPES = ("工具型", "知识型", "混合")
_SKIP_LEAD = ("sudo", "doas")
_NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*")
_QRE = re.compile(r"^\s*(\d+)[.、)]\s*(.+?)\s*$")
_GTHEAD_RE = re.compile(r"^===\s*(.+?)\s*===$")


def _expected_bins(spec: str) -> list[str]:
    """金标工具列 → 二进制名集合。

    每个分号段取首 token（剥 sudo/doas）；`which/qlist 工具盘点` 这类
    斜杠复合首段逐段拆解，描述性中文段自然落空被丢弃；`-` 为纯知识型。
    """
    bins: list[str] = []
    for item in spec.split(";"):
        toks = item.strip().split()
        while toks and toks[0] in _SKIP_LEAD:
            toks = toks[1:]
        if not toks:
            continue
        head = toks[0].strip("`'\"")
        for part in head.split("/"):
            if _NAME_RE.fullmatch(part) and part not in bins:
                bins.append(part)
    return bins


def load_questions(path: Path) -> list[tuple[str, int, str]]:
    """题库 → [(组, 序号, 题)]；组由 `=== 组名 ===` 行切换。"""
    out: list[tuple[str, int, str]] = []
    group = ""
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = _GTHEAD_RE.fullmatch(line)
        if m:
            group = m.group(1)
            continue
        m = _QRE.match(line)
        if m and group:
            num = int(m.group(1))
            q = m.group(2).replace("`", "").strip()
            if num >= 1 and q:
                out.append((group, num, q))
    return out


def load_gt(path: Path) -> dict[tuple[str, int], tuple[str, list[str], str, str]]:
    """金标 → {(组, 序号): (预期路径, 预期bins, 类型, 工具原文)}。"""
    gt: dict[tuple[str, int], tuple[str, list[str], str, str]] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("==="):
            continue
        parts = [p.strip() for p in line.split("|", 5)]
        if len(parts) != 6 or not parts[1].isdigit() or parts[5] not in TYPES:
            continue
        group, num, _q, gpath, tools, qtype = parts
        gt[(group, int(num))] = (gpath, _expected_bins(tools), qtype, tools)
    return gt


def _norm_gt_path(p: str, index: TreeIndex) -> tuple[str, bool]:
    """金标路径对齐 tree：不存在时优先唯一前缀延展（无线→无线网卡），退回祖先。"""
    if not p or index.has(p):
        return p, False
    deeper = [x for x in index.paths if x.startswith(p)]
    if len(deeper) == 1:
        return deeper[0], True
    anc = index.correct(p)
    if anc and anc != p:
        return anc, True
    return p, False


def build_cases(index: TreeIndex) -> tuple[list[dict], list[tuple[str, int]]]:
    """题库 × 金标 → case 列表（金标路径对齐 tree）；返回 (cases, 金标孤儿)。"""
    questions = load_questions(QUESTIONS_FILE)
    gt = load_gt(GT_FILE)
    qkeys = {(g, n) for g, n, _ in questions}
    cases: list[dict] = []
    for group, num, q in questions:
        pre = group.split("-", 1)[0]
        g = gt.get((group, num))
        raw = g[0] if g else ""
        gpath, adjusted = _norm_gt_path(raw, index)
        cases.append({
            "id": f"{pre}-{num}", "pre": pre, "group": group, "num": num, "q": q,
            "gt_path": gpath, "gt_raw": raw, "gt_adjusted": adjusted,
            "gt_bins": g[1] if g else [],
            "gt_type": g[2] if g else "",
            "gt_tools": g[3] if g else "",
        })
    orphans = sorted(k for k in gt if k not in qkeys)
    return cases, orphans


def expand_nums(spec: str, all_pres: list[str], valid: set[str]) -> set[str]:
    """题号选择：`bootup:1-5` / `net-21` / `3-5`（裸号作用于全部组）。"""
    out: set[str] = set()
    canon = {p.upper(): p for p in all_pres}
    for tok in spec.split(","):
        tok = tok.strip()
        if not tok:
            continue
        m = re.fullmatch(r"([A-Za-z]+)[:：](\d+)(?:-(\d+))?", tok)
        if m:
            pre = canon.get(m.group(1).upper())
            if pre:
                lo, hi = sorted((int(m.group(2)), int(m.group(3) or m.group(2))))
                out.update(f"{pre}-{n}" for n in range(lo, hi + 1))
            continue
        m = re.fullmatch(r"([A-Za-z]+)-(\d+)", tok)
        if m:
            pre = canon.get(m.group(1).upper())
            if pre:
                out.add(f"{pre}-{m.group(2)}")
            continue
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", tok)
        if m:
            lo, hi = sorted((int(m.group(1)), int(m.group(2) or m.group(1))))
            for pre in all_pres:
                out.update(f"{pre}-{n}" for n in range(lo, hi + 1))
    return {i for i in out if i in valid}


def _bins_from_exec(exec_results) -> list[str]:
    bins: list[str] = []
    for r in exec_results:
        bare = re.sub(r"'[^']*'|\"[^\"]*\"", "''", r.cmd)  # 剥引号内容，防引号内 | 干扰切分
        for seg in bare.split("|"):
            parts = seg.split()
            if parts and re.fullmatch(r"[\w.]+=\S*", parts[0]):  # 环境变量前缀，取实际命令
                parts = parts[1:]
            if parts:
                b = os.path.basename(parts[0])
                if b not in bins:
                    bins.append(b)
    return bins


def score_path(got: list[str], expect: str) -> float:
    """v2 口径：agent 路径与金标等同或更细=1.0；更粗=0.5；未中=0。"""
    best = 0.0
    for gp in got:
        if gp == expect or gp.startswith(expect + "/"):
            return 1.0
        if expect.startswith(gp + "/"):
            best = max(best, 0.5)
    return best


def run_case(agent: Agent, c: dict) -> dict:
    t0 = time.time()
    meta = {k: c[k] for k in ("id", "pre", "group", "num", "q",
                              "gt_path", "gt_raw", "gt_adjusted",
                              "gt_bins", "gt_type", "gt_tools")}
    try:
        cr = agent.chat(c["q"])
        dur = time.time() - t0
        got = [(p.path, p.conformity, p.leaf) for p in agent.last.u.paths]
        bins = _bins_from_exec(agent.last.exec)
        cmds = [{"cmd": r.cmd, "status": r.status, "exit": r.exit_code,
                 "out": (r.output or "")[:4096]} for r in agent.last.exec]
        blocked = agent.last.plan.blocked if agent.last.plan else []
        domain = agent.last.u.domain
    except Exception as e:  # 单题失败不中断长跑
        return {**meta, "type": c["gt_type"], "error": f"{type(e).__name__}: {e}",
                "dur": round(time.time() - t0, 1)}
    paths = [g[0] for g in got]
    route_hit = None
    path_score = None
    if c["gt_path"]:
        root = c["gt_path"].split("/")[0]
        route_hit = any(p.split("/")[0] == root for p in paths)
        path_score = score_path(paths, c["gt_path"])
    tool_hit = any(b in c["gt_bins"] for b in bins) if c["gt_bins"] else None
    kd = (len(cmds) == 0) if c["gt_type"] == "知识型" else None  # 知识型纪律：零工具调用
    n_zero = sum(1 for x in cmds if x["exit"] == 0)
    return {**meta, "type": c["gt_type"],
            "route_hit": route_hit, "path_score": path_score, "tool_hit": tool_hit,
            "kd": kd, "bins": bins, "paths": paths,
            "path_confs": [g[1] for g in got], "leaf": any(g[2] for g in got),
            "domain": domain, "conformity": cr.conformity, "dur": round(dur, 1),
            "cmds": cmds, "n_zero": n_zero, "blocked": blocked,
            "reply": cr.reply, "cap_notes": cr.capability_notes}


def print_case(rec: dict, full: bool) -> None:
    if "error" in rec:
        print(f"\n{'─' * 80}")
        print(f"[{rec['id']}] ✗ 异常  {rec['error']}")
        return
    if rec["kd"] is not None:  # 知识型：看零工具纪律
        mark = "✓" if rec["kd"] and rec["route_hit"] is not False else "✗"
        tdesc = "零工具✓" if rec["kd"] else f"误跑{len(rec['cmds'])}条"
    elif rec["tool_hit"] is None:
        mark, tdesc = "△", "未标金标"
    else:
        mark = "✓" if rec["tool_hit"] and rec["route_hit"] is not False else (
            "△" if rec["path_score"] else "✗")
        tdesc = ("✓" + next((b for b in rec["bins"] if b in rec["gt_bins"]), "")
                 if rec["tool_hit"] else "✗ " + "/".join(rec["bins"][:4]))
    route = "-" if rec["route_hit"] is None else ("✓" if rec["route_hit"] else "✗")
    pscore = "-" if rec["path_score"] is None else f"{rec['path_score']:.1f}"
    print(f"\n{'─' * 80}")
    print(f"[{rec['id']}] {mark} {rec['q']}  [{rec['dur']:.0f}s 符合度{rec['conformity']}"
          f"  {rec['type']} 路由{route} 路径{pscore} 工具{tdesc}"
          f"  {len(rec['cmds'])}c/{rec['n_zero']}z]")
    print(f"  金标: {rec['gt_path'] or '—'} | {rec['gt_tools'] or '—'}")
    print(f"  路径: {' | '.join(f'{p}({cf}%)' for p, cf in zip(rec['paths'], rec['path_confs']))}"
          f"  domain={rec['domain']}")
    for x in rec["cmds"]:
        print(f"  [{x['status']}] exit={x['exit']} {x['cmd']}")
        if x["out"]:
            print(f"         → {x['out'][:76]}")
    for bc, reason in rec["blocked"]:
        print(f"  [拦截] {bc}  ({reason[:40]})")
    if rec["cap_notes"]:
        print(f"  [能力拓展] {'；'.join(rec['cap_notes'])[:120]}")
    print(f"  ── 回复 ──")
    print(rec["reply"] if full else (rec["reply"][:400] + ("…" if len(rec["reply"]) > 400 else "")))


def _agg(rs: list[dict]) -> dict:
    ok = [r for r in rs if "error" not in r]
    routes = [r for r in ok if r.get("route_hit") is not None]
    scores = [r["path_score"] for r in ok if r.get("path_score") is not None]
    scored = [r for r in ok if r.get("tool_hit") is not None]
    kds = [r for r in ok if r.get("kd") is not None]
    confs = [r["conformity"] for r in ok if isinstance(r.get("conformity"), (int, float))]
    return {"n": len(rs), "errs": len(rs) - len(ok),
            "r_hit": sum(1 for r in routes if r["route_hit"]), "r_n": len(routes),
            "p_sum": sum(scores), "p_n": len(scores),
            "t_hit": sum(1 for r in scored if r["tool_hit"]), "t_n": len(scored),
            "kd_ok": sum(1 for r in kds if r["kd"]), "kd_n": len(kds),
            "c_sum": sum(confs), "c_n": len(confs),
            "ncmd": sum(len(r.get("cmds", ())) for r in ok),
            "nzero": sum(r.get("n_zero", 0) for r in ok)}


def _pline(rs: list[dict], indent: str = "    ") -> None:
    a = _agg(rs)
    parts = [f"n={a['n']}" + (f"(异常{a['errs']})" if a["errs"] else "")]
    parts.append(f"路由 {a['r_hit']}/{a['r_n']}"
                 + (f" ({a['r_hit'] / a['r_n'] * 100:.0f}%)" if a["r_n"] else ""))
    parts.append(f"路径均值 {a['p_sum'] / a['p_n']:.2f}" if a["p_n"] else "路径均值 —")
    if a["t_n"]:
        parts.append(f"tool命中 {a['t_hit']}/{a['t_n']} ({a['t_hit'] / a['t_n'] * 100:.0f}%)")
    if a["kd_n"]:
        parts.append(f"知识型零工具 {a['kd_ok']}/{a['kd_n']} ({a['kd_ok'] / a['kd_n'] * 100:.0f}%)")
    if a["c_n"]:
        parts.append(f"符合度均值 {a['c_sum'] / a['c_n']:.0f}")
        parts.append(f"命令 {a['ncmd']} 条 exit0 {a['nzero']}/{a['ncmd']}"
                     + (f" ({a['nzero'] / a['ncmd'] * 100:.0f}%)" if a["ncmd"] else ""))
    print(indent + "  ".join(parts))


def summarize(records: list[dict], label: str) -> None:
    print("═" * 100)
    print(label)
    by_g: dict[str, list[dict]] = {}
    for r in records:
        by_g.setdefault(r["pre"], []).append(r)
    for pre, rs in by_g.items():
        print(f"  组{pre} {rs[0]['group']}:")
        _pline(rs)
    by_t: dict[str, list[dict]] = {}
    for r in records:
        if "error" not in r:
            by_t.setdefault(r.get("type") or "未标", []).append(r)
    for t in TYPES + ("未标",):
        if t in by_t:
            print(f"  类型{t}:")
            _pline(by_t[t])
    print("  总计:")
    _pline(records)


def dry_check(cases: list[dict], orphans: list[tuple[str, int]], index: TreeIndex) -> int:
    """金标自检：覆盖完整性 / 路径存在性 / bins 可解析性（不跑 agent）。"""
    no_gt = [c["id"] for c in cases if not c["gt_type"]]
    adjusted = [(c["id"], c["gt_raw"], c["gt_path"]) for c in cases if c["gt_adjusted"]]
    bad_path = [(c["id"], c["gt_raw"]) for c in cases
                if c["gt_path"] and not index.has(c["gt_path"])]
    no_bins = [(c["id"], c["gt_tools"]) for c in cases
               if c["gt_type"] in ("工具型", "混合") and not c["gt_bins"]]
    by_g: dict[str, list[dict]] = {}
    for c in cases:
        by_g.setdefault(c["pre"], []).append(c)
    print(f"题库 {len(cases)} 问 / {len(by_g)} 组；金标缺失 {len(no_gt)}，金标孤儿 {len(orphans)}")
    for pre, cs in by_g.items():
        bt = {t: sum(1 for c in cs if c["gt_type"] == t) for t in TYPES}
        untyped = len(cs) - sum(bt.values())
        print(f"  {pre:8s} n={len(cs):3d}  工具型{bt['工具型']:2d}  "
              f"混合{bt['混合']:2d}  知识型{bt['知识型']:2d}"
              + (f"  未标{untyped}" if untyped else ""))
    for title, items in (("金标缺失题", no_gt),):
        if items:
            print(f"{title}: {' '.join(items)}")
    if orphans:
        print(f"金标孤儿（组,序号）: {orphans}")
    if adjusted:
        print("金标路径已对齐 tree（金标简写 → 实际节点）:")
        for qid, raw, fixed in adjusted:
            print(f"  {qid}  {raw} → {fixed}")
    if bad_path:
        print("金标路径不存在于 tree（路径匹配将永远 0 分，需修金标或 tree）:")
        for qid, p in bad_path:
            print(f"  {qid}  {p}")
    if no_bins:
        print("工具型/混合金标未解析出二进制:")
        for qid, t in no_bins:
            print(f"  {qid}  {t}")
    ok = not (no_gt or orphans or bad_path or no_bins)
    print(f"dry 自检{'通过（无异常）' if ok else '发现问题，见上'}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--group", default="all",
                    help="组前缀选择，逗号分隔（bootup,floor,health,net,OS,pam,pkg,safe；默认 all）")
    ap.add_argument("--nums", default="",
                    help="题号选择，如 bootup:1-5,net-21,3-5（覆盖 --group）")
    ap.add_argument("--type", default="", help="类型过滤：工具型/知识型/混合，逗号分隔")
    ap.add_argument("--filter", default="", help="按题面子串过滤")
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 问（0=全部）")
    ap.add_argument("--repeat", type=int, default=1,
                    help="每题重复次数（>1 时 id 加 #k 后缀，判稳态）")
    ap.add_argument("--out", default="", help="JSONL 输出路径")
    ap.add_argument("--resume", action="store_true",
                    help="配合 --out：跳过已测 id 并合并汇总")
    ap.add_argument("--full", action="store_true", help="完整打印回复（默认截断 400 字）")
    ap.add_argument("--dry", action="store_true",
                    help="金标自检：只解析题库+金标并核对 tree，不跑 agent、不发 LLM 请求")
    args = ap.parse_args()

    if sys.stdout.isatty() is False:  # 管道/重定向下改行缓冲，防止块缓冲吞输出
        sys.stdout.reconfigure(line_buffering=True)

    if not QUESTIONS_FILE.exists() or not GT_FILE.exists():
        print(f"题库/金标缺失: {QUESTIONS_FILE} / {GT_FILE}")
        return 1
    index = TreeIndex()
    cases, orphans = build_cases(index)

    all_pres = list(dict.fromkeys(c["pre"] for c in cases))
    if args.nums:
        picked = expand_nums(args.nums, all_pres, {c["id"] for c in cases})
        cases = [c for c in cases if c["id"] in picked]
    elif args.group.strip().lower() in ("all", "*"):
        pass
    else:
        want = {p.strip().upper() for p in args.group.split(",") if p.strip()}
        known = {p.upper() for p in all_pres}
        if want - known:
            print(f"未知组前缀: {','.join(sorted(want - known))}（可用：{','.join(all_pres)}）")
            return 1
        cases = [c for c in cases if c["pre"].upper() in want]
    if args.type:
        want_t = {t.strip() for t in args.type.split(",") if t.strip()}
        if want_t - set(TYPES):
            print(f"未知类型: {','.join(sorted(want_t - set(TYPES)))}（可用：{','.join(TYPES)}）")
            return 1
        cases = [c for c in cases if c["gt_type"] in want_t]
    if args.filter:
        cases = [c for c in cases if args.filter in c["q"]]
    if args.limit:
        cases = cases[:args.limit]
    if not cases:
        print("样本 0（选择条件无命中）")
        return 0

    if args.dry:
        return dry_check(cases, orphans, index)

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
            skipped = [c for c in cases if c["id"] in done]
            cases = [c for c in cases if c["id"] not in done]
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

    agent = Agent(index=index)
    if args.repeat > 1:
        cases = [{**c, "id": f"{c['id']}#{k}"} for c in cases
                 for k in range(1, args.repeat + 1)]
    records: list[dict] = []
    t_start = time.time()
    print(f"待测 {len(cases)} 问（组 {','.join(dict.fromkeys(c['pre'] for c in cases))}）",
          flush=True)
    try:
        for i, c in enumerate(cases, 1):
            # 进度先于跑题打印（单题含多轮 LLM 调用可达数分钟，管道下无此行则长静默）
            print(f"[{i}/{len(cases)}] {c['id']} {c['gt_type']} {c['q'][:36]}", flush=True)
            rec = run_case(agent, c)
            records.append(rec)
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
