"""TreeBuilder CLI 入口（详设-TreeBuilder §5 运行模式）。

三模式：check（巡检只读，S1+S2）/ draft [path]（起草+写工作区，T6 交付）/ rebuild（T7 交付）。
check 报告落 ~/.local/share/treebuilder/reports/<日期>-check.md（§7 写权限白域）。
"""
import argparse
from datetime import date, datetime
from pathlib import Path

from .patch import REPORTS_ROOT

DEFAULT_MODEL = "qwen3:14b"
DEFAULT_STALE_DAYS = 90
DEFAULT_NEW_NODE_QUOTA = 16


def _positive_int(v: str) -> int:
    n = int(v)
    if n <= 0:
        raise argparse.ArgumentTypeError(f"须为正整数：{v}")
    return n


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="treebuilder",
        description="tree 知识库重建/更新辅助 agent（维护态工具，产出止于 git 工作区草稿，commit 由管理员完成）",
    )
    parser.add_argument("mode", choices=["check", "draft", "rebuild", "gaps"],
                        help="check=巡检只读；draft=对失效节点产草稿；rebuild=新环境全量重建；"
                             "gaps=man 资源差集建议清单（不写树）")
    parser.add_argument("path", nargs="?", default=None,
                        help="tree 路径过滤器（默认全量，如 pkg-软件信息/已装清单）")
    parser.add_argument("--stale-days", type=_positive_int, default=DEFAULT_STALE_DAYS,
                        help=f"快照过旧阈值天数（默认 {DEFAULT_STALE_DAYS}，D-T3 固定值不做一级节点差异化）")
    parser.add_argument("--new-node-quota", type=_positive_int, default=DEFAULT_NEW_NODE_QUOTA,
                        help=f"单次运行新增二级及以下节点数上限（默认 {DEFAULT_NEW_NODE_QUOTA}，超限降级为建议清单）")
    parser.add_argument("--model", default=DEFAULT_MODEL,
                        help=f"起草模型名（默认 {DEFAULT_MODEL}，S3 唯一 LLM 环节）")
    return parser


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    return build_parser().parse_args(argv)


def _write_check_report(args, findings, probes, skipped, report_path: Path) -> None:
    from collections import Counter
    kinds = Counter(f.kind for f in findings)
    lines = [
        f"# TreeBuilder check 报告 {datetime.now().isoformat(timespec='seconds')}",
        "",
        f"- 过滤器：{args.path or '（全量）'}；stale_days={args.stale_days}",
        f"- 探测 {len(probes)} 条（skipped {len(skipped)}）；失效 {len(findings)} 条：{dict(kinds)}",
        "",
    ]
    for kind in ("tool_missing", "file_gone", "snapshot_stale", "cmd_failed", "output_drift"):
        group = [f for f in findings if f.kind == kind]
        if not group:
            continue
        lines.append(f"## {kind}（{len(group)}）")
        lines.extend(f"- {f.path}：{f.evidence}" for f in group)
        lines.append("")
    if skipped:
        lines.append(f"## 静态拦截（{len(skipped)}）")
        lines.extend(f"- {s['path']}：{s['cmd']} —— {s['reason']}" for s in skipped)
        lines.append("")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")


def _norm_filter(index, raw: str | None) -> str | None:
    """tree 路径过滤器规范化：剥文件系统式前缀（tree/…），未命中 0 叶时提示正确格式。"""
    if not raw:
        return None
    root_name = index.root.name
    for prefix in (f"{root_name}/", "/"):
        if raw.startswith(prefix):
            raw = raw[len(prefix):]
    from .collect import _match
    if not any(_match(l, raw) for l in index.leaves):
        print(f"[treebuilder] 提示：过滤器 {raw!r} 未命中任何叶子——"
              f"tree 路径格式如 {sorted(index.leaves)[0].split('/')[0]}/<节点>（不带 {root_name}/ 前缀、不带斜杠开头）")
    return raw or None


def run_check(args) -> int:
    from mysysinfo.treeindex import TreeIndex
    from .collect import collect
    from .compare import compare

    index = TreeIndex()
    args.path = _norm_filter(index, args.path)
    print(f"[check] 采集 {len(index.leaves)} 叶…" if not args.path else
          f"[check] 采集（过滤器 {args.path}）…")
    probes, skipped = collect(index, args.path)
    print(f"[check] 探测 {len(probes)} 条，skipped {len(skipped)}；比对…")
    findings = compare(index, probes, stale_days=args.stale_days, path_filter=args.path)
    for f in findings:
        print(f"  [{f.kind}] {f.path}：{f.evidence}")
    report_path = REPORTS_ROOT / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-check.md"
    _write_check_report(args, findings, probes, skipped, report_path)
    print(f"[check] 失效 {len(findings)} 条；报告：{report_path}")
    return 1 if findings else 0


