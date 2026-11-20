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
