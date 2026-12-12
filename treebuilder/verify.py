"""TreeBuilder S4 校验（详设-TreeBuilder §4.4）：W1/W2/W3 三关 + N1~N6 护栏，零 LLM。

W1 命令保真：草稿新命令 ∈ S1 已探测 exit==0 命令集（原文逐字保留的命令豁免——
as-built 修正：字面"每条命令 exit==0"会误杀保留黑名单拦截命令的合法草稿，28 条 skipped 实证）；
W2 数值溯源：Claim 值逐字见于 source_cmd 输出 + 快照区未声明数值全域溯源；
W3 结构合法：路径存在/keys 禁改/快照块格式/未点名段落逐字保留（D-T4 安全垫）；
N1~N6 新增节点护栏（D-T1 免人裁决路径的机械兜底）。
"""
import re
from difflib import SequenceMatcher
from pathlib import Path

from mysysinfo.treeindex import TreeIndex, _nospace, _parse_keys, _SNAP_SEC_RE

from .collect import _bins_exist, extract_commands
from .compare import _snapshot_numbers
from .contract import Claim, DraftEdit, GateResult, NodeFinding, ProbeResult, VerifyReport

_VERIFY_LINE_RE = re.compile(r"^验证[:：]\s*(\d{4}-\d{2}-\d{2})\s*$")
_NUM_IN_DRAFT_RE = re.compile(r"\d{3,}")
_ANCHOR_CMD_RE = re.compile(r"^(?:exit=\d+|timeout|denied)：(.+)$")
_ANCHOR_TOOL_RE = re.compile(r"^TOOL 声明 (\S+?)：")
_ANCHOR_PROBE_RE = re.compile(r"^探测报缺工具：(.+)$")
_ANCHOR_PATH_RE = re.compile(r"^声明源路径不存在：(.+)$")
KEYS_MANDATORY = ("intent", "alias", "keys", "scope", "not")


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _snap_blocks(text: str) -> list[tuple[str, list[str]]]:
    lines = text.splitlines()
    starts = [i for i, ln in enumerate(lines) if ln.startswith("## ")]
    bounds = starts + [len(lines)]
    out = []
    for a, b in zip(bounds, bounds[1:]):
        if _SNAP_SEC_RE.search(lines[a]):
            out.append((lines[a], lines[a + 1:b]))
    return out


def _anchors(findings: list[NodeFinding]) -> set[str]:
    anchors: set[str] = set()
    for f in findings:
        for pat in (_ANCHOR_CMD_RE, _ANCHOR_TOOL_RE, _ANCHOR_PROBE_RE, _ANCHOR_PATH_RE):
            m = pat.match(f.evidence)
            if m:
                anchors.add(m.group(1).strip())
    return anchors


def _free_lines(orig: str, anchors: set[str], has_new_children: bool) -> tuple[set[int], bool]:
    """返回（自由行集合，尾部追加许可）——W3⑤ 白名单区。

    自由行：快照节、验证行、含 S2 点名锚串的行；父节点另含"## 子节点"节。
    尾部追加许可：父节点原文无子节点节时允许在文末追加该节。
    """
    lines = orig.splitlines()
    free: set[int] = set()
    has_child_sec = False
    starts = [i for i, ln in enumerate(lines) if ln.startswith("## ")]
    bounds = starts + [len(lines)]
    for a, b in zip(bounds, bounds[1:]):
        if _SNAP_SEC_RE.search(lines[a]):
            free.update(range(a, b))
        if has_new_children and lines[a].startswith("## 子节点"):
            free.update(range(a, b))
            has_child_sec = True
    for i, ln in enumerate(lines):
        if ln.startswith("验证："):
            free.add(i)
        elif any(a and a in ln for a in anchors):
            free.add(i)
    return free, (has_new_children and not has_child_sec)