def run_draft(args) -> int:
    from mysysinfo.treeindex import TreeIndex
    from .collect import collect
    from .compare import compare
    from .draft import DraftError, draft_all
    from .patch import apply_drafts, check_clean_worktree, write_draft_report

    index = TreeIndex()
    args.path = _norm_filter(index, args.path)
    ok, reason = check_clean_worktree(index.root.parent)
    if not ok:
        print(f"[draft] 拒绝启动——{reason}")
        return 2
    print(f"[draft] 采集（{len(index.leaves)} 叶，过滤器 {args.path or '全量'}）…")
    probes, skipped = collect(index, args.path)
    findings = compare(index, probes, stale_days=args.stale_days, path_filter=args.path)
    print(f"[draft] 探测 {len(probes)} 条，失效 {len(findings)} 条；起草（模型 {args.model}）…")
    try:
        outcome = draft_all(index, probes, findings, model=args.model,
                            path_filter=args.path, new_node_quota=args.new_node_quota)
    except DraftError as exc:
        print(f"【求助】{exc}")
        return 2
    written = apply_drafts(outcome.drafts, index) if outcome.drafts else []
    new_nodes = sorted({d.path for d in outcome.drafts if d.path not in index.paths})
    report_path = REPORTS_ROOT / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-draft.md"
    write_draft_report(report_path, outcome=outcome, findings=findings, probes=probes,
                       skipped=skipped, written=written, args=args, new_nodes=new_nodes)
    print(f"[draft] 草稿 {len(outcome.drafts)} 份已写工作区（needs_human {len(outcome.needs_human)}）；"
          f"报告：{report_path}")
    if written:
        print(f"[draft] 请审阅：git -C {index.root.parent} diff -- {index.root}")
        print("[draft] 审阅通过后自行 git add/commit（TreeBuilder 不执行 git 写操作）")
    return 0 if written else (1 if outcome.needs_human else 0)


def run_rebuild(args) -> int:
    from mysysinfo.treeindex import TreeIndex
    from .collect import collect
    from .compare import compare
    from .draft import DraftError, draft_all
    from .patch import apply_drafts, check_clean_worktree, write_draft_report

    index = TreeIndex()
    args.path = _norm_filter(index, args.path)
    ok, reason = check_clean_worktree(index.root.parent)
    if not ok:
        print(f"[rebuild] 拒绝启动——{reason}")
        return 2
    print(f"[rebuild] 新环境重建：全量 {len(index.leaves)} 叶（一级骨架冻结，"
          f"二级及以下可新建，配额 {args.new_node_quota}）；过滤器 {args.path or '无'}…")
    probes, skipped = collect(index, args.path)
    findings = compare(index, probes, stale_days=args.stale_days, path_filter=args.path)
    print(f"[rebuild] 探测 {len(probes)} 条，失效 {len(findings)} 条；起草（模型 {args.model}）…")
    try:
        outcome = draft_all(index, probes, findings, model=args.model,
                            new_node_quota=args.new_node_quota)
    except DraftError as exc:
        print(f"【求助】{exc}")
        return 2
    written = apply_drafts(outcome.drafts, index) if outcome.drafts else []
    new_nodes = sorted({d.path for d in outcome.drafts if d.path not in index.paths})
    report_path = REPORTS_ROOT / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-rebuild.md"
    write_draft_report(report_path, outcome=outcome, findings=findings, probes=probes, mode="rebuild",
                       skipped=skipped, written=written, args=args, new_nodes=new_nodes)
    print(f"[rebuild] 草稿 {len(outcome.drafts)} 份已写工作区（needs_human {len(outcome.needs_human)}）；"
          f"报告：{report_path}")
    if written:
        print(f"[rebuild] 请审阅：git -C {index.root.parent} diff -- {index.root}")
        print("[rebuild] 审阅通过后自行 git add/commit（TreeBuilder 不执行 git 写操作）")
    return 0 if written else (1 if outcome.needs_human else 0)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.mode == "check":
        return run_check(args)
    if args.mode == "draft":
        return run_draft(args)
    if args.mode == "rebuild":
        return run_rebuild(args)
    if args.mode == "gaps":
        from mysysinfo.treeindex import TreeIndex
        from .gaps import run_gaps
        return run_gaps(args, TreeIndex())
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
