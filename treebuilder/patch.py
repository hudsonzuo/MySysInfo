"""TreeBuilder S5 交付（详设-TreeBuilder §4.5）。

工作区写入（路径白名单+git 干净区前置校验）+ 交付报告（失效统计/三关通过率/
needs_human/求助清单/建议 commit message——供管理员参考，不执行）。
处置核对（disposal_audit）：头部类失效（tool_missing/file_gone）在草稿中的实际存留
——机械后验，不依赖草稿 rationale 自述（2026-12-12 实证：4 份通过草稿中 3 份自述
谎报"已删除死路径"，实际仅改日期行）。
commit/push 永远由管理员完成（R2）。
"""
import subprocess
from datetime import date
from pathlib import Path

from mysysinfo.treeindex import TreeIndex

from .compare import header_findings
from .contract import DraftEdit
from .draft import DraftOutcome

REPORTS_ROOT = Path.home() / ".local" / "share" / "treebuilder" / "reports"

_DISPOSAL_KINDS = ("tool_missing", "file_gone")


def check_clean_worktree(repo_root: Path) -> tuple[bool, str]:
    """§9：工作区已有未提交改动 → 拒绝启动（防草稿与人工改动混杂）。"""
    try:
        out = subprocess.run(
            ["git", "-C", str(repo_root), "status", "--porcelain"],
            capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"git 不可用：{exc}"
    if out.returncode != 0:
        return False, f"git status 失败：{out.stderr.strip()[:100]}"
    if out.stdout.strip():
        return False, f"工作区有未提交改动（先处理再起草）：\n{out.stdout.strip()[:400]}"
    return True, ""


def _target(root: Path, d: DraftEdit) -> Path:
    rel = root / d.path / d.file
    resolved = rel.resolve()
    if root.resolve() not in resolved.parents:
        raise ValueError(f"路径越界（白名单外）：{d.path}/{d.file}")
    return resolved


def apply_drafts(drafts: list[DraftEdit], index: TreeIndex) -> list[Path]:
    """写入工作区（不 commit）。新节点目录按需创建。返回已写文件清单。"""
    written: list[Path] = []
    for d in drafts:
        target = _target(index.root, d)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(d.new_text, encoding="utf-8")
        written.append(target)
    return written


def _help_requests(findings) -> list[str]:
    return [f.evidence for f in findings or [] if f.kind == "tool_missing"]


def disposal_audit(drafts: list[DraftEdit], findings) -> list[dict]:
    """处置核对：有头部类失效的节点，草稿后这些失效的实际存留状态。

    只报告 S2 就有头部类失效的节点（新节点无"应处置"基线，不在此列）。
    resolved=草稿确实消除；left=声明仍存于草稿（下轮 check 将再报，自愈闭环）；
    introduced=草稿新引入的头部失效。
    """
    orig: dict[str, set[tuple[str, str]]] = {}
    for f in findings or []:
        if f.kind in _DISPOSAL_KINDS:
            orig.setdefault(f.path, set()).add((f.kind, f.evidence))
    rows = []
    seen: set[str] = set()
    for d in drafts:
        if d.file != "README.md" or d.path not in orig or d.path in seen:
            continue
        seen.add(d.path)
        before = orig[d.path]
        residual = {(f.kind, f.evidence) for f in header_findings(d.path, d.new_text)}
        rows.append({
            "path": d.path,
            "resolved": sorted(f"{k}｜{e}" for k, e in before - residual),
            "left": sorted(f"{k}｜{e}" for k, e in before & residual),
            "introduced": sorted(f"{k}｜{e}" for k, e in residual - before),
        })
    return rows


def write_draft_report(
    report_path: Path,
    *,
    outcome: DraftOutcome,
    findings,
    probes,
    skipped,
    written: list[Path],
    args,
    new_nodes: list[str] | None = None,
    today: date | None = None,
    mode: str = "draft",
) -> Path:
    today = today or date.today()
    passed = sum(1 for r in outcome.reports if r.passed)
    lines = [
        f"# TreeBuilder {mode} 报告 {today.isoformat()}",
        "",
        f"- 过滤器：{args.path or '（全量）'}；模型：{args.model}；"
        f"stale_days={args.stale_days}；new_node_quota={args.new_node_quota}",
        f"- 探测 {len(probes)} 条（skipped {len(skipped)}）；失效 {len(findings or [])} 条",
        f"- 草稿 {len(outcome.drafts)} 份（三关通过 {passed}/{len(outcome.reports)}）；"
        f"needs_human {len(outcome.needs_human)}；已写工作区 {len(written)} 文件",
        "",
    ]
    if written:
        lines.append("## 已写入工作区的草稿（以 git diff -w 为准；自述未经校验，仅供索引）")
        for d, f in zip(outcome.drafts, written):
            lines.append(f"- `{d.path}/{d.file}` — 自述：{d.rationale}")
        lines.append("")
        rows = disposal_audit(outcome.drafts, findings)
        if rows:
            lines.append("## 处置核对（机械后验——实际处置状态，不依赖上节自述）")
            for r in rows:
                total = len(r["resolved"]) + len(r["left"])
                lines.append(f"- `{r['path']}/README.md`：应处置头部类失效 {total}，"
                             f"已处置 {len(r['resolved'])}，未处置 {len(r['left'])}")
                lines.extend(f"  - 未处置（声明仍存于草稿，下轮 check 将再报）：{e}"
                             for e in r["left"])
                lines.extend(f"  - 新引入：{e}" for e in r["introduced"])
            lines.append("")
        new_nodes = new_nodes or []
        msg = f"treebuilder({today.isoformat()}): {len(written)} 文件更新" + \
              (f"，新增节点 {len(new_nodes)}：{'、'.join(new_nodes)}" if new_nodes else "")
        lines.append(f"建议 commit message：`{msg}`（仅供参考，不执行）")
        lines.append("")
    if outcome.needs_human:
        lines.append(f"## needs_human（{len(outcome.needs_human)}——不出草稿，人工处理）")
        for n in outcome.needs_human:
            lines.append(f"### {n.path}")
            lines.extend(f"- {r}" for r in n.reasons[:8])
        lines.append("")
    help_req = _help_requests(findings)
    if help_req:
        lines.append(f"## 求助清单（{len(help_req)}）")
        lines.extend(f"- {h}" for h in help_req)
        lines.append("")
    if skipped:
        lines.append(f"## 静态拦截（{len(skipped)}）")
        lines.extend(f"- {s['path']}：{s['cmd']} —— {s['reason'][:60]}" for s in skipped)
        lines.append("")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path