def _check_w3_5(orig: str, new: str, free: set[int], allow_tail: bool) -> list[str]:
    o = [l.rstrip() for l in orig.splitlines()]
    n = [l.rstrip() for l in new.splitlines()]
    sm = SequenceMatcher(None, o, n, autojunk=False)
    rejects: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if tag in ("replace", "delete"):
            bad = [i for i in range(i1, i2) if i not in free]
            if bad:
                rejects.append(f"未点名段落被改动：原第 {bad[0] + 1} 行“{o[bad[0]][:40]}”")
        if tag in ("replace", "insert"):
            ins_lines = n[j1:j2]
            if all(not ln.strip() for ln in ins_lines):
                continue
            before_free = (i1 - 1) in free
            after_free = i2 < len(o) and i2 in free
            tail_ok = allow_tail and i2 == len(o) and i1 == len(o)
            if tag == "insert" and not (before_free or after_free or tail_ok):
                ins = ins_lines[0][:40] if ins_lines else ""
                rejects.append(f"非白名单区插入内容：“{ins}”（原第 {max(i1 - 1, 0) + 1} 行后）")
    return rejects


def _check_w1(orig_cmds: set[str], probe_ok: set[str], probe_all: set[str],
              draft_cmds: list[str]) -> list[str]:
    rejects = []
    for cmd in draft_cmds:
        if cmd in orig_cmds or cmd in probe_ok:
            continue
        if cmd in probe_all:
            rejects.append(f"命令已探测但失败（exit≠0/缺失）：{cmd}")
        elif _bins_exist(cmd):
            rejects.append(f"命令无溯源（真实命令不在 S1 封闭集）：{cmd}")
    return rejects


def _value_re(value: str) -> re.Pattern:
    return re.compile(rf"(?<![\d.]){re.escape(value)}(?![\d.])")


def _check_w2(probe_by_cmd: dict[str, ProbeResult], claims: list[Claim],
              draft_text: str, orig_text: str, outputs_text: str = "") -> list[str]:
    """W2 数值溯源（完整值边界 + 三通道放行）。

    边正则 (?<![\\d.])值(?![\\d.])：中文标点可过（"全量 1587；" 计 1587），
    版本点号不可过（"info-manual-30.2" 不计 30——实测缺陷：截断输出可见行数被当计数）。
    新值三通道（T5 校准：Claims 由强制降为推荐——14B 实测写对值但不发 claims 三轮不改，
    安全目标"禁编造"由输出在场同等达成）：①原文完整值；②有效 Claim；③本叶探测输出完整值。
    """
    rejects = []
    claimed_values: list[str] = []
    for c in claims:
        if not _value_re(c.value).search(draft_text):
            rejects.append(f"Claim 值 {c.value} 未见于草稿文本（多余声明，claims 只覆盖草稿中实际写入的数值）")
            continue
        key = c.source_cmd.lstrip("$# ").strip() or c.source_cmd
        p = probe_by_cmd.get(c.source_cmd) or probe_by_cmd.get(key)
        if p is None:
            rejects.append(f"Claim 溯源命令未探测：{c.source_cmd}")
            continue
        out = _read(Path(p.out_path))
        if _value_re(c.value).search(out):
            claimed_values.append(c.value)
        else:
            rejects.append(f"Claim 值 {c.value} 未以完整值出现于“{c.source_cmd}”输出")
    for num in _snapshot_numbers(draft_text):
        if _value_re(num).search(orig_text):
            continue
        if any(_value_re(num).search(cv) for cv in claimed_values):
            continue
        if outputs_text and _value_re(num).search(outputs_text):
            continue
        rejects.append(f"快照数值 {num} 无溯源（非原文值、无有效 Claim、亦不在本叶探测输出）")
    return rejects


def _check_snap_rows(orig: str, new: str) -> list[str]:
    """快照旧行 append-only（T4 纪律机械化）：原快照节数据行（| 与 "- " 开头）须逐字保留。"""
    new_lines = {l.rstrip() for l in new.splitlines()}
    rejects = []
    for _header, body in _snap_blocks(orig):
        for ln in body:
            s = ln.rstrip()
            if s and (s.startswith("|") or s.startswith("- ")) and s not in new_lines:
                rejects.append(f"快照旧行须逐字保留（追加新行，禁止删改旧行）：{s[:40]}")
    return rejects


