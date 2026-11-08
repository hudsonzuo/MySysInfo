import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass

from . import config


def _dbg(msg: str) -> None:
    print(f"[executor] {msg}", file=sys.stderr, flush=True)

SEG_OPS = ("|", ";", "&&", "||")
REDIR_OP = re.compile(r"^(>|>>|>&|&>|<>|<<)$")
FD_NUM = re.compile(r"^&?\d+$")
SUBST_DEPTH_MAX = 5


def _scan_substitutions(cmd: str) -> tuple[str, list[str]]:
    out: list[str] = []
    inners: list[str] = []
    i = 0
    n = len(cmd)
    while i < n:
        if cmd.startswith("$((", i):
            j = cmd.find("))", i + 3)
            if j == -1:
                raise ValueError("算术替换 $(( 未闭合")
            out.append("1")
            i = j + 2
        elif cmd.startswith("$(", i):
            depth = 1
            j = i + 2
            start = j
            while j < n and depth:
                if cmd.startswith("$(", j):
                    depth += 1
                    j += 2
                elif cmd[j] == "(":
                    depth += 1
                    j += 1
                elif cmd[j] == ")":
                    depth -= 1
                    j += 1
                else:
                    j += 1
            if depth != 0:
                raise ValueError("命令替换 $( 未闭合")
            inners.append(cmd[start : j - 1])
            out.append("0")
            i = j
        elif cmd[i] == "`":
            j = cmd.find("`", i + 1)
            if j == -1:
                raise ValueError("反引号未闭合")
            inners.append(cmd[i + 1 : j])
            out.append("0")
            i = j + 1
        else:
            out.append(cmd[i])
            i += 1
    return "".join(out), inners


@dataclass
class ExecResult:
    cmd: str
    purpose: str
    status: str
    exit_code: int | None = None
    duration_ms: int = 0
    output: str = ""
    truncated: bool = False
    missing_bin: str | None = None


def _tokenize(cmd: str) -> list[str]:
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    return list(lex)


def _segments_from(toks: list[str]) -> list[list[str]]:
    segs: list[list[str]] = []
    cur: list[str] = []
    for t in toks:
        if t in SEG_OPS or t == "&":
            if cur:
                segs.append(cur)
                cur = []
        else:
            cur.append(t)
    if cur:
        segs.append(cur)
    return segs


def _segments(cmd: str) -> list[list[str]]:
    return _segments_from(_tokenize(cmd))


ENV_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def _strip_env(argv: list[str]) -> list[str]:
    i = 0
    while i < len(argv) and ENV_ASSIGN.match(argv[i]):
        i += 1
    return argv[i:]


def _check_redirects(toks: list[str]) -> tuple[bool, str]:
    n = len(toks)
    for i, t in enumerate(toks):
        if t == "&":
            return False, "禁止后台 &"
        if t == "<<":
            return False, "禁止heredoc"
        if t == "<":
            continue
        if REDIR_OP.match(t):
            target = toks[i + 1] if i + 1 < n else ""
            if target == "/dev/null":
                continue
            if t == ">&" and FD_NUM.match(target):
                continue
            return False, f"禁止重定向到文件（{t} {target}）"
    return True, ""


def static_check(cmd: str, _depth: int = 0) -> tuple[bool, str]:
    if _depth > SUBST_DEPTH_MAX:
        return False, "命令替换嵌套过深"
    for t in config.DENY_TOKENS:
        if t in cmd:
            return False, f"禁止字符/运算符 {t!r}"
    try:
        cleaned, inners = _scan_substitutions(cmd)
    except ValueError as exc:
        return False, str(exc)
    for inner in inners:
        if not inner.strip():
            continue
        ok, reason = static_check(inner, _depth + 1)
        if not ok:
            return False, f"命令替换内容被拦（{reason}）"
    try:
        toks = _tokenize(cleaned)
    except ValueError:
        return False, "引号不完整"
    ok, reason = _check_redirects(toks)
    if not ok:
        return False, reason
    for argv in _segments_from(toks):
        argv = _strip_env(argv)
        if not argv:
            continue
        bin_name = os.path.basename(argv[0])
        if bin_name in config.DENY_BINS:
            return False, f"禁用命令 {bin_name}"
        if any(bin_name.startswith(p) for p in config.DENY_BIN_PREFIXES):
            return False, f"禁用命令 {bin_name}"
        if bin_name == "systemctl":
            sub = next((a for a in argv[1:] if not a.startswith("-")), "")
            if not any(sub == s or sub.startswith(s) for s in config.SYSTEMCTL_READ_SUBCMDS):
                return False, f"systemctl 仅允许只读子命令（{sub}）"
        if bin_name in config.SUBCMD_READONLY:
            allowed = config.SUBCMD_READONLY[bin_name]
            if not any(a in allowed for a in argv[1:]):
                return False, f"{bin_name} 仅允许只读参数（{'/'.join(allowed)}）"
        if bin_name in config.NET_READONLY_BINS:
            writes = config.NET_WRITE_TOKENS[bin_name]
            hit = next((a for a in argv[1:] if a in writes), None)
            if hit:
                return False, f"{bin_name} 仅允许只读子命令（写动词 {hit!r} 被拒）"
        args = argv[1:]
        if bin_name in ("sed", "awk") and any(a in config.INPLACE_FLAGS for a in args):
            return False, f"{bin_name} 禁止就地修改"
        if bin_name == "find" and any(a in config.FIND_DENY_ARGS for a in args):
            return False, "find 禁止 -delete/-exec"
    return True, ""


