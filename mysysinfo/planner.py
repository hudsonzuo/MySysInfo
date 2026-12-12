from dataclasses import dataclass, field
import os
import re
import shutil
import sys

from pydantic import BaseModel

from . import config, ksources
from .contract import INTERACTIVE_BINS, Tool, import_tools
from .executor import check_tool
from .llm import LLMError, chat_structured, make_client
from .treeindex import TreeIndex
from .understanding import PathScore


def _dbg(msg: str) -> None:
    print(f"[planner] {msg}", file=sys.stderr, flush=True)


def _nospace(s: str) -> str:
    return re.sub(r"\s+", "", s)


_VALUEISH = re.compile(r"[A-Za-z]{5,}")
_ARG_SPLIT = re.compile(r"[/=,:._|+-]")
# 通用只读子命令词（status/show/list 等）：自补出现时豁免溯源（提问常为中文对不上英文词）
_SAFE_SUBCMD_WORDS = frozenset({
    "status", "show", "list", "help", "version", "info",
    "active", "enabled", "failed", "running", "stopped",
    "users", "timers", "sessions", "sockets",
})
# O3①（1122 第二轮）：文本处理命令的"程序体"参数不是取值，不做溯源
_PAT_BINS = frozenset({"grep", "egrep", "fgrep"})  # 首个非选项参数 = PATTERN
_PROG_HINT = re.compile(r"[{]|^s/.*/.*/|^y//")     # awk 程序体 / sed 替换式


def _unsourced_args(bin_name: str, check_args: list[str], seg_args: list[str],
                    question: str, material: str,
                    runtime: dict[str, str]) -> list[str]:
    """B 缺陷（1122）溯源校验：新增参数值必须出现在材料/提问/运行态值中。

    判定口径（保守，防误伤）：
      - grep 族首个非选项参数（PATTERN）与 awk/sed 程序体豁免（O3①：文本模式非取值）；
      - 旗标（-x/--x）只查 = 后的取值部分；占位符 <..> 跳过（由 O2 拦截负责）；
      - 绝对路径：仅对读文件内容族（config.READFILE_ARG_BINS）溯源——出现在上下文
        或本机真实存在即可信（O3②：ls/stat 等探测型命令探测不存在路径是正当动作）；
      - 含 $ 的参数一律不可信（S2 规则6应已替换/删除；awk/sed 程序体除外）；
      - 其余含 ≥5 字母片段的值：任一片段命中上下文（去空白匹配）即可信
        （<5 字母的子命令/对象词如 link/addr/show 豁免，无法与材料区分）；
      - 纯数字/短值不做校验（无法与材料中的用法示例区分）。
    """
    hay = " ".join([question, material or "", " ".join(runtime.values())])
    hay_ns = _nospace(hay)
    first_nonopt = next((a for a in seg_args if not a.startswith("-")), "")
    bad: list[str] = []
    for a in check_args:
        if bin_name in ("awk", "sed") and _PROG_HINT.search(a):
            continue
        if a == first_nonopt and bin_name in _PAT_BINS:
            continue
        if "$" in a:
            bad.append(a)
            continue
        val = a
        if val.startswith("<"):
            continue
        if val.startswith("-"):
            if "=" in val:
                val = val.split("=", 1)[1]
            else:
                continue
        if not val:
            continue
        if val.startswith("/"):
            if bin_name not in config.READFILE_ARG_BINS:
                continue
            probe = val.rstrip("*")
            if val in hay or probe in hay or os.path.exists(probe):
                continue
            bad.append(a)
            continue
        if not _VALUEISH.search(val):
            continue
        # 规则 7 机械对价（v2.7 §5.4）：值含白名单对侧字段（%cpu/%mem/state 值）→ 必须溯源材料
        all_toks = _ARG_SPLIT.split(val)
        r7_toks = [t for t in all_toks if t in RULE7_FIELD_PAIRS]
        if r7_toks and not any(t in hay_ns for t in r7_toks):
            bad.append(a)
            continue
        # L4（v2.7 §5.4.5）：短词白名单化——3~4 字母 token 纳入溯源
        # 豁免：SAFE 词表（任意长度）∪ 短词且（全大写列名/非纯字母数字符号）
        toks = [t for t in all_toks if len(t) >= 3]
        if toks and not any(t in hay_ns for t in toks):
            if all(t in _SAFE_SUBCMD_WORDS
                   or (len(t) < 5 and (t.isupper() or not t.isalpha()))
                   for t in toks):
                continue
            if any(val == s or val.startswith(s) for s in config.SYSTEMCTL_READ_SUBCMDS):
                continue
            bad.append(a)
    return bad

SAME_BIN_CAP = 2
PER_README_CAP = 4
CANDIDATE_CAP = 16
_IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?:/\d{1,2})?\b")