def _check_snap_section_headers(orig: str, new: str) -> list[str]:
    """T8 快照节头白名单：草稿中的快照类节头（## 快照/历史实测/当前环境实测）必须逐字来自原文
    ——禁止另建新名快照节（rebuild needs_human 主导模式"## 快照（复测）"占 10/15 的机械根治）；
    同名续写块（在既有节后追加同头内容）不受限，内容由 _check_snap_format/_check_snap_rows 把关。"""
    orig_heads = {ln.strip() for ln in orig.splitlines()
                  if ln.startswith("## ") and _SNAP_SEC_RE.search(ln)}
    rejects = []
    for ln in new.splitlines():
        if ln.startswith("## ") and _SNAP_SEC_RE.search(ln) and ln.strip() not in orig_heads:
            rejects.append(f"新增快照节头（须在既有快照节内追加，禁止另建新节）：{ln.strip()[:40]}")
    return rejects


def _check_snap_format(orig: str, new: str) -> list[str]:
    orig_blocks = {"\n".join([h, *b]) for h, b in _snap_blocks(orig)}
    rejects = []
    for header, body in _snap_blocks(new):
        block = "\n".join([header, *body])
        if block in orig_blocks:
            continue
        if "快照日期：" not in block:
            rejects.append(f"快照块缺快照日期行：{header[:30]}")
        if "勿作现状" not in block:
            rejects.append(f"快照块缺“勿作现状”标注：{header[:30]}")
    return rejects


def _check_header_verify_line(orig: str, new: str) -> list[str]:
    orig_lines = set(orig.splitlines())
    for ln in new.splitlines():
        if ln.startswith("验证：") and ln not in orig_lines and not _VERIFY_LINE_RE.match(ln):
            return [f"验证行格式非法：{ln[:40]}"]
    return []


def _first_level(index: TreeIndex) -> set[str]:
    return {p.split("/")[0] for p in index.paths}


def _siblings(index: TreeIndex, parent: str) -> set[str]:
    return {p.rsplit("/", 1)[1] for p in index.paths if "/" in p and p.rsplit("/", 1)[0] == parent}


def _check_new_node(index: TreeIndex, d: DraftEdit, first_level: set[str],
                    path_drafts: dict[str, list[DraftEdit]]) -> list[str]:
    rejects = []
    segs = d.path.split("/")
    if len(segs) < 2:
        rejects.append(f"N1 一级节点冻结：{d.path}（不增、不减、不改名）")
        return rejects
    if segs[0] not in first_level:
        rejects.append(f"N1 挂载越界：一级节点 {segs[0]} 不存在")
    parent = "/".join(segs[:-1])
    if parent not in index.paths:
        rejects.append(f"N1 父节点不在索引：{parent}")
    name = segs[-1]
    if not name.strip() or "/" in name:
        rejects.append(f"N3 节点名非法：{name!r}")
    else:
        dup = next((s for s in _siblings(index, parent)
                    if _nospace(s) == _nospace(name)), None)
        if dup:
            rejects.append(f"N3 与既有兄弟重名：{name} ≈ {dup}")
    if d.file == "README.md":
        for need in ("定位：", "来源：实测", "验证："):
            if not any(ln.startswith(need) for ln in d.new_text.splitlines()):
                rejects.append(f"N2 README 头部证据链缺“{need}”字段")
        v = next((ln for ln in d.new_text.splitlines() if ln.startswith("验证：")), None)
        if v and not _VERIFY_LINE_RE.match(v):
            rejects.append(f"N2 验证行格式非法：{v[:40]}")
    else:
        info = _parse_keys(d.new_text)
        for f in KEYS_MANDATORY:
            val = info.get(f)
            if not val or (isinstance(val, list) and not val):
                rejects.append(f"N2/W3② keys.md 字段“{f}:”缺失或为空")
    pds = path_drafts.get(parent, [])
    if pds:
        child_ok = any(name in pd.new_text for pd in pds if pd.file == "README.md")
        if not child_ok:
            rejects.append(f"N5 父节点草稿未在子节点清单登记：{parent}")
    else:
        rejects.append(f"N5 缺父节点 README 草稿：{parent}（须同步“## 子节点”清单）")
    return rejects


