"""S2 适配知识源（详设 §5.4 知识源层级 ②③⑤ 的机械侧）。

man 条目化提取（大命令按旗标/子命令下钻，材料帽内截断）；
/usr/share/doc 选读（仅文本类：README.gentoo*，HTML 不喂）；
运行态值（Python 直读系统状态，零子进程）。
缓存建于 /tmp（与 embedding 缓存同策略：boot 生命周期，不新增持久写点）。
"""
import bz2
import glob
import getpass
import os
import re
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path

from . import config

CACHE_DIR = Path(tempfile.gettempdir()) / "mysysinfo-ksources"
_SECTION = re.compile(r"^[A-Z][A-Z \-]{3,}$")
_OPT_LINE = re.compile(r"^\s{0,7}(-[\w],\s)?-{1,2}[\w=-]+")
_BLOCK_CAP = 1200
_SYNOPSIS_CAP = 400


def _chars(tokens: int) -> int:
    return tokens * 4


def man_text(name: str) -> str | None:
    cache = CACHE_DIR / f"man-{name}.txt"
    if cache.is_file():
        try:
            return cache.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
    if not shutil.which("man") or not shutil.which(name):
        return None
    try:
        r = subprocess.run(
            ["man", "-P", "cat", name],
            capture_output=True, text=True, timeout=10,
            env={**os.environ, "LC_ALL": "C", "LANG": "C"},
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        cache.write_text(r.stdout, encoding="utf-8")
    except OSError:
        pass
    return r.stdout


def man_entries(name: str, tokens: list[str]) -> str:
    """按 tokens（旗标/子命令）条目化提取，SYNOPSIS 打头，材料帽内截断。"""
    text = man_text(name)
    if not text:
        return ""
    cap = _chars(config.S2_MAT_TOK)
    lines = text.splitlines()
    out: list[str] = []
    m = re.search(r"^SYNOPSIS\s*$", text, re.M)
    if m:
        tail = text[m.end():m.end() + _SYNOPSIS_CAP * 2]
        end = _SECTION.search(tail.split("\n", 1)[-1] if tail else "")
        synopsis = tail[:end.start()] if end else tail
        out.append("SYNOPSIS: " + " ".join(synopsis.split())[:_SYNOPSIS_CAP])
    used: set[int] = set()
    for tok in tokens:
        if not tok:
            continue
        tok_re = re.compile(rf"(?<![\w-]){re.escape(tok)}\b")
        for i, ln in enumerate(lines):
            if i in used or not tok_re.search(ln):
                continue
            block: list[str] = []
            j = i
            while j < len(lines) and len("\n".join(block)) < _BLOCK_CAP:
                if j > i and (_OPT_LINE.match(lines[j]) or _SECTION.match(lines[j].strip())):
                    break
                block.append(lines[j])
                j += 1
            b = " ".join(" ".join(block).split())
            if b:
                out.append(b[:_BLOCK_CAP])
                used.update(range(i, j))
            break
        if sum(len(x) for x in out) >= cap:
            break
    return "\n\n".join(out)[:cap]


def _pkg_of_bin(exe: str) -> str | None:
    cache = CACHE_DIR / f"pkg-{os.path.basename(exe)}.txt"
    if cache.is_file():
        v = cache.read_text(encoding="utf-8").strip()
        return v or None
    if not shutil.which("equery"):
        return None
    try:
        r = subprocess.run(["equery", "-q", "belongs", exe], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"([\w-]+/[\w.-]+?)(?::\d+\.\d+)?(?:-r\d+)?(?:-\d[^/\s]*)?\s*$", r.stdout.strip())
    pkg = m.group(1) if m else ""
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache.write_text(pkg, encoding="utf-8")
    except OSError:
        pass
    return pkg or None


def doc_gentoo(name: str) -> str:
    """tier-3：发行版注记（仅文本，HTML 不喂），材料帽内截断。"""
    exe = shutil.which(name)
    if not exe:
        return ""
    pkg = _pkg_of_bin(exe)
    if not pkg:
        return ""
    base = pkg.split("/", 1)[1]
    cap = _chars(config.S2_DOC_TOK)
    chunks: list[str] = []
    for pat in (f"/usr/share/doc/{base}*/README.gentoo*", f"/usr/share/doc/{pkg}*/README.gentoo*"):
        for f in sorted(glob.glob(pat)):
            try:
                if f.endswith(".bz2"):
                    with bz2.open(f, "rt", encoding="utf-8", errors="replace") as fh:
                        chunks.append(fh.read())
                else:
                    chunks.append(Path(f).read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            if sum(len(c) for c in chunks) >= cap:
                break
    return "\n---\n".join(chunks)[:cap]


def runtime_values() -> dict[str, str]:
    """tier-5 运行态值：Python 直读，零子进程。"""
    vals: dict[str, str] = {}
    try:
        ifaces = sorted(os.listdir("/sys/class/net"))
        if ifaces:
            vals["网络接口名"] = " ".join(ifaces)
    except OSError:
        pass
    try:
        vals["主机名"] = socket.gethostname()
    except OSError:
        pass
    try:
        vals["当前用户"] = getpass.getuser()
    except Exception:
        pass
    try:
        vals["内核版本"] = os.uname().release
    except Exception:
        pass
    try:
        blocks = sorted(os.listdir("/sys/block"))
        if blocks:
            vals["块设备"] = " ".join(f"/dev/{b}" for b in blocks)
    except OSError:
        pass
    return vals


# ═══════════════════════════════════════════════════════════════════
# L2 值域表提取（v2.7 §5.4.5，阶段一）
# ═══════════════════════════════════════════════════════════════════

_HELP_CACHE = Path(tempfile.gettempdir()) / "mysysinfo-ksources"


def help_text(name: str) -> str | None:
    """运行 `<bin> --help`，缓存输出。多数工具 --help 返回 exit 0~2 均可接受。"""
    cache = _HELP_CACHE / f"help-{name}.txt"
    if cache.is_file():
        try:
            return cache.read_text(encoding="utf-8", errors="replace") or None
        except OSError:
            return None
    exe = shutil.which(name)
    if not exe:
        return None
    try:
        r = subprocess.run(
            [name, "--help"], capture_output=True, text=True, timeout=5,
            env={**os.environ, "LC_ALL": "C"},
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = (r.stdout or "") + (r.stderr or "")
    if not out.strip() or len(out) > 8192:
        return None
    _HELP_CACHE.mkdir(parents=True, exist_ok=True)
    try:
        cache.write_text(out[:8192], encoding="utf-8")
    except OSError:
        pass
    return out[:8192]


# 值域提取正则族：
_P_PIPE_VALS = re.compile(r"(\w[\w-]*)\s*[:=]?\s*(\{[^}]+\})", re.M)       # flag={v1|v2|...}
_P_LSBLK_COLS = re.compile(r"^Available output columns:\s*\n((?:\s+\S+.*\n?)+)", re.M | re.I)
_P_SORT_KEYS = re.compile(r"^sort\s+by[:\s]+((?:[%\w][%\w\s,]*))", re.M | re.I)
_P_SS_STATES = re.compile(r"TCP-STATES\s*:=\s*\{(.+)\}", re.M)
_P_UNIT_TYPES = re.compile(r"^Available unit types:\s*\n((?:\w+\s*\n)+)", re.M | re.I)
_P_STD_FMT = re.compile(r"^ +(%\w+|[a-z_]+) +[A-Z%]", re.M)                # man 标准格式列


def _extract_pipe_values(text: str) -> dict[str, list[str]]:
    """从 {v1|v2|...} 语法提取（ss --help 的 STATE-FILTER 形态）。"""
    domains: dict[str, list[str]] = {}
    for m in _P_PIPE_VALS.finditer(text):
        key, raw = m.group(1), m.group(2)
        vals = [v.strip() for v in raw.strip("{}").split("|") if v.strip()]
        vals = [v for v in vals if not v.startswith("<") and "{" not in v]
        if len(vals) >= 2 and key not in domains:
            domains[key] = vals[:30]
    return domains


def _extract_lsblk_columns(text: str) -> dict[str, list[str]]:
    """lsblk --help 的 'Available output columns:' 列表。"""
    m = _P_LSBLK_COLS.search(text)
    if not m:
        return {}
    cols = [ln.split()[0] for ln in m.group(1).splitlines() if ln.strip()]
    return {"-o": cols} if len(cols) >= 5 else {}


def _extract_ps_sort_keys(man: str) -> dict[str, list[str]]:
    """man ps 的标准格式说明符节（Code 列）——排序/输出共用取值域。"""
    # 找到 STANDARD FORMAT SPECIFIERS 到 OBSOLETE 之间的表
    start = re.search(r"^STANDARD FORMAT SPECIFIERS\s*$", man, re.M)
    if not start:
        return {}
    end = re.search(r"^OBSOLETE\s|^AIX\s", man[start.end():], re.M)
    section = man[start.end():start.end() + (end.start() if end else 20000)]
    keys = _P_STD_FMT.findall(section)
    keys = sorted(set(k for k in keys if len(k) >= 2 and not k.isupper()))
    # 保留 %cpu/%mem 等带 % 前缀的 + 纯小写的
    return {"--sort": keys, "-o": keys} if len(keys) >= 10 else {}


def _extract_ss_states(help_out: str) -> dict[str, list[str]]:
    """ss --help 的 TCP-STATES := {established|...} 形态。"""
    m = _P_SS_STATES.search(help_out)
    if not m:
        return {}
    raw = m.group(1)
    states = [s.strip() for s in raw.split("|") if s.strip()]
    states = [s for s in states if "-" not in s or s in
              ("time-wait", "close-wait", "last-ack", "fin-wait-1", "fin-wait-2", "syn-sent", "syn-recv")]
    return {"state": states} if len(states) >= 3 else {}


def _extract_unit_types(text: str) -> dict[str, list[str]]:
    """systemctl -t help 的 'Available unit types:' 列表。"""
    m = _P_UNIT_TYPES.search(text)
    if not m:
        return {}
    types = [ln.strip() for ln in m.group(1).splitlines() if ln.strip()]
    return {"-t": types, "--type": types} if len(types) >= 3 else {}


def value_domains(name: str) -> dict[str, list[str]]:
    """L2 值域表提取（v2.7 §5.4.5 阶段一）。

    双源：--help 输出 + man 页（SYNOPSIS/OPTIONS 段）。
    返回 {flag/子命令: [合法值]}——L1 enum 构建与 L4 校验的权威数据源。
    提取失败返回 {}（S2 走自由文本降级路径）。
    """
    domains: dict[str, list[str]] = {}
    h = help_text(name) or ""
    man = man_text(name) or ""

    # 通用管道值提取（覆盖 ss 的 STATE-FILTER 形态等）
    for k, v in _extract_pipe_values(h + "\n" + man).items():
        domains.setdefault(k, v)

    # 工具特定模式
    if name == "lsblk":
        # lsblk --list-columns 是独立子命令
        cols_cache = _HELP_CACHE / "cols-lsblk.txt"
        cols_text = ""
        if cols_cache.is_file():
            cols_text = cols_cache.read_text(encoding="utf-8", errors="replace")
        else:
            try:
                r = subprocess.run(["lsblk", "--list-columns"],
                                   capture_output=True, text=True, timeout=5,
                                   env={**os.environ, "LC_ALL": "C", "LANG": "C"})
                cols_text = r.stdout or ""
                _HELP_CACHE.mkdir(parents=True, exist_ok=True)
                cols_cache.write_text(cols_text, encoding="utf-8")
            except (OSError, subprocess.TimeoutExpired):
                pass
        if cols_text:
            cols = [ln.strip().split()[0] for ln in cols_text.splitlines()
                    if ln.strip() and ln.strip()[0].isupper()]
            if len(cols) >= 5:
                domains["-o"] = cols
                domains["--output"] = cols
    elif name == "ps":
        domains.update(_extract_ps_sort_keys(man))
    elif name == "ss":
        domains.update(_extract_ss_states(h))
    elif name == "systemctl":
        # systemctl -t help 产出
        cache = _HELP_CACHE / f"types-{name}.txt"
        types_text = ""
        if cache.is_file():
            types_text = cache.read_text(encoding="utf-8", errors="replace")
        else:
            try:
                r = subprocess.run(["systemctl", "list-units", "-t", "help"],
                                   capture_output=True, text=True, timeout=5,
                                   env={**os.environ, "LC_ALL": "C"})
                types_text = r.stdout or ""
                _HELP_CACHE.mkdir(parents=True, exist_ok=True)
                cache.write_text(types_text, encoding="utf-8")
            except (OSError, subprocess.TimeoutExpired):
                pass
        domains.update(_extract_unit_types(types_text))

    return domains


def format_domains(domains: dict[str, list[str]], limit_per_flag: int = 20) -> str:
    """L2 行式值域材料——S2 prompt 尾部的许可清单（«» 标记）+ L1 enum 构建源。"""
    if not domains:
        return ""
    lines = []
    for flag, vals in sorted(domains.items()):
        shown = vals[:limit_per_flag]
        more = f"…(+{len(vals) - limit_per_flag})" if len(vals) > limit_per_flag else ""
        lines.append(f"«{flag}»: {' | '.join(shown)}{more}")
    return "\n".join(lines)