def check_tool_fidelity(cmd: str, source: str, candidates: list[str],
                        readme: str) -> tuple[bool, str, str | None]:
    """T3 忠实度护栏（详设 §5.3 修饰白名单的执行器；2026-11-19 精细化回落）。

    readme 源：逐字导入即构造性保真，恒过；
    self 源分三种情况：
      a. S1 = 候选 + 合法参数扩展（段名不变） → 保留 S1（参数是 S2 适配的合法产出）
      b. S1 段名/管道结构变化 → 回落候选原样（真正的"私改"）
      c. 完全相同 → 回落候选（去重语义）
    示例值照抄（args 含 README 散文中的 IP 字面量）→ 拦（无回落目标）。
    """
    if source == "readme":
        return True, "", None
    for cand in candidates:
        cand_tools = import_tools(cand)
        if not cand_tools or len(cand_tools) != 1:
            continue
        ct = cand_tools[0]
        if not ct.cmd or ct.cmd not in cmd:
            continue
        s1_tools = import_tools(cmd)
        if not s1_tools or len(s1_tools) != 1:
            return True, "", ct.cmd
        st = s1_tools[0]
        cand_names = [s.name for s in ct.segs]
        s1_names = [s.name for s in st.segs]
        if s1_names != cand_names or len(st.segs) != len(ct.segs):
            return True, "", ct.cmd
        cand_has_args = any(len(s.args) > 0 for s in ct.segs)
        if not cand_has_args:
            return True, "", None
        return True, "", ct.cmd
    prose = readme
    for cand in candidates:
        prose = prose.replace(cand, "")
    for seg_arg in _IP_RE.findall(cmd):
        if seg_arg in prose or seg_arg.split("/")[0] in prose:
            return False, f"示例值照抄（IP 字面量 {seg_arg!r} 出现于 README 实测散文，取值应由适配阶段处理）", None
    return True, "", None

SYSTEM_P1 = (
    "你是Linux系统信息助手MySysInfo的工具规划模块（S1 主体规划）。"
    "输入为用户提问、知识树叶子文档（README）、该README可导入的候选命令清单（编号）。"
    "输出JSON：picks为选中的命令行列表，每条含cmd_line与purpose(一句话用途)。\n"
    "纪律：\n"
    "1. cmd_line 优先【逐字复制】候选清单中的行——含其管道、参数、环境前缀，一字不改；"
    "优先选择「⇦上下文」与提问直接对口的候选（问打印机→打印类，问蓝牙→蓝牙类）；"
    "候选清单外的自补命令至多1条，且必须为完整命令行"
    "（可用管道与丢弃式重定向；禁止 && 、分号、重定向到文件、后台&、命令替换$()、$变量引用）；\n"
    "2. 只选只读查询命令；提问为'怎么改/如何配置'等方法论时只选查看现状的命令；\n"
    "3. 每份README最多4条，按对回答提问的信息价值排序，宁缺毋滥；"
    "所选命令的输出必须直接包含提问所求的数值或清单本身"
    "（如问enabled数量须选能列出enabled状态的命令而非active；问定时任务须选能列出timer的命令；问运行时长须选uptime类而非启动耗时分析）；\n"
    "4. 命令中的占位符（如 <设备名>）与本机示例值一律原样保留，不要自行替换——由后续适配阶段处理；"
    "路径参数须指向文件而非目录（cat /etc/systemd 是目录会报错，应写完整文件路径）；\n"
    "5. 仅当提问属概念/方法论解释、或候选与提问确实无关时才留空；"
    "只要候选中有能直接回答提问的命令，必须至少选一条；\n"
    "输出示例：\n"
    '{"picks":[{"cmd_line":"LC_ALL=C lscpu | grep Model","purpose":"CPU型号"}]}'
)

_SPAN_RE = re.compile(r"`([^`\n]+)`")
_CMDISH = re.compile(r"^[A-Za-z][\w.-]*([ =]|$)")
_KV_ONLY = re.compile(r"^[A-Za-z_][\w.\-]*=[^\s]*$")


class Pick(BaseModel):
    cmd_line: str
    purpose: str = ""


class S1PlanOut(BaseModel):
    picks: list[Pick] = []


class S2Pick(BaseModel):
    idx: int
    cmd_line: str
    field_choices: dict[str, str] = {}  # L1（v2.7）：enum 约束的字段选择（解码级强制）


class S2Out(BaseModel):
    picks: list[S2Pick] = []


SYSTEM_S2 = (
    "你是Linux系统信息助手MySysInfo的命令适配模块（S2）。"
    "输入为用户提问、S1 产出的待审查命令（含序号）、参考资料（man 条目/发行版注记）、"
    "运行态值表、缺失工具清单。\n"
    "任务：逐条审查并适配，保障每条命令参数正确（语法完整 + 对口提问维度）、可直接执行。"
    "允许的适配动作（封闭集合）：\n"
    "1. 参数为空的命令：根据参考资料（man）补全必需参数（如裸 sysctl → sysctl vm.swappiness）；\n"
    "2. <占位符> 用运行态值表中匹配的值替换（表中无匹配值则原样保留占位符）；\n"
    "3. 交互命令补批量参数（如 top -b -n 1、slabtop -o once）；"
    "提问涉及进程总数/全系统进程时 ps 须补 -e（如 ps -e --no-headers）；"
    "提问涉及运行时长/开机多久时优先 uptime 或 cat /proc/uptime（uptime 值为秒）；\n"
    "4. 缺失工具清单中的命令可整条替换为等价只读命令；\n"
    "5. 可加 LC_ALL=C 环境前缀与丢弃式重定向（2>/dev/null 等）；\n"
    "6. 含 $ 变量的参数（如 '$HOME'、'$XDG_SESSION_ID'）：若运行态值表有对应值则替换，"
    "否则删除该参数或将整条命令标记为不可执行（返回空 cmd_line）；\n"
    "7. 维度对口修正（窄白名单）：提问与命令的排序/状态字段维度错口时，"
    "按参考资料值域替换对侧值——仅限 {%cpu↔%mem}（ps --sort，CPU↔内存）与 "
    "{established↔time-wait}（ss state，活动↔等待），且替换值必须逐字出现在参考资料中。\n"
    "纪律：参数已完整正确的命令保持原样输出（cmd_line 与输入相同）；"
    "除上述七类外不得有任何改动；不得使用参考资料与运行态值之外的取值"
    "（输出中每个参数值必须能在参考资料/运行态值表中找到原词，否则宁可返回空 cmd_line）。\n"
    "材料末尾的「可用参数值提示」段（«»标记）是参数取值的许可清单。\n"
    "裸命令补参示例：\n"
    "输入: 待适配: 1. sysctl  提问: swappiness参数  材料: SYNOPSIS: sysctl [options] variable[=value]\n"
    "输出: {\"picks\":[{\"idx\":1,\"cmd_line\":\"sysctl vm.swappiness\"}]}\n"
    "输入: 待适配: 1. ip  提问: 本机IP地址  材料: EXAMPLES: ip addr Shows addresses\n"
    "输出: {\"picks\":[{\"idx\":1,\"cmd_line\":\"ip -br addr\"}]}\n"
    "维度对口修正示例（规则7）：\n"
    "输入: 待适配: 1. ps aux --sort=-%cpu | head -n 5  提问: 哪个程序最占内存  "
    "材料: ps 手册值域含«--sort=-%mem»排序选项\n"
    "输出: {\"picks\":[{\"idx\":1,\"cmd_line\":\"ps aux --sort=-%mem | head -n 5\"}]}\n"
    "编造拒答反例（重要——值不可溯源时必须拒绝）：\n"
    "输入: 待适配: 1. grep -c '未分配' /proc/meminfo  提问: 内存可用量  "
    "材料: SYNOPSIS: grep [OPTIONS] PATTERN [FILE]（无'未分配'相关条目与取值）\n"
    "输出: {\"picks\":[{\"idx\":1,\"cmd_line\":\"\"}]}\n"
    "输出JSON：picks 为适配后的命令列表，idx 对应输入序号，cmd_line 为完整命令行"
    "（可用管道；禁止 && 、分号、重定向到文件、后台、命令替换、$变量）。\n"
    "输出示例：\n"
    '{"picks":[{"idx":1,"cmd_line":"iw dev wlo1 link"},{"idx":2,"cmd_line":"free -h"}]}'
)