def verify(
    index: TreeIndex,
    drafts: list[DraftEdit],
    probes: list[ProbeResult],
    findings: list[NodeFinding] | None = None,
    *,
    new_node_quota: int = 16,
) -> list[VerifyReport]:
    findings = findings or []
    findings_by_path: dict[str, list[NodeFinding]] = {}
    for f in findings:
        findings_by_path.setdefault(f.path, []).append(f)
    probe_by_cmd: dict[str, ProbeResult] = {}
    probes_by_path: dict[str, list[ProbeResult]] = {}
    for p in probes:
        probe_by_cmd.setdefault(p.cmd, p)
        probes_by_path.setdefault(p.path, []).append(p)
    probe_ok = {p.cmd for p in probes if p.status == "ok" and p.exit == 0}
    probe_all = {p.cmd for p in probes}
    first_level = _first_level(index)

    new_paths = [d.path for d in drafts if d.path not in index.paths]
    new_node_paths: list[str] = []
    for p in new_paths:
        if p not in new_node_paths:
            new_node_paths.append(p)
    over_quota = set(new_node_paths[new_node_quota:])
    path_drafts: dict[str, list[DraftEdit]] = {}
    for d in drafts:
        path_drafts.setdefault(d.path, []).append(d)

    reports: list[VerifyReport] = []
    for d in drafts:
        w1r, w2r, w3r = [], [], []
        is_new = d.path not in index.paths

        if d.path in over_quota:
            w3r.append(f"N6 超配额：新增节点 {d.path} 超出 {new_node_quota} 上限，降级为建议清单")
        elif is_new:
            w3r.extend(_check_new_node(index, d, first_level, path_drafts))
        else:
            if d.file == "keys.md":
                w3r.append("既有节点 keys.md 不产草稿（D-T4/R2：keys 策展只入建议报告）")
            else:
                orig_path = index.root / d.path / "README.md"
                orig = _read(orig_path) if orig_path.is_file() else ""
                anchors = _anchors(findings_by_path.get(d.path, []))
                has_new_children = any(nc.startswith(d.path + "/") for nc in new_node_paths)
                free, allow_tail = _free_lines(orig, anchors, has_new_children)
                if orig:
                    w3r.extend(_check_w3_5(orig, d.new_text, free, allow_tail))
                    w3r.extend(_check_snap_format(orig, d.new_text))
                    w3r.extend(_check_snap_rows(orig, d.new_text))
                    w3r.extend(_check_snap_section_headers(orig, d.new_text))
                    w3r.extend(_check_header_verify_line(orig, d.new_text))
                outputs_text = "\n".join(
                    _read(Path(p.out_path)) for p in probes_by_path.get(d.path, []))
                w2r.extend(_check_w2(probe_by_cmd, d.claims, d.new_text,
                                     orig if orig else "", outputs_text))
                orig_cmds = set(extract_commands(orig, require_bins=False)) if orig else set()
                w1r.extend(_check_w1(orig_cmds, probe_ok, probe_all,
                                     extract_commands(d.new_text, require_bins=False)))

        if is_new and d.path not in over_quota:
            w2r.extend(_check_w2(probe_by_cmd, d.claims, d.new_text, ""))
            w1r.extend(_check_w1(set(), probe_ok, probe_all, extract_commands(d.new_text, require_bins=False)))

        gates = {"W1": GateResult(passed=not w1r, rejects=w1r),
                 "W2": GateResult(passed=not w2r, rejects=w2r),
                 "W3": GateResult(passed=not w3r, rejects=w3r)}
        reports.append(VerifyReport(
            path=d.path, passed=not (w1r or w2r or w3r), gates=gates,
            rejects=w1r + w2r + w3r))
    return reports
