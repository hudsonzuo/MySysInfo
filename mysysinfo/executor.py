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
REDIR_OP = re.compile(r"^(>|>>|>&|&>|<>|<<|>\||&>>)$")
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


def _check_argv(bin_name: str, args: list[str]) -> tuple[bool, str]:
    """单段字段级检查（name/args 直查；static_check 与 check_tool 共用同一规则源）。"""
    if bin_name in config.DENY_BINS:
        return False, f"禁用命令 {bin_name}"
    if bin_name in config.DENY_EXEC_BINS:
        return False, f"禁用解释器/多路复用器 {bin_name}（防内联不可见载荷）"
    if any(bin_name.startswith(p) for p in config.DENY_BIN_PREFIXES):
        return False, f"禁用命令 {bin_name}"
    if bin_name == "systemctl":
        sub = next((a for a in args if not a.startswith("-")), "")
        if not sub:
            for a in args:
                cand = a.lstrip("-")
                if cand and any(cand == s or cand.startswith(s) for s in config.SYSTEMCTL_READ_SUBCMDS):
                    sub = cand
                    break
        if not any(sub == s or sub.startswith(s) for s in config.SYSTEMCTL_READ_SUBCMDS):
            return False, f"systemctl 仅允许只读子命令（{sub}）"
    if bin_name in config.CTL_READ_SUBCMDS:
        sub = next((a for a in args if not a.startswith("-")), "")
        if sub and not any(sub == s or sub.startswith(s) for s in config.CTL_READ_SUBCMDS[bin_name]):
            return False, f"{bin_name} 仅允许只读子命令（{sub}）"
    if bin_name in config.SUBCMD_READONLY:
        allowed = config.SUBCMD_READONLY[bin_name]
        if not any(a in allowed for a in args):
            return False, f"{bin_name} 仅允许只读参数（{'/'.join(allowed)}）"
    if bin_name in config.NET_READONLY_BINS:
        writes = config.NET_WRITE_TOKENS[bin_name]
        hit = next((a for a in args if a in writes), None)
        if hit:
            return False, f"{bin_name} 仅允许只读子命令（写动词 {hit!r} 被拒）"
    if bin_name in ("sed", "awk") and any(a in config.INPLACE_FLAGS for a in args):
        return False, f"{bin_name} 禁止就地修改"
    if bin_name == "find" and any(a in config.FIND_DENY_ARGS for a in args):
        return False, "find 禁止 -delete/-exec"
    # D3 缺陷（1122）：cat 族对目录参数必然报错，静态拦截
    if bin_name in ("cat", "head", "tail", "zcat", "grep", "file", "wc"):
        for a in args:
            if a.startswith("/") and os.path.isdir(a):
                return False, f"路径 {a} 是目录（应为具体文件）"
    # O5 缺陷（1122 第二轮）：ping 有目标但无 -c/-w → 无限跑必超时
    if bin_name == "ping" and args and not any(
            a.startswith(("-c", "-w", "-W", "--count")) for a in args):
        return False, "ping 须带 -c 或 -w 限定次数/时限（防无限跑）"
    # D-Q 烟测实证（2026-12-13）：journalctl 的 vacuum/rotate 族为写操作（删除旧日志），
    # 弱策展裸名 + S2 从 man EXAMPLES 适配出 --vacuum-time 曾穿透只读门
    if bin_name == "journalctl" and any(
            a.startswith(("--vacuum", "--rotate", "--flush", "--sync")) for a in args):
        return False, "journalctl 禁止维护参数（vacuum/rotate/flush/sync 均有写副作用）"
    return True, ""


def check_tool(tool) -> tuple[bool, str]:
    """Tool 段列表字段级检查（§5.3/T6）：name/args 直查，无需字符串解析。"""
    for seg in tool.segs:
        ok, reason = _check_argv(seg.name, list(seg.args))
        if not ok:
            return False, reason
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
        ok, reason = _check_argv(bin_name, argv[1:])
        if not ok:
            return False, reason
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


def run_tool(tool, purpose: str = "", *, timeout_s: float | None = None,
             cap: int | None = None) -> ExecResult:
    """T7 argv 直执行：segs→Popen 链接管道，bash 退场（§5.3/§6.2 绕过面根治）。

    discard 映射：""≡"2>&1"=合并（I4）；"2>/dev/null"=stderr 丢弃；">/dev/null"=stdout 丢弃。
    归因：exit_code 取末段；超时逐段 kill。
    """
    miss = [s.name for s in tool.segs if not shutil.which(s.name)]
    if miss:
        names = ",".join(miss)
        print(f"【求助】请管理员考虑安装 {names}，用途：{purpose or tool.cmd}", flush=True)
        return ExecResult(cmd=tool.cmd, purpose=purpose, status="missing", missing_bin=names,
                          output=f"工具未安装：{names}")
    ok, reason = check_tool(tool)
    if not ok:
        return ExecResult(cmd=tool.cmd, purpose=purpose, status="blocked", output=reason)
    timeout_s = timeout_s if timeout_s is not None else config.CMD_TIMEOUT_S
    cap = config.CMD_OUTPUT_CAP if cap is None else cap
    t0 = time.monotonic()
    procs: list[subprocess.Popen] = []
    prev_stdout = None
    try:
        for i, seg in enumerate(tool.segs):
            exe = shutil.which(seg.name)
            last = i == len(tool.segs) - 1
            stdout = subprocess.DEVNULL if (last and tool.discard == ">/dev/null") else subprocess.PIPE
            stderr = subprocess.DEVNULL if tool.discard == "2>/dev/null" else subprocess.STDOUT
            p = subprocess.Popen([exe, *seg.args], stdin=prev_stdout, stdout=stdout,
                                 stderr=stderr, env={**os.environ, **tool.env},
                                 text=True, errors="replace")
            if prev_stdout is not None:
                prev_stdout.close()
            procs.append(p)
            prev_stdout = p.stdout
        out, _ = procs[-1].communicate(timeout=timeout_s)
        for p in procs[:-1]:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
    except subprocess.TimeoutExpired:
        for p in procs:
            try:
                os.kill(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        for p in procs:
            try:
                p.communicate(timeout=2)
            except Exception:
                p.kill()
        return ExecResult(cmd=tool.cmd, purpose=purpose, status="timeout",
                          duration_ms=int((time.monotonic() - t0) * 1000),
                          output=f"执行超时（>{timeout_s}s），已终止")
    duration_ms = int((time.monotonic() - t0) * 1000)
    out = out or ""
    truncated = len(out) > cap
    if truncated:
        out = out[:cap]
    rc = procs[-1].returncode
    if rc == 126:
        return ExecResult(cmd=tool.cmd, purpose=purpose, status="denied",
                          exit_code=rc, duration_ms=duration_ms,
                          output=out or "无执行权限", truncated=truncated)
    if rc == 127:
        return ExecResult(cmd=tool.cmd, purpose=purpose, status="missing",
                          exit_code=rc, duration_ms=duration_ms,
                          output=out or "命令未找到", truncated=truncated)
    return ExecResult(cmd=tool.cmd, purpose=purpose, status="ok", exit_code=rc,
                      duration_ms=duration_ms, output=out, truncated=truncated)


def run_all(cmds, debug: bool | None = None) -> list[ExecResult]:
    results = []
    for c in cmds:
        tool = getattr(c, "tool", None)
        if config.PIPE_EXEC and tool is not None:
            results.append(run_tool(tool, c.purpose))
        else:
            results.append(run(c.cmd, c.purpose, debug=debug))
    return results