# 规则 7 白名单（v2.7 §5.4）：同 flag 取值域的维度对侧对（附实证案例）
RULE7_FIELD_PAIRS = frozenset({
    "%cpu", "%mem",          # ps --sort（C9 实证：B35/C8/B36/C9 四题同族）
    "established", "time-wait",  # ss state（B42 同族实证）
})


# ═══════════════════════════════════════════════════════════════════
# L1 选择/装配分离（v2.7 §5.4.5 阶段二）
# ═══════════════════════════════════════════════════════════════════

def _build_s2_format_schema(domains: dict[str, list[str]], cmd: str) -> dict | None:
    """L1 动态 enum schema（v2.7 §5.4.5）：为命令中出现的值域 flag 构建 enum 约束。

    仅当命令含 ≥1 个有值域的 flag 时返回修改后 schema（否则 None → 用默认）。
    field_choices 是 additive 通道：cmd_line 仍为自由文本，enum 只约束 field_choices。
    """
    cmd_flags: dict[str, list[str]] = {}
    for flag, values in domains.items():
        if not values:
            continue
        # flag 出现在命令中（--flag=value 或 flag value 形态）
        if re.search(rf"{re.escape(flag)}[=\s]", cmd):
            cmd_flags[flag] = values
    if not cmd_flags:
        return None

    schema = S2Out.model_json_schema()
    try:
        # pydantic v2 用 $ref 引用 S2Pick——需解引用到 $defs
        pick_def = schema["$defs"]["S2Pick"]
        pick_props = pick_def["properties"]
    except (KeyError, TypeError):
        return None
    enum_props = {}
    for flag, values in cmd_flags.items():
        enum_props[flag] = {"type": "string", "enum": values[:20]}
    pick_props["field_choices"] = {
        "type": "object",
        "properties": enum_props,
    }
    return schema


def _assemble_field_choices(cmd: str, choices: dict[str, str]) -> str:
    """L1 装配器（v2.7 §5.4.5）：用 field_choices 替换 cmd 中的对应 flag 值。

    两种 flag 形态：
    - --flag=value（如 --sort=-%cpu → --sort=-%mem，保留 +/- 符号）
    - flag value（如 state established → state time-wait）
    field_choices 值来自 enum（解码级保证合法），装配即确定性替换。
    """
    result = cmd
    for flag, new_val in choices.items():
        if not new_val:
            continue
        # 形态1：--flag=value
        m = re.search(rf"({re.escape(flag)})=([-+]?)(\S+)", result)
        if m and m.group(3) != new_val:
            result = result[:m.start()] + f"{m.group(1)}={m.group(2)}{new_val}" + result[m.end():]
            continue
        # 形态2：flag value（空格分隔）
        m = re.search(rf"({re.escape(flag)}\s+)(\S+)", result)
        if m and m.group(2) != new_val:
            result = result[:m.start()] + f"{m.group(1)}{new_val}" + result[m.end():]
    return result

# L2 轻量值域提示（v2.7 §5.4.5）：从材料机械提取 flag=值 形态的许可取值，«» 圈出
_VALUE_HINT_RE = re.compile(r"(?:--?[a-zA-Z][\w-]{1,}(?:=[%][\w]+|=[A-Z][A-Z_,]+)?|state\s+\w+|[a-z]+=[a-z%][\w.-]*)")
_VALUE_HINT_WORD_RE = re.compile(r"[= ][%A-Za-z][\w.-]*$")


def _value_hints(material: str, limit: int = 12) -> str:
    """L2 轻量值域表（批次2 前哨）：提取材料中的 flag/取值形态，«» 标记为许可清单。"""
    seen: list[str] = []
    for m in _VALUE_HINT_RE.finditer(material):
        tok = m.group(0).strip()
        wm = _VALUE_HINT_WORD_RE.search(tok)
        hint = (wm.group(0)[1:] if wm else tok).strip()
        if hint and hint not in seen and not hint.isdigit():
            seen.append(hint)
        if len(seen) >= limit:
            break
    return "、".join(f"«{h}»" for h in seen)


