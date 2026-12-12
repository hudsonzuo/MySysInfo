"""TreeBuilder S2 比对（详设-TreeBuilder §4.2 + T2 记录修订：tool_missing 信号源=TOOL 声明比对）。

五类失效机械判定，无 LLM：cmd_failed / output_drift / tool_missing / file_gone / snapshot_stale。
README 头部"来源："行实测格式含通配符、花括号组、~ 路径、TOOL 带参数四类变体，解析逐项兼容。
"""
import glob as _glob
import os
import re
import shutil
from collections import defaultdict
from datetime import date
from pathlib import Path

from mysysinfo.treeindex import TreeIndex, _SNAP_DATE_RE, _SNAP_SEC_RE, _VERIFY_DATE_RE

from .collect import _match
from .contract import NodeFinding, ProbeResult

_NUM_RE = re.compile(r"(?<![\d.])(\d{3,})(?![\d.])")
_DATE_LINE_RE = re.compile(r"快照日期|再验证命令|验证：")
_BRACE_RE = re.compile(r"\{([^{}]*)\}")
_PATH_RE = re.compile(r"(?<![\w.])((?:/|~/)[\w.\-?*]+(?:/[\w.\-?*]+)*/?)")
_TOOL_NAME_RE = re.compile(r"^[a-z][\w.\-]*$")

SHELL_BUILTINS = frozenset({
    "umask", "command", "type", "cd", "ulimit", "export", "source", "set",
    "unset", "alias", "unalias", "eval", "exec", "read", "hash", "fc", "getopts"})


def _source_lines(readme: str) -> list[str]:
    out, in_header = [], True
    for ln in readme.splitlines():
        if ln.startswith("## "):
            in_header = False
        if in_header and ln.startswith("来源："):
            out.append(ln)
    return out


def _expand_braces(text: str) -> list[str]:
    m = _BRACE_RE.search(text)
    if not m:
        return [text]
    prefix, suffix = text[:m.start()], text[m.end():]
    alts = [a for a in m.group(1).split(",") if a]
    out: list[str] = []
    for a in alts:
        out.extend(_expand_braces(prefix + a + suffix))
    return out


def _declared_paths(readme: str) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for line in _source_lines(readme):
        for expanded in _expand_braces(line):
            for m in _PATH_RE.finditer(expanded):
                p = m.group(1).rstrip("/")
                if p and p not in seen:
                    seen.add(p)
                    out.append(p)
    return out


def _declared_tools(readme: str) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for line in _source_lines(readme):
        for seg in re.split(r"[；;、]", line):
            if "TOOL:" not in seg:
                continue
            payload = seg.split("TOOL:", 1)[1]
            for piece in re.split(r"[，,]", payload):
                name = piece.strip().split()[0] if piece.strip() else ""
                if name and _TOOL_NAME_RE.match(name) and name not in seen:
                    seen.add(name)
                    out.append(name)
    return out


def _snapshot_sections(readme: str) -> list[list[str]]:
    lines = readme.splitlines()
    starts = [i for i, ln in enumerate(lines) if ln.startswith("## ")]
    bounds = starts + [len(lines)]
    secs = []
    for a, b in zip(bounds, bounds[1:]):
        if _SNAP_SEC_RE.search(lines[a]):
            secs.append(lines[a + 1:b])
    return secs


def _snapshot_numbers(readme: str) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for body in _snapshot_sections(readme):
        for ln in body:
            if _DATE_LINE_RE.search(ln):
                continue
            for num in _NUM_RE.findall(ln):
                if num in seen:
                    continue
                if len(num) == 4 and 1900 <= int(num) <= 2099:
                    continue
                seen.add(num)
                out.append(num)
    return out


def _snapshot_date(readme: str) -> date | None:
    dates = []
    for m in _SNAP_DATE_RE.finditer(readme):
        try:
            dates.append(date.fromisoformat(m.group(1)))
        except ValueError:
            pass
    if not dates:
        m = _VERIFY_DATE_RE.search(readme)
        if m:
            try:
                dates.append(date.fromisoformat(m.group(1)))
            except ValueError:
                pass
    return max(dates) if dates else None


def _path_exists(p: str) -> bool:
    expanded = os.path.expanduser(p)
    if "**" in expanded:
        return True
    try:
        if "*" in expanded or "?" in expanded:
            return next(_glob.iglob(expanded, recursive=True), None) is not None
        os.stat(expanded)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def _tool_available(name: str) -> bool:
    return name in SHELL_BUILTINS or shutil.which(name) is not None


def _probe_outputs(probes: list[ProbeResult]) -> list[str]:
    outs = []
    for p in probes:
        f = Path(p.out_path)
        if f.is_file():
            outs.append(f.read_text(encoding="utf-8", errors="replace"))
    return outs


def header_findings(path: str, readme: str) -> list[NodeFinding]:
    """头部类失效（tool_missing/file_gone）——S2 分析与 S5 处置后验共用（不依赖探测）。"""
    out: list[NodeFinding] = []
    for t in _declared_tools(readme):
        if not _tool_available(t):
            out.append(NodeFinding(
                path=path, kind="tool_missing",
                evidence=f"TOOL 声明 {t}：which 无命中（求助清单）"))
    for p in _declared_paths(readme):
        if not _path_exists(p):
            out.append(NodeFinding(
                path=path, kind="file_gone",
                evidence=f"声明源路径不存在：{p}"))
    return out


def analyze_leaf(
    path: str,
    readme: str,
    probes: list[ProbeResult],
    *,
    stale_days: int = 90,
    today: date | None = None,
) -> list[NodeFinding]:
    today = today or date.today()
    findings: list[NodeFinding] = header_findings(path, readme)

    snap = _snapshot_date(readme)
    if snap and (today - snap).days > stale_days:
        findings.append(NodeFinding(
            path=path, kind="snapshot_stale",
            evidence=f"快照日期 {snap.isoformat()}，距今 {(today - snap).days} 天 > {stale_days}"))

    for p in probes:
        if p.status == "ok" and p.exit != 0:
            findings.append(NodeFinding(
                path=path, kind="cmd_failed",
                evidence=f"exit={p.exit}：{p.cmd}"))
        elif p.status == "missing":
            findings.append(NodeFinding(
                path=path, kind="tool_missing",
                evidence=f"探测报缺工具：{p.cmd}"))
        elif p.status in ("timeout", "denied"):
            findings.append(NodeFinding(
                path=path, kind="cmd_failed",
                evidence=f"{p.status}：{p.cmd}"))

    outputs = _probe_outputs(probes)
    if outputs:
        for num in _snapshot_numbers(readme):
            if not any(num in o for o in outputs):
                findings.append(NodeFinding(
                    path=path, kind="output_drift",
                    evidence=f"快照值 {num} 未见于本叶 {len(outputs)} 条探测输出"))

    return findings


def compare(
    index: TreeIndex,
    probes: list[ProbeResult],
    *,
    stale_days: int = 90,
    today: date | None = None,
    path_filter: str | None = None,
) -> list[NodeFinding]:
    today = today or date.today()
    by_leaf: dict[str, list[ProbeResult]] = defaultdict(list)
    for p in probes:
        by_leaf[p.path].append(p)
    findings: list[NodeFinding] = []
    for leaf in sorted(l for l in index.leaves if _match(l, path_filter)):
        readme = (index.root / leaf / "README.md").read_text(encoding="utf-8", errors="replace")
        findings.extend(analyze_leaf(leaf, readme, by_leaf.get(leaf, []),
                                     stale_days=stale_days, today=today))
    return findings
