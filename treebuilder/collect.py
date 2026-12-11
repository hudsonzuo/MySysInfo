"""TreeBuilder S1 采集（详设-TreeBuilder §4.1）。

命令提取两源（"仅取"边界）：再验证命令行 + 正文围栏块裸命令行（样例输出块除外）；
过滤正则自 planner README 导入器平移——§1.3 复用边界禁 import U/P/C（planner 属 P）；
执行复用 executor.run（继承黑名单/超时/截断/求助打印）；
实测输出落 probes/<日期>/<路径__串>/NN.out——W2 溯源的唯一直实来源。
"""
import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

from mysysinfo import executor
from mysysinfo.executor import ExecResult, _tokenize
from mysysinfo.treeindex import TreeIndex, _REVERIFY_LINE_RE, _fence_spans

from .contract import ProbeResult

PROBES_ROOT = Path.home() / ".local" / "share" / "treebuilder" / "probes"
CMD_CAP = 16

_INTERACTIVE_BINS = frozenset({"top", "htop", "slabtop", "watch", "less", "more"})
_PROMPT_PREFIX = re.compile(r"^[$#]\s+")

_TRAIL_COMMENT = re.compile(r"\s+#\s.*$")
_CMDISH = re.compile(r"^[A-Za-z][\w.-]*([ =]|$)")
_KV_ONLY = re.compile(r"^[A-Za-z_][\w.\-]*=[^\s]*$")
_PAM_LINE_RE = re.compile(
    r"^(auth|account|session|password)\s+(\S*pam_[\w.-]+\.so|required|requisite|optional|sufficient|include|substack|[-\[])"
    r"|^(requisite|required|optional|sufficient|try_first_pass|use_first_pass|nullok|no_pass|use_authtok|set_loginuid|likeauth|broken_shadow)\b")


def _fence_bodies(lines: list[str]) -> list[list[str]]:
    bodies = []
    for s, e in _fence_spans(lines):
        j = s - 1
        while j >= 0 and not lines[j].strip():
            j -= 1
        if j >= 0 and "样例输出" in lines[j]:
            continue
        bodies.append(lines[s + 1:e])
    return bodies


_ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][\w.\-]*=")


def _interactive(line: str) -> bool:
    toks = line.split()
    i = 0
    while i < len(toks) and _ENV_ASSIGN_RE.match(toks[i]):
        i += 1
    return i < len(toks) and toks[i] in _INTERACTIVE_BINS


def _bins_exist(line: str) -> bool:
    try:
        toks = _tokenize(line)
    except ValueError:
        return False
    segs: list[list[str]] = []
    cur: list[str] = []
    for t in toks:
        if t == "|":
            if cur:
                segs.append(cur)
                cur = []
        else:
            cur.append(t)
    if cur:
        segs.append(cur)
    for seg in segs:
        i = 0
        while i < len(seg) and _ENV_ASSIGN_RE.match(seg[i]):
            i += 1
        if i >= len(seg):
            return False
        if not shutil.which(os.path.basename(seg[i])):
            return False
    return True


def extract_commands(readme: str, limit: int = CMD_CAP, *, require_bins: bool = True) -> list[str]:
    """require_bins=False 供 S4/W1 审查用：不过滤 bin 不存在行（编造命令需可见），
    由校验侧按 _bins_exist 区分真实命令与散文。"""
    out: list[str] = []
    seen: set[str] = set()

    def _add(raw: str) -> None:
        line = _TRAIL_COMMENT.sub("", raw).strip()
        if not line or line in seen:
            return
        if not _CMDISH.match(line) or _KV_ONLY.match(line):
            return
        if _PAM_LINE_RE.match(line):
            return
        if _interactive(line):
            return
        if require_bins and not _bins_exist(line):
            return
        try:
            _tokenize(line)
        except ValueError:
            return
        seen.add(line)
        out.append(line)

    for raw in _REVERIFY_LINE_RE.findall(readme):
        _add(raw)
    for body in _fence_bodies(readme.splitlines()):
        for raw in body:
            _add(_PROMPT_PREFIX.sub("", raw))
    return out[:limit]


def _match(leaf: str, path_filter: str | None) -> bool:
    if not path_filter:
        return True
    return leaf == path_filter or leaf.startswith(path_filter + "/")


def _to_probe(path: str, cmd: str, res: ExecResult, out_file: Path, now: datetime) -> ProbeResult:
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(res.output, encoding="utf-8")
    exit_v = None if res.status in ("missing", "timeout") else res.exit_code
    return ProbeResult(path=path, cmd=cmd, exit=exit_v, status=res.status,
                       out_path=str(out_file), ran_at=now)


def collect(
    index: TreeIndex,
    path_filter: str | None = None,
    *,
    run_fn=None,
    probes_root: Path | None = None,
    now: datetime | None = None,
) -> tuple[list[ProbeResult], list[dict]]:
    run_fn = run_fn or executor.run
    probes_root = Path(probes_root) if probes_root else PROBES_ROOT
    now = now or datetime.now()
    run_dir = probes_root / now.strftime("%Y%m%d")
    probes: list[ProbeResult] = []
    skipped: list[dict] = []
    for leaf in sorted(l for l in index.leaves if _match(l, path_filter)):
        readme = (index.root / leaf / "README.md").read_text(encoding="utf-8", errors="replace")
        node_dir = run_dir / leaf.replace("/", "__")
        if node_dir.exists():
            shutil.rmtree(node_dir)
        i = 0
        for cmd in extract_commands(readme):
            i += 1
            res = run_fn(cmd, purpose=leaf)
            if res.status in ("blocked", "error"):
                skipped.append({"path": leaf, "cmd": cmd, "status": res.status, "reason": res.output})
                continue
            probes.append(_to_probe(leaf, cmd, res, node_dir / f"{i:02d}.out", now))
            if (res.status == "ok" and res.exit_code == 0 and "|" not in cmd
                    and len(res.output.splitlines()) >= 3):
                derived = f"{cmd} | wc -l"
                dres = run_fn(derived, purpose=leaf)
                if dres.status == "ok" and dres.exit_code == 0:
                    i += 1
                    probes.append(_to_probe(leaf, derived, dres, node_dir / f"{i:02d}.out", now))
                elif dres.status in ("blocked", "error"):
                    skipped.append({"path": leaf, "cmd": derived, "status": dres.status,
                                    "reason": dres.output})
    manifest = run_dir / "manifest.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(
        {"generated_at": now.isoformat(), "path_filter": path_filter,
         "probes": [p.model_dump(mode="json") for p in probes], "skipped": skipped},
        ensure_ascii=False, indent=1), encoding="utf-8")
    return probes, skipped