@dataclass
class PlannedCommand:
    cmd: str
    purpose: str
    source_path: str
    tool: Tool | None = None
    source: str = "self"


@dataclass
class PlanResult:
    commands: list[PlannedCommand] = field(default_factory=list)
    blocked: list[tuple[str, str]] = field(default_factory=list)


_FENCE_RE = re.compile(r"```[^\n]*\n(.*?)```", re.S)
_TRAIL_COMMENT = re.compile(r"\s+#\s.*$")


def _ctx_clean(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[`*#|+；;]", " ", text)).strip(" -–:：,，\t")[:24]


_TOOL_HEADER = re.compile(r"TOOL[:：]\s*(.+?)(?:\n|$)")
_RO_HOSTS = frozenset({
    "/proc", "/sys", "/etc", "/dev", "/run", "/var/log", "/usr/share", "/boot",
})


def _file_ro(path: str) -> bool:
    return any(path.startswith(h) for h in _RO_HOSTS) and ".." not in path and "$" not in path


def _readme_spans(readme: str):
    """四形态命令行源（行, 上下文标注）：TOOL头字段、反引号 span、围栏块行、缩进代码块行。"""
    lines = readme.splitlines()
    for m in _TOOL_HEADER.finditer(readme[:600]):
        for piece in re.split(r"[，,;；]", m.group(1)):
            piece = piece.strip()
            if not piece:
                continue
            fm = re.match(r"(?:FILE:|DIR:)\s*(.+)", piece)
            if fm:
                token = fm.group(1).strip().rstrip("/")
                if token.startswith("/") and _file_ro(token):
                    yield f"cat {token}", "TOOL头"
                continue
            token = piece.removeprefix("TOOL:").strip()
            if not token or token.startswith("-"):
                continue
            if _CMDISH.match(token):
                yield token, "TOOL头"
    prev_end = 0
    for m in _SPAN_RE.finditer(readme):
        line_no = readme.count("\n", 0, m.start())
        line_start = readme.rfind("\n", 0, m.start()) + 1
        seg = readme[max(prev_end, line_start):m.start()]
        prev_end = m.end()
        ctx = _ctx_clean(seg) if seg.strip(" -\t：:") else ""
        if not ctx and line_no:
            ctx = _ctx_clean(lines[line_no - 1])
        yield m.group(1), ctx
    fenced: set[int] = set()
    for m in _FENCE_RE.finditer(readme):
        start_line = readme.count("\n", 0, m.start())
        body = m.group(1).splitlines()
        fenced.update(range(start_line, start_line + len(body) + 2))
        prev = next((lines[i] for i in range(start_line - 1, -1, -1) if lines[i].strip()), "")
        for ln in body:
            yield _TRAIL_COMMENT.sub("", ln).strip(), _ctx_clean(prev)
    for i, ln in enumerate(lines):
        if i in fenced:
            continue
        stripped = ln.strip()
        if ln.startswith("    ") and stripped and not stripped.startswith(("#", "|", "-", "*", "```")):
            prev = next((lines[j] for j in range(i - 1, -1, -1)
                         if lines[j].strip() and not lines[j].startswith("    ")), "")
            yield _TRAIL_COMMENT.sub("", ln).strip(), _ctx_clean(prev)


# O7/P5（1122 第三轮）：PAM 栈配置行（auth/account/session/password + 控制词/pam_*.so/
# 模块参数词 nullok 等）形似命令（首词匹配 _CMDISH）会被候选化执行成 missing——按语法特征过滤
_PAM_LINE_RE = re.compile(
    r"^(auth|account|session|password)\s+(\S*pam_[\w.-]+\.so|required|requisite|optional|sufficient|include|substack|[-\[])"
    r"|^(requisite|required|optional|sufficient|try_first_pass|use_first_pass|nullok|no_pass|use_authtok|set_loginuid|likeauth|broken_shadow)\b")


def _candidate_relevance(cmd: str, ctx: str, qns: str, latin_words: set[str]) -> int:
    """S10.5 截断前置评分：上下文相关（中文节头 bigram 命中）×4 + 提问拉丁词命中 ×2。"""
    s = 0
    if _ctx_relevant(ctx, qns):
        s += 4
    s += 2 * sum(1 for w in latin_words if w in cmd)
    return s

"""基于知识树节点内容构建工具命令"""
def readme_command_lines(readme: str, limit: int = CANDIDATE_CAP,
                         question: str = "") -> list[tuple[str, str]]:
    """候选命令行（三形态）+契约可解析+静态可放行；返回 (命令行, 上下文标注)。

    S10.5（A1 同型修复）：截断前先按**提问相关性**排序——TOOL 头文档序最前，
    大量增补声明后将挤掉围栏策展命令（先盲斩后排序的旧序为 c33412c 教训换层复发）；
    question 为空时保持文档序（兼容旧调用/测试）。
    """
    from .executor import check_tool
    debug = config.debug_on("plan")
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for span, ctx in _readme_spans(readme):
        span = span.strip()
        if not span or not _CMDISH.match(span) or _KV_ONLY.match(span):
            continue
        if _PAM_LINE_RE.match(span):
            continue
        if span in seen:
            continue
        tools = import_tools(span)
        if tools and all(check_tool(t)[0] for t in tools):
            seen.add(span)
            out.append((span, ctx))
            if len(out) >= max(limit, CANDIDATE_CAP) * 4:
                break
    if debug:
        title = readme.splitlines()[0][:24] if readme.splitlines() else ""
        _dbg(f"S1 候选提取: {len(out)} 条（{title}）")
    if question and len(out) > limit:
        qns = re.sub(r"\s+", "", question)
        latin_words = {w.lower() for w in re.findall(r"[A-Za-z][\w-]{1,}", question)}
        scored = [(_candidate_relevance(c, ctx, qns, latin_words), i, c, ctx)
                  for i, (c, ctx) in enumerate(out)]
        scored.sort(key=lambda t: (-t[0], t[1]))
        if debug:
            _dbg(f"S1 截断排序（提问={question[:16]}，候选 {len(out)} → 保留 {limit}）:")
            for rank, (s, _i, c, ctx) in enumerate(scored):
                mark = "保留" if rank < limit else "落选"
                _dbg(f"  分{s:<2} {mark}  {c[:44]}  ⇦{ctx[:12]}")
        out = [(c, ctx) for _s, _i, c, ctx in scored[:limit]]
    return out[:limit]


def _ctx_relevant(ctx: str, question_ns: str) -> bool:
    return bool(ctx) and any(ctx[i:i + 2] in question_ns for i in range(len(ctx) - 1))


def build_user_p(question: str, path: str, readme: str, candidates: list[tuple[str, str]],
                 previous_failures: list[tuple[str, str]] | None = None) -> str:
    qns = re.sub(r"\s+", "", question)
    ranked = sorted(candidates, key=lambda cc: not _ctx_relevant(cc[1], qns))
    menu = "\n".join(f"{i}. {c}" + (f"　⇦上下文：{ctx}" if ctx else "")
                      for i, (c, ctx) in enumerate(ranked, 1)) or "（无）"
    fail = ""
    if previous_failures:
        lines = "\n".join(f"{i}. {c} —— {r}" for i, (c, r) in enumerate(previous_failures, 1))
        fail = f"\n\n失败上下文（以下命令已试已败，不得原样重复，请给出替代只读命令）：\n{lines}"
    return (
        f"用户提问：{question}\n\n"
        f"叶子文档（{path}）：\n{readme}\n\n"
        f"候选命令清单（已验证可导入，优先逐字选用）：\n{menu}"
        f"{fail}\n\n"
        f"运行环境：本机Gentoo Linux；工具可能缺失；执行前有存在性预检与只读校验。"
    )


def _s2_material(tool: Tool, budget_chars: int, question: str = "") -> tuple[str, list[str]]:
    """S2 材料：由提问驱动（不依赖 S1 的 args），裸命令与带参命令同等对待。

    三路提取：SYNOPSIS + EXAMPLES + 提问关键词匹配条目。
    返回 (材料, 来源标签)——来源标签供 debug 展示本机资料（man/doc）使用情况。
    """
    head = tool.segs[0]
    name = head.name
    cache_hit = (ksources.CACHE_DIR / f"man-{name}.txt").is_file()
    man = ksources.man_text(name)
    if not man:
        doc = ksources.doc_gentoo(name)[:budget_chars]
        return doc, (["doc:gentoo"] if doc else [])
    cap = budget_chars
    parts: list[str] = []
    sources: list[str] = [f"man({'缓存' if cache_hit else '现取'})"]

    # 路1：SYNOPSIS（必提——骨架语法，S2 判断必需参数的依据）
    m = re.search(r"^SYNOPSIS\s*$", man, re.M)
    if m:
        tail = man[m.end():m.end() + 800]
        end = re.search(r"^[A-Z][A-Z \-]{3,}\s*$", tail, re.M)
        syn = " ".join(tail[:end.start() if end else len(tail)].split())[:400]
        parts.append(f"SYNOPSIS: {syn}")
        sources.append("SYNOPSIS")

    # 路2：EXAMPLES（具体用法——man ip 的 "ip addr → Shows addresses" 正是提问映射）
    m = re.search(r"^EXAMPLES?\s*$", man, re.M)
    if m:
        tail = man[m.end():m.end() + 800]
        end = re.search(r"^[A-Z][A-Z \-]{3,}\s*$", tail, re.M)
        examples = tail[:end.start() if end else len(tail)].strip()
        if examples:
            parts.append("EXAMPLES:\n" + examples[:600])
            sources.append("EXAMPLES")

    # 路3：提问关键词匹配（从 man 中找含提问关键词的子命令/选项条目）
    if question:
        q_ns = _nospace(question)
        keywords = [q_ns[i:i + 3] for i in range(0, len(q_ns) - 2, 2)]
        found_kw = False
        for i, ln in enumerate(man.splitlines()):
            if any(kw in ln for kw in keywords if len(kw) >= 2):
                block = []
                for j in range(max(0, i - 1), min(len(man.splitlines()), i + 4)):
                    block.append(man.splitlines()[j].strip())
                b = " ".join(block)[:300]
                if b and b not in "".join(parts):
                    parts.append(f"相关条目: {b}")
                    found_kw = True
                if sum(len(x) for x in parts) >= cap // 2:
                    break
        if found_kw:
            sources.append("关键词条目")

    # 路4：S1 已有参数的条目（带参命令的常规提取——仍保留但不再是唯一来源）
    tokens = [a for a in head.args if a.startswith("-")]
    sub = next((a for a in head.args if not a.startswith("-")), "")
    if sub:
        tokens.insert(0, sub)
    if tokens:
        existing = ksources.man_entries(name, tokens)
        if existing and existing not in "".join(parts):
            parts.append(existing[:cap // 3])
            sources.append("S1参数条目")

    # 路5：doc 兜底
    if sum(len(x) for x in parts) < 200:
        doc = ksources.doc_gentoo(name)
        if doc:
            parts.append(doc[:cap // 4])
            sources.append("doc:gentoo")

    return "\n\n".join(parts)[:cap], sources


def build_user_s2(question: str, items: list[str], materials: list[str],
                  runtime: dict[str, str], missing: list[str]) -> str:
    menu = "\n".join(f"{i}. {c}" for i, c in enumerate(items, 1))
    mat = "\n\n".join(f"[{i}] {m}" for i, m in enumerate(materials, 1) if m)
    rt = "\n".join(f"{k}: {v}" for k, v in runtime.items()) or "（无）"
    return (
        f"用户提问：{question}\n\n"
        f"待适配命令：\n{menu}\n\n"
        f"参考资料（man 条目/发行版注记）：\n{mat or '（无）'}\n\n"
        f"运行态值表：\n{rt}\n\n"
        f"缺失工具清单：{('、'.join(missing)) or '无'}"
    )


def retry_adapt_with_hints(question: str, failed_cmd: str, error_output: str,
                           client) -> PlannedCommand | None:
    """L5 (v2.7 §5.5)：目标性 S2 重试——错误输出作为权威材料，修正参数后返回。

    流程：失败命令 → 提取错误中的值域线索 → 注入 S2 材料 → S2 重适配 → 验证链。
    不走 S1（命令名已验证），只修正参数——比 D8 全量重规划成本低（1 次 S2 调用）。
    """
    from .contract import import_tools as _import
    from .executor import check_tool as _check

    tools = _import(failed_cmd)
    if not tools or len(tools) != 1:
        return None
    orig_tool = tools[0]
    # L5 材料 = 原始 S2 材料 + 错误输出（含合法值清单）
    mat, mat_src = _s2_material(orig_tool, config.S2_MAT_TOK * 4, question)
    if error_output:
        mat += f"\n\n错误反馈（上一次执行的错误，含合法值清单，请据此修正参数）：\n{error_output[:500]}"
    # 值域表
    primary = orig_tool.segs[0].name if orig_tool.segs else ""
    domains = ksources.value_domains(primary) if primary else {}
    domain_lines = ksources.format_domains(domains)
    user = (
        f"用户提问：{question}\n\n"
        f"上次失败的命令：{failed_cmd}\n\n"
        f"错误信息（含合法值清单）：\n{error_output[:500]}\n\n"
        f"参考资料：\n{mat or '（无）'}\n"
    )
    if domain_lines:
        user += f"\n值域表（参数取值许可清单）：\n{domain_lines}"
    user += (
        "\n请根据错误信息和值域表修正参数。输出修正后的完整命令行。"
        "若无法修正则输出空 cmd_line。"
    )
    try:
        out = chat_structured(S2Out, SYSTEM_S2, user, client=client, retries=0,
                              temperature=0.0)
    except LLMError:
        return None
    for p in out.picks:
        line = (p.cmd_line or "").strip()
        if not line or line == failed_cmd:
            continue  # 未修正
        corrected = _import(line)
        if not corrected or len(corrected) != 1:
            continue
        nt = corrected[0]
        # 验证链（简化版：段名不变 + 静态检查通过）
        ok_names = {s.name for s in orig_tool.segs}
        if {s.name for s in nt.segs} - ok_names:
            continue
        ok, reason = _check(nt)
        if not ok:
            continue
        return PlannedCommand(cmd=nt.cmd, purpose=orig_tool.purpose,
                              source_path="", tool=nt, source="l5_retry")
    return None


def _adapt_one(question: str, pc: PlannedCommand, client,
               runtime: dict[str, str], *, debug: bool = False) -> None:
    """S2 单命令适配：一命令一 LLM 调用（2026-11-19 裁决，替代批量模式）。"""
    mat, mat_src = _s2_material(pc.tool, config.S2_MAT_TOK * 4, question)
    missing = sorted({s.name for s in pc.tool.segs if not shutil.which(s.name)})
    if debug:
        _dbg(f"    S2 单条: {pc.cmd[:36]}  材料={len(mat) // 4}t  缺失={missing or '无'}"
             f"  本机资料=[{'，'.join(mat_src) or '无'}]")
    user = (
        f"用户提问：{question}\n\n"
        f"待适配命令：1. {pc.cmd}\n\n"
        f"参考资料：\n{mat or '（无）'}\n\n"
        f"运行态值表：\n" + ("\n".join(f"{k}: {v}" for k, v in runtime.items()) or "（无）")
        + f"\n\n缺失工具清单：{('、'.join(missing)) or '无'}"
    )
    # L2（v2.7 §5.4.5 阶段一）：值域表——从当前机器的 --help/man 提取权威取值清单
    domains: dict[str, list[str]] = {}
    primary = pc.tool.segs[0].name if pc.tool.segs else ""
    if primary:
        domains = ksources.value_domains(primary)
        domain_lines = ksources.format_domains(domains)
        if debug:
            if domains:
                _dbg(f"    S2 值域: {primary} {len(domains)} 旗标（本机资料: --help+man）")
            else:
                _dbg(f"    S2 值域: {primary} 无值域表（本机资料: --help+man 提取失败，降级）")
        if domain_lines:
            user += f"\n\n值域表（参数取值许可清单，只能从中选择，逐字选用）：\n{domain_lines}"
        else:
            hints = _value_hints(mat)
            if hints:
                user += f"\n\n可用参数值提示（参数取值许可清单，逐字选用）：{hints}"
    # L1（v2.7 §5.4.5 阶段二）：动态 enum schema——解码级强制 field_choices 取值
    format_schema = _build_s2_format_schema(domains, pc.cmd) if domains else None
    try:
        # L6（v2.7 §5.4.5）：S2 适配是确定性任务，专用 temperature=0
        out = chat_structured(S2Out, SYSTEM_S2, user, client=client, retries=0,
                              temperature=0.0, format_schema=format_schema)
    except LLMError:
        if debug:
            _dbg("    S2 LLM 失败 → 保留 S1 默认")
        return
    for p in out.picks:
        line = (p.cmd_line or "").strip()
        if not line:
            continue
        # L1（v2.7 §5.4.5 阶段二）：field_choices 装配——enum 保证值合法，装配为确定性替换
        if p.field_choices:
            assembled = _assemble_field_choices(line, p.field_choices)
            if assembled != line:
                if debug:
                    _dbg(f"    L1 装配: {line[:32]} → {assembled[:32]}")
                line = assembled
        tools = import_tools(line, pc.purpose)
        if not tools or len(tools) != 1:
            if debug:
                _dbg(f"    S2 导入失败: {line[:36]}")
            continue
        nt = tools[0]
        ok_names = {s.name for s in pc.tool.segs}
        changed = {s.name for s in nt.segs} - ok_names
        if changed and not (ok_names & set(missing)):
            if debug:
                _dbg(f"    S2 非法换名 {changed} → 保留")
            continue
        if any(len(ns.args) < len(os_.args) for ns, os_ in zip(nt.segs, pc.tool.segs)):
            if debug:
                _dbg(f"    S2 参数减少 → 保留")
            continue
        if not set(nt.env) <= set(pc.tool.env) | {"LC_ALL"}:
            if debug:
                _dbg(f"    S2 非法env → 保留")
            continue
        added = [(ns, a) for ns, os_ in zip(nt.segs, pc.tool.segs) for a in ns.args
                 if a not in os_.args]
        unsourced = []
        for ns, a in added:
            unsourced += _unsourced_args(ns.name, [a], ns.args, question, mat, runtime)
        if unsourced:
            if debug:
                _dbg(f"    S2 溯源拦: {unsourced} → 保留")
            continue
        ok, reason = check_tool(nt)
        if not ok:
            if debug:
                _dbg(f"    S2 静态拦: {reason[:30]} → 保留")
            continue
        if debug:
            _dbg(f"    S2 ✓ {pc.cmd[:32]} → {nt.cmd[:32]}")
        pc.tool, pc.cmd = nt, nt.cmd
        return
    if debug:
        _dbg(f"    S2 无有效输出 → 保留 {pc.cmd[:32]}")


def adapt_tools(question: str, result: PlanResult, client, *,
                runtime_values: dict[str, str] | None = None,
                debug: bool | None = None) -> None:
    """S2 全量适配（一命令一调用）：S1 产出的每条命令独立过 S2 审查。"""
    debug = config.debug_on("adapt_tools") if debug is None else debug
    need = [pc for pc in result.commands if pc.tool]
    if not need:
        if debug:
            _dbg("  S2: 无命令 → 跳过")
        return
    if debug:
        _dbg(f"  S2 逐条: {len(need)} 条")
    runtime = runtime_values if runtime_values is not None else ksources.runtime_values()
    drop: list[PlannedCommand] = []
    seen_cmds: set[str] = set()
    for pc in need:
        _adapt_one(question, pc, client, runtime, debug=debug)
        # A2 缺陷（1122）：裸命令需参且 S2 未补参 → 拦截执行，不浪费配额
        primary = pc.tool.segs[0].name
        if primary in config.REQUIRES_ARGS_BINS and all(len(s.args) == 0 for s in pc.tool.segs):
            result.blocked.append((pc.cmd, f"裸命令 {primary} 需参数（S2 未补参）"))
            drop.append(pc)
            if debug:
                _dbg(f"    ✗ A2裸拦: {pc.cmd}")
            continue
        # O2 缺陷（1122 第二轮）：占位符残留 → 拦截（执行只会 grep 字面量，且污染回答）
        # 1203 两轮终验补充：大写裸词占位符（PKG/FILE/XXX——README 表格写法）一并拦截
        if any(re.search(r"__PH_.+__|<[^>]+>|\b(?:PKG|FILE|XXX|SRC|用户名|设备名)\b", a)
               for s in pc.tool.segs for a in s.args):
            result.blocked.append((pc.cmd, "占位符未替换（S2 未适配）"))
            drop.append(pc)
            if debug:
                _dbg(f"    ✗ O2占位符拦: {pc.cmd}")
            continue
        # O2 伴生：交互命令仍裸（无批量参数）→ 会挂到超时
        if any(s.name in INTERACTIVE_BINS and not s.args for s in pc.tool.segs):
            result.blocked.append((pc.cmd, "交互命令未加批量参数（如 top -b -n 1）"))
            drop.append(pc)
            if debug:
                _dbg(f"    ✗ O2交互拦: {pc.cmd}")
            continue
        # L 缺陷（1122）：S1 去重在 S2 适配之前，适配可能把两条命令改成同一条
        if pc.cmd in seen_cmds:
            drop.append(pc)
            if debug:
                _dbg(f"    - L去重: {pc.cmd}")
            continue
        seen_cmds.add(pc.cmd)
    for pc in drop:
        result.commands.remove(pc)
    if debug:
        _dbg(f"  S2 完成: {[pc.cmd[:36] for pc in result.commands]}" + (
            f"（拦截 {len(drop)}）" if drop else ""))


def plan(question: str, index: TreeIndex, path_scores: list[PathScore], *, client=None,
         previous_failures: list[tuple[str, str]] | None = None,
         exclude: set[str] | None = None,
         debug: bool | None = None) -> PlanResult:
    debug = config.debug_on("plan") if debug is None else debug
    cascade = debug or None
    client = client or make_client()
    result = PlanResult()
    seen: set[str] = set(exclude or set())
    bin_counts: dict[str, int] = {}
    full = False
    runtime: dict[str, str] | None = None
    if debug:
        tag = "重规划" if previous_failures else "首次"
        _dbg(f"plan({tag}): question={question!r} paths={[p.path for p in path_scores if p.leaf]}"
             f" exclude={len(seen)} failures={len(previous_failures or [])}")
    for ps in path_scores:
        if not ps.leaf or full:
            continue
        readme = index.read_leaf(ps.path)
        if readme is None:
            continue
        candidates = readme_command_lines(readme, question=question)
        if debug:
            src_tags = [c[:20] for c, _ in candidates[:4]]
            _dbg(f"  路径 {ps.path}: {len(candidates)} 候选（树知识库） {src_tags}")
        try:
            out = chat_structured(S1PlanOut, SYSTEM_P1,
                                  build_user_p(question, ps.path,
                                               index.read_leaf_refined(ps.path) or readme,
                                               candidates, previous_failures), client=client)
        except LLMError:
            if debug:
                _dbg(f"  路径 {ps.path}: S1 LLM 调用失败")
            continue
        if debug:
            picks = [p.cmd_line[:40] for p in out.picks]
            _dbg(f"  路径 {ps.path}: S1 产出 {len(out.picks)} picks={picks}")
        produced = 0
        for pick in out.picks:
            line = pick.cmd_line.strip()
            if not line:
                continue
            tools = import_tools(line, pick.purpose.strip())
            if not tools:
                result.blocked.append((line, "契约外语法（管道外运算符/文件重定向/变量引用等）"))
                if debug:
                    _dbg(f"    ✗ 契约拒: {line[:50]}")
                continue
            cand_lines = [c for c, _ in candidates]
            source = "readme" if line in readme else "self"
            for tool in tools:
                if produced >= PER_README_CAP:
                    break
                cmd = tool.cmd
                # F1: 裸命令机械替换——S1 输出无参数且候选有带参版 → 确定性替换
                if all(len(s.args) == 0 for s in tool.segs):
                    for cand_line in cand_lines:
                        cand_tools = import_tools(cand_line)
                        if not cand_tools or len(cand_tools) != 1:
                            continue
                        ct = cand_tools[0]
                        if (ct.segs[0].name == tool.segs[0].name
                                and len(ct.segs) == len(tool.segs)
                                and any(len(s.args) > 0 for s in ct.segs)):
                            tool = ct
                            cmd = ct.cmd
                            source = "readme"
                            if debug:
                                _dbg(f"    ↻ F1裸→带参: {cand_line[:40]}")
                            break
                if cmd in seen:
                    if debug:
                        _dbg(f"    - 已见跳过: {cmd[:40]}")
                    continue
                fid_ok, fid_reason, fallback = check_tool_fidelity(cmd, source, cand_lines, readme)
                if not fid_ok:
                    result.blocked.append((cmd, fid_reason))
                    if debug:
                        _dbg(f"    ✗ 忠实度拦: {cmd[:40]} ({fid_reason[:30]})")
                    continue
                if fallback and fallback != cmd:
                    ft = import_tools(fallback, tool.purpose)
                    if not ft:
                        continue
                    tool, cmd, source = ft[0], ft[0].cmd, "readme"
                    if debug:
                        _dbg(f"    ↻ 忠实度回落: → {cmd[:40]}")
                    if cmd in seen:
                        continue
                primary = tool.segs[0].name
                if bin_counts.get(primary, 0) >= SAME_BIN_CAP:
                    if debug:
                        _dbg(f"    - 同命令帽: {primary}")
                    continue
                ok, reason = check_tool(tool)
                if not ok:
                    result.blocked.append((cmd, reason))
                    if debug:
                        _dbg(f"    ✗ 静态拦: {cmd[:40]} ({reason[:30]})")
                    continue
                # B 缺陷（1122）S1侧：自补命令的参数值须可溯源（提问/README/运行态/真实路径）。
                # 置于忠实度/静态检查之后——DENY 与策展回落优先定性。
                if source == "self":
                    if runtime is None:
                        runtime = ksources.runtime_values()
                        if debug:
                            _dbg(f"    运行态值表（Python 直读 /sys）: {len(runtime)} 项——{', '.join(runtime.keys())}")
                    unsourced = []
                    for s in tool.segs:
                        unsourced += _unsourced_args(s.name, s.args, s.args,
                                                     question, readme, runtime)
                    if unsourced:
                        result.blocked.append((cmd, f"自补命令参数无出处（{('、'.join(unsourced))[:60]}）"))
                        if debug:
                            _dbg(f"    ✗ B溯源拦: {cmd[:40]} ({unsourced})")
                        continue
                bin_counts[primary] = bin_counts.get(primary, 0) + 1
                seen.add(cmd)
                result.commands.append(PlannedCommand(cmd=cmd, purpose=tool.purpose,
                                                      source_path=ps.path, tool=tool,
                                                      source=source))
                produced += 1
                if debug:
                    _dbg(f"    ✓ +{cmd[:44]}  [{source}]")
                if len(result.commands) >= config.PLAN_CAP:
                    # v2.4（§5.5）：S1 首轮规划上限 PLAN_CAP=3；执行总帽由编排层按有效执行数控制
                    full = True
                    break
            if full:
                break
        if full:
            break
    if debug:
        _dbg(f"  S1 完成: {len(result.commands)} 命令 {len(result.blocked)} 拦截")
    adapt_tools(question, result, client, debug=cascade)
    if debug:
        _dbg(f"  S2 完成: 最终 {len(result.commands)} 条")
        for pc in result.commands:
            _dbg(f"    最终: {pc.cmd[:50]}  [{pc.source}]")
    return result