def missing_bins(cmd: str) -> list[str]:
    try:
        cleaned, _ = _scan_substitutions(cmd)
        argvs = _segments(cleaned)
    except ValueError:
        return []
    miss = []
    for argv in argvs:
        argv = _strip_env(argv)
        if not argv:
            continue
        name = os.path.basename(argv[0])
        if not shutil.which(name):
            miss.append(name)
    return miss


def run(cmd: str, purpose: str = "", *, timeout_s: float | None = None, cap: int | None = None,
        debug: bool | None = None) -> ExecResult:
    debug = config.debug_on("run") if debug is None else debug
    if debug:
        _dbg(f"run: cmd={cmd!r} purpose={purpose!r} timeout_s={timeout_s} cap={cap}")
    ok, reason = static_check(cmd)
    if debug:
        _dbg(f"static_check: ok={ok} reason={reason!r}")
    if not ok:
        if debug:
            _dbg(f"-> blocked（{reason}）")
        return ExecResult(cmd=cmd, purpose=purpose, status="blocked", output=reason)

    miss = missing_bins(cmd)
    if debug:
        _dbg(f"missing_bins: {miss if miss else '无'}")
    if miss:
        names = ",".join(miss)
        print(f"【求助】请管理员考虑安装 {names}，用途：{purpose or cmd}", flush=True)
        if debug:
            _dbg(f"-> missing（{names}），已打印求助")
        return ExecResult(cmd=cmd, purpose=purpose, status="missing", missing_bin=names,
                          output=f"工具未安装：{names}")

    timeout_s = timeout_s if timeout_s is not None else config.CMD_TIMEOUT_S
    cap = config.CMD_OUTPUT_CAP if cap is None else cap
    t0 = time.monotonic()
    try:
        proc = subprocess.Popen(
            cmd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            start_new_session=True,
        )
    except Exception as exc:
        if debug:
            _dbg(f"-> spawn 失败：{exc!r}")
        return ExecResult(cmd=cmd, purpose=purpose, status="error", output=str(exc))
    if debug:
        _dbg(f"spawn: pid={proc.pid} pgid={os.getpgid(proc.pid)}")

    try:
        out, _ = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            if debug:
                _dbg(f"-> timeout（>{timeout_s}s），已 killpg")
        except (ProcessLookupError, PermissionError):
            proc.kill()
            if debug:
                _dbg("-> timeout，killpg 失败改用 kill")
        proc.communicate()
        return ExecResult(cmd=cmd, purpose=purpose, status="timeout",
                          duration_ms=int((time.monotonic() - t0) * 1000),
                          output=f"执行超时（>{timeout_s}s），已终止")

    duration_ms = int((time.monotonic() - t0) * 1000)
    out = out or ""
    truncated = len(out) > cap
    if truncated:
        out = out[:cap]
    if debug:
        _dbg(f"done: exit={proc.returncode} dur={duration_ms}ms out={len(out)}B truncated={truncated}")
    if proc.returncode == 126:
        if debug:
            _dbg("-> denied（exit 126）")
        return ExecResult(cmd=cmd, purpose=purpose, status="denied",
                          exit_code=proc.returncode, duration_ms=duration_ms,
                          output=out or "无执行权限", truncated=truncated)
    if proc.returncode == 127:
        if debug:
            _dbg("-> missing（exit 127）")
        return ExecResult(cmd=cmd, purpose=purpose, status="missing",
                          exit_code=proc.returncode, duration_ms=duration_ms,
                          output=out or "命令未找到", truncated=truncated)
    return ExecResult(cmd=cmd, purpose=purpose, status="ok", exit_code=proc.returncode,
                      duration_ms=duration_ms, output=out, truncated=truncated)


def run_all(cmds, debug: bool | None = None) -> list[ExecResult]:
    return [run(c.cmd, c.purpose, debug=debug) for c in cmds]
