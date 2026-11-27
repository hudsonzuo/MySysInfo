from dataclasses import dataclass, field
import re
import shutil

from pydantic import BaseModel

from . import config
from .executor import ExecResult
from .llm import LLMError, chat_structured, make_client
from .planner import PlanResult
from .treeindex import TreeIndex
from .understanding import UOut

SYSTEM_C = (
    "你是Linux系统信息助手MySysInfo的组织模块。输入为用户提问、知识树路径、命令执行记录、参考知识。输出JSON：\n"
    "analysis：工具调用过程叙述——路径与命令清单由系统自动前置，无需重复路径名；"
    "逐条简述命令执行情况（成功/无输出/无权限/未安装/超时/被拦截），无命令时简述回答依据；\n"
    "answer：回答正文。纪律：结论必须来自工具实测输出，参考知识仅作背景并可注明；"
    "回答中的每个数值/型号/路径必须能在某条命令输出中逐字找到出处"
    "（统计行数得到的计数须可复核；禁止把A命令的数值安到B命令的对象上；禁止拼接不同输出的数值）；"
    "命令执行成功且有输出时，回答必须基于该输出归纳，不得声称'未发现/没有列出'；"
    "逐条对账：exit=0且输出非空的命令，其结论维度禁止回答'未获取/未发现'（输出在眼前不得无视）；"
    "输出明示零项（如'0 loaded units listed'）时数量就是0，禁止给出其他数字或编造名称，也禁止回答'已启用/正在运行'；"
    "answer与analysis只能引用对账提示中列出的命令（清单外命令视为未执行，禁止提及其输出或结果）；"
    "输出语义为'已启动/已装载/已连接'时禁止答成'未启用/已关闭'（逐词核对方向再下结论）；"
    "输出中不含所求数值时如实回答'本次未获取到'，不得引用参考知识中的历史数值冒充实测；"
    "analysis与answer的结论必须一致，不得自相矛盾；"
    "输出被截断时基于可见部分归纳并注明'（输出截断，仅统计可见部分）'；"
    "工具未覆盖的部分如实说明（需提权/未安装/超时），不得编造数值或字段；"
    "命令exit≠0且无输出=该维度信息未获取，须如实说明，不得臆测来源或措辞；"
    "若工具拿不到而参考知识中有本机历史实测记录，以'参考知识（历史实测，未经本次验证）：…'引用并说明当前无法实测的原因；"
    "禁止用其他维度信息顶替问题所问的维度（如问规格时用容量作答）；\n"
    "tool_score：工具效果0~100（成功且有信息量的命令占比与输出质量；完全没有命令时填0）；\n"
    "self_score：自评0~100（回答完整度与置信度）。\n"
    "输出示例：\n"
    '{"analysis":"df -h成功获取根分区占用；du -sh部分目录无权限已如实记录","answer":"根分区211G已用142G（71%）……","tool_score":85,"self_score":90}'
)


class COut(BaseModel):
    analysis: str
    answer: str
    tool_score: int
    self_score: int


@dataclass
class ComposeResult:
    reply: str
    conformity: int
    path_score: int
    tool_score: int
    self_score: int
    tool_mode: bool
    capability_notes: list[str] = field(default_factory=list)
    answer: str = ""
    analysis: str = ""
    degraded: bool = False


def _clamp(n: int) -> int:
    return max(0, min(100, int(n)))


def calc_conformity(path_score: int, tool_score: int, self_score: int, tool_mode: bool) -> int:
    if tool_mode:
        return round((path_score + tool_score + self_score) / 3)
    return round((path_score + self_score) / 2)


def _degenerate(out: COut, tool_mode: bool) -> bool:
    if len(out.answer.strip()) < 20:
        return True
    if len(out.analysis.strip()) < 10:
        return True
    if tool_mode and out.tool_score <= 0:
        return True
    return False


_NUM_RE = re.compile(r"\d+(?:\.\d+)?\s*[KMGTP]i?B?|\d{4,}|\d+\.\d+")
_PLAIN_NUM_RE = re.compile(r"\d+(?:\.\d+)?")
_IPv4_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
# I⑤/P8（1122 第三轮）：换算豁免比例；比率式仅对 b≥100 生效（防 3.1G 借输出中
# 任意 3000+ 数字的 1/1024 比率漏标）；小值走 round 式（15GiB/4.5GiB 案例均覆盖）
_CONVERT_RATIOS = (1024.0, 1024.0 ** 2, 1024.0 ** 3,
                   1000.0, 1000.0 ** 2, 1000.0 ** 3)
# P1（1122 第三轮）：证据反向机械对账——否定性结论 × 实质性非空输出
_NEG_CLAIM_RE = re.compile(
    r"(?:无法|未能|未)\s*(?:获取|发现|列出|找到)"
    r"|没有[^，。；]{0,20}(?:的|个)"
    r"|(?:没有|无法)(?:列出|发现)")
# P9/P2（1122 第三轮）：端口域约束——端口号 ≤ 65535
_PORT_CLAIM_RE = re.compile(r"端口[号为:\s]*(\d{4,})")
# P8（第四轮）：换算豁免只认"输出中带单位的数值"——无单位裸数（块计数等）
# 与带单位答案值之间的"巧合换算"不予豁免
_UNIT_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*([kKmMgGtTpP]i?B?|B)(?![\w.])")


def _unit_num_pairs(outs_raw: str) -> list[float]:
    """输出中带单位的数值（kB/G/MiB…）——换算豁免的唯一合法源。"""
    return [float(m.group(1)) for m in _UNIT_NUM_RE.finditer(outs_raw)]


def _convert_related(b: float, out_unit_nums: list[float],
                     out_all_nums: list[float]) -> bool:
    """b 是否为某输出数值的单位换算/舍入形式。

    三式（R4，第六轮）：
      ① round 式·带单位源（全比例）：kB→GiB、四舍五入到近单位（15GiB/4.5GiB 案例）；
      ② round 式·裸数字源（仅大比例 1e6+）：free -b 裸字节 → 10.29G（A3/C9 案例；
         限大比例防 P8 复发——du 块计数 3148 不得借 /1000 豁免 3.1G）；
      ③ 比率式（b≥100 且带单位源）：15360MiB 类精确换算。
    """
    for v in out_unit_nums:
        if v <= 0:
            continue
        for r in _CONVERT_RATIOS:
            if abs(round(v / r) - b) <= 1:
                return True
    for v in out_all_nums:
        if v <= 0:
            continue
        for r in (1024.0 ** 2, 1024.0 ** 3, 1000.0 ** 2, 1000.0 ** 3):
            if abs(round(v / r) - b) <= 1:
                return True
    if b >= 100:
        for v in out_unit_nums:
            if v <= 0:
                continue
            for r in _CONVERT_RATIOS + tuple(1.0 / x for x in _CONVERT_RATIOS):
                if abs(b / v - r) <= r * 0.05:
                    return True
    return False


def _substantive(r: ExecResult) -> bool:
    """exit=0 且含实质性内容（≥3 行非空且至少一行 ≥40 字符）——区别于表头/零项输出。"""
    if r.status != "ok" or r.exit_code != 0:
        return False
    lines = [ln.strip() for ln in (r.output or "").splitlines() if ln.strip()]
    return len(lines) >= 3 and any(len(ln) >= 40 for ln in lines)


def _negative_contradiction(answer: str, exec_results: list[ExecResult]) -> str | None:
    """P1：回答声称'无法获取/没有发现'，但存在实质性非空成功输出——证据无视。"""
    if not _NEG_CLAIM_RE.search(answer):
        return None
    for r in exec_results:
        if _substantive(r):
            return r.cmd
    return None


# B3（v2.5 §7.1）：反向对账——肯定性计数/存在性结论 × 零项输出
_POSI_COUNT_RE = re.compile(r"(?:有|共|共有)\s*(\d+)\s*个|正在运行|已启用|启用了|正在监听")
_ZERO_OUTPUT_MARK = "0 loaded units listed"


def _positive_zero_mismatch(answer: str, exec_results: list[ExecResult]) -> str | None:
    m = _POSI_COUNT_RE.search(answer)
    if not m:
        return None
    if m.group(1) is not None and m.group(1) == "0":
        return None  # "有 0 个"本身是零项陈述
    for r in exec_results:
        if r.status != "ok":
            continue
        out = r.output or ""
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        if _ZERO_OUTPUT_MARK in out:
            return r.cmd
        if len(lines) == 1 and lines[0] == "0" and r.exit_code in (0, 1):
            return r.cmd  # grep -c 类单值零输出
    return None


# B4（v2.5 §7.1）：执行清单对账——answer 引用"已执行"框架却提及未执行的已安装命令
_SUGGEST_RE = re.compile(r"建议|可以使用|可用|试试|考虑|例如")
# R3（第六轮）：补充"一致/相同/比对"类框架（C30"uname -r 与…链接一致"漏报形态）
_EXEC_FRAME_RE = re.compile(r"的输出|输出显示|命令|执行|一致|相同|比对|匹配")
_CMD_TOKEN_RE = re.compile(r"[a-z][a-z0-9_.-]{1,}")  # ≥2 字符（覆盖 ps/df/ss 等短命令名）
# R1（第六轮）：叙述高频英文词（撞 llvm 的 not 等）——停用
_STOPWORDS = frozenset({"not", "and", "the"})


def _executed_bins(exec_results: list[ExecResult]) -> set[str]:
    """R1：命令全 token 集（bin+参数+子命令+flag 值）——防参数词（mountpoint/stat/link/sh）被误判虚构。"""
    words: set[str] = set()
    for r in exec_results:
        bare = re.sub(r"'[^']*'|\"[^\"]*\"", "''", r.cmd)
        for seg in bare.split("|"):
            parts = seg.split()
            if parts and re.fullmatch(r"[\w.]+=\S*", parts[0]):
                parts = parts[1:]
            for tok in parts:
                for w in re.split(r"[=/,:.]+", tok.strip("'\"")):
                    w = w.lstrip("-")
                    if len(w) >= 2:
                        words.add(w)
    return words


def _mentioned_words(exec_results: list[ExecResult]) -> set[str]:
    """R1 伴生：输出内容词集——引用输出内容（x86_64/git 等）≠虚构执行。"""
    words: set[str] = set()
    for r in exec_results:
        out = (r.output or "")[:20000]
        for w in _CMD_TOKEN_RE.findall(out):
            if len(w) >= 3:
                words.add(w)
    return words


def _fabricated_cmds(answer: str, analysis: str, exec_results: list[ExecResult]) -> list[str]:
    known = _executed_bins(exec_results) | _mentioned_words(exec_results)
    bad: list[str] = []
    for sent in re.split(r"[。；;\n]", answer + "\n" + analysis):
        if _SUGGEST_RE.search(sent) or not _EXEC_FRAME_RE.search(sent):
            continue  # 建议语境或无执行框架的句子不查
        for tok in _CMD_TOKEN_RE.findall(sent):
            if tok in known or tok in bad or tok in _STOPWORDS:
                continue
            if shutil.which(tok):
                bad.append(tok)
    return bad[:4]


# R2（第六轮）：计数对账——计数声明 × 关键词绑定命令的清单行数（3B 计数缺陷的机械后验）
_COUNT_CLAIM_RE = re.compile(r"(?:共(?:有)?|总(?:共|数(?:量)?为)?|有)\s*(\d+)\s*(?:个|项|条|块|位|次)")
_UNIT_LINE_RE = re.compile(r"\S+\.(?:service|timer|socket|target|mount|path|slice)")


def _count_mismatch(answer: str, exec_results: list[ExecResult]) -> tuple[str, int, int] | None:
    m = _COUNT_CLAIM_RE.search(answer)
    if not m:
        return None
    n = int(m.group(1))
    sent = answer[max(0, m.start() - 40):m.end() + 40]
    # 声明句中的域词（enabled/running/failed 等 ascii 词）→ 绑定命令；无绑定词不做对账（防误报）
    binds = [w for w in _CMD_TOKEN_RE.findall(sent) if len(w) >= 5]
    if not binds:
        return None
    checked: list[tuple[str, int]] = []
    for r in exec_results:
        if r.status != "ok" or not any(b in r.cmd for b in binds):
            continue
        lines = [ln.strip() for ln in (r.output or "").splitlines() if ln.strip()]
        unit_lines = [ln for ln in lines if _UNIT_LINE_RE.search(ln)]
        if len(lines) == 1 and re.fullmatch(r"\d+", lines[0]):
            m_count = int(lines[0])       # grep -c 单值口径
        elif unit_lines:
            m_count = len(unit_lines)     # unit 清单口径
        else:
            m_count = len(lines)          # 通用非空行口径
        if n == m_count:
            return None                   # 与任一绑定命令一致 → 通过
        checked.append((r.cmd[:40], m_count))
    if not checked:
        return None
    return (checked[0][0], n, checked[0][1])


# R6（第六轮）：方向对账——服务类输出含成功启动标记且无失败标记时，answer 说"未启用/未启动"
_NEG_STATE_RE = re.compile(r"(?:没有|未|不)[被的]?\s*(?:启用|启动|开启|运行)")
_START_MARKS = ("Starting", "Started", "Finished", "Successfully", "successfully",
                "Active: active", "active (running)")
_FAIL_MARKS = ("Failed", "failed", "error", "inactive", "dead")


def _direction_mismatch(answer: str, exec_results: list[ExecResult]) -> str | None:
    if not _NEG_STATE_RE.search(answer):
        return None
    for r in exec_results:
        if r.status != "ok":
            continue
        if not ("journalctl" in r.cmd or "systemctl" in r.cmd or "service" in r.cmd):
            continue
        out = r.output or ""
        if any(k in out for k in _START_MARKS) and not any(k in out for k in _FAIL_MARKS):
            return r.cmd
    return None


def _impossible_port(answer: str) -> str | None:
    """P9/P2：端口号不可能值（>65535）——域约束硬校验。"""
    for m in _PORT_CLAIM_RE.finditer(answer):
        try:
            port = int(m.group(1))
        except ValueError:
            continue
        if port > 65535:
            return m.group(1)
    return None


def _unsourced_numbers(answer: str, question: str, exec_results: list[ExecResult]) -> list[str]:
    """I 缺陷（1122）数值溯源：回答中的显著数值（≥4位/带小数/带单位）须见于工具输出或提问。

    小整数计数（<1000）豁免——行数统计等合法聚合无法与幻觉机械区分；
    单位换算形式（如输出 16174716 kB 答 15GiB）豁免（I⑤ 防误报）；
    IPv4 地址整体在输出中时其数字片段豁免（P7 防 IP 拆段误报）。
    """
    def _ns(s: str) -> str:
        return re.sub(r"[\s,，%％]", "", s)
    outs_raw = " ".join(r.output or "" for r in exec_results)
    outs = _ns(outs_raw)
    q = _ns(question)
    out_unit_nums = _unit_num_pairs(outs_raw)
    out_all_nums = [float(m) for m in _PLAIN_NUM_RE.findall(outs_raw)]
    ans = re.sub(r"(\d)\s+([KMGTP]i?B)", r"\1\2", answer)
    ans_ips = [ip for ip in _IPv4_RE.findall(ans) if ip in outs]
    # R5（第六轮）：CIDR 表示豁免——0.0.0.0/0（默认路由通用表示）与同前缀 /24
    cidr_ips = [ip for ip, _mask in re.findall(r"\b(\d{1,3}(?:\.\d{1,3}){3})/(\d{1,2})\b", ans)
                if ip == "0.0.0.0" or ip in outs
                or _ns(ip).rsplit(".", 1)[0] in outs]
    bad: list[str] = []
    for m in set(_NUM_RE.findall(ans)):
        tok = _ns(m)
        if len(tok) < 2:
            continue
        if tok in outs or tok.rstrip("B") in outs or tok in q:
            continue  # 后缀变体兼容（free 输出 Gi ↔ 回答 GiB，P7 伴生）
        if any(tok in ip for ip in ans_ips + cidr_ips):
            continue  # P7/R5：IP 整体在输出或 CIDR 表示，其片段不判幻觉
        try:
            b = float(re.sub(r"[^\d.]", "", m))
        except ValueError:
            continue
        if b and any(abs(v - b) < 1e-6 for v in out_all_nums):
            continue  # 精确等值（含裸数字↔带单位后缀：ps RSS 4725844 ↔ "4725844 KB"，Q5）
        if b and _convert_related(b, out_unit_nums, out_all_nums):
            continue
        bad.append(m.strip())
    return sorted(bad)[:5]


def _degrade_digest(exec_results: list[ExecResult]) -> str:
    """H 缺陷（1122）：降级时不再倾倒原始输出，改为每命令一行摘要。"""
    parts: list[str] = []
    for r in exec_results:
        if r.status == "ok" and r.output.strip():
            lines = [ln.strip() for ln in r.output.splitlines() if ln.strip()][:2]
            parts.append(f"{r.cmd} → " + " / ".join(ln[:120] for ln in lines))
        elif r.status != "ok":
            parts.append(f"{r.cmd} → [{r.status}] {(r.output or '')[:60]}")
    return "\n".join(parts) or "（工具无有效输出）"


def collect_capability_notes(exec_results: list[ExecResult], plan_res: PlanResult | None) -> list[str]:
    notes: list[str] = []
    for r in exec_results:
        if r.status == "missing":
            notes.append(f"工具未安装：{r.missing_bin or r.cmd}（已终端求助）")
        elif r.status == "denied":
            notes.append(f"无权限执行：{r.cmd}")
        elif r.status == "timeout":
            notes.append(f"执行超时：{r.cmd}")
        elif r.status == "blocked":
            notes.append(f"运行时被拦截：{r.cmd}（{r.output}）")
        elif r.status == "error":
            notes.append(f"执行异常：{r.cmd}")
        elif r.status == "ok":
            if r.truncated:
                notes.append(f"输出超长已截断：{r.cmd}")
            else:
                low = r.output.lower()
                if any(h in low or h in r.output for h in config.PERMISSION_HINTS):
                    notes.append(f"输出提示权限受限（可能需提权）：{r.cmd}")
                elif r.exit_code not in (0, None) and not r.output.strip():
                    notes.append(f"命令无输出（exit={r.exit_code}，信息未获取）：{r.cmd}")
    if plan_res:
        for bc, reason in plan_res.blocked:
            notes.append(f"规划命令被拦截：{bc}（{reason}）")
    return notes


def build_user_c(question: str, u: UOut, plan_res: PlanResult | None,
                 exec_results: list[ExecResult], index: TreeIndex) -> str:
    lines = [f"用户提问：{question}"]
    lines.append("知识树路径：" + ("、".join(f"{p.path}({p.conformity},{'细化' if p.leaf else '粗粒度'})" for p in u.paths) or "无"))
    if exec_results:
        lines.append("命令执行记录：")
        for i, r in enumerate(exec_results, 1):
            head = f"{i}. {r.cmd} [status={r.status} exit={r.exit_code}] 用途：{r.purpose}"
            out = r.output[: config.COMPOSER_CMD_OUT_CAP]
            if len(r.output) > config.COMPOSER_CMD_OUT_CAP:
                out += "…（截断）"
            lines.append(head)
            if out.strip():
                lines.append(f"   输出：{out}")
    else:
        lines.append("命令执行记录：无（本问题未调用工具）")
    if plan_res and plan_res.blocked:
        lines.append("被拦截的规划命令：" + "；".join(f"{c}（{reason}）" for c, reason in plan_res.blocked))
    # P1/B4（v2.5 §7.1）：对账提示行——执行清单 + 各命令非空行数（答案只能引用此清单）
    tally = "；".join(
        f"{r.cmd[:48]}（非空输出 {len([ln for ln in (r.output or '').splitlines() if ln.strip()])} 行）"
        for r in exec_results if r.status == "ok")
    if tally:
        lines.append(f"对账提示（本轮实际执行的命令清单如下，答案只能引用清单内命令及其输出）：{tally}")
    refs = []
    for p in u.paths[:3]:
        readme = index.read_leaf(p.path)
        if readme:
            refs.append(f"--- {p.path} ---\n{readme[: config.REF_README_CAP]}")
    if refs:
        lines.append("参考知识（纪律2：仅作背景，最终结论以工具输出为准）：\n" + "\n".join(refs))
    return "\n".join(lines)


def _assemble(restated: str, analysis: str, answer: str, cr: ComposeResult) -> str:
    if cr.tool_mode:
        fit = f"{cr.conformity}%（路径{cr.path_score} + 工具{cr.tool_score} + 自评{cr.self_score} 均值）"
    else:
        fit = f"{cr.conformity}%（路径{cr.path_score} + 自评{cr.self_score} 均值，无工具调用）"
    return f"【问题】{restated}\n【分析与工具调用】{analysis}\n【回答】{answer}\n【符合度】{fit}"


def build_analysis_header(u: UOut, plan_res: PlanResult | None, exec_results: list[ExecResult]) -> str:
    paths = "、".join(f"{p.path}({p.conformity}%)" for p in u.paths) or "无"
    header = f"路径：{paths}"
    if exec_results:
        header += "；工具：" + "、".join(r.cmd for r in exec_results[:5])
    elif plan_res is not None and plan_res.blocked:
        header += "；工具：规划命令全部被拦截"
    else:
        header += "；无工具调用"
    return header


def compose(question: str, u: UOut, plan_res: PlanResult | None, exec_results: list[ExecResult],
            *, index: TreeIndex, client=None) -> ComposeResult:
    client = client or make_client()
    restated = u.restated or question
    path_score = round(sum(p.conformity for p in u.paths) / len(u.paths)) if u.paths else 0
    tool_mode = bool(exec_results)
    notes = collect_capability_notes(exec_results, plan_res)
    degraded = False
    header = build_analysis_header(u, plan_res, exec_results)
    out: COut | None = None

    user_msg = build_user_c(question, u, plan_res, exec_results, index)
    try:
        for attempt in range(2):
            out = chat_structured(COut, SYSTEM_C, user_msg, client=client)
            if not _degenerate(out, tool_mode):
                break
            user_msg += "\n\n注意：上一次输出的answer过短或analysis截断（语法约束下的退化输出）。请完整组织answer（数句以上）与analysis，不得只给极简片段。"
            out = None
    except LLMError:
        # H 缺陷（1122）：传输性失败（超时/连接）整体重试一轮（复用注入 client）
        try:
            out = chat_structured(COut, SYSTEM_C, user_msg, client=client)
            if _degenerate(out, tool_mode):
                out = None
        except LLMError:
            out = None
    if out is not None:
        narrative = out.analysis.strip()
        analysis = f"{header}。{narrative}" if narrative else header
        answer = out.answer.strip()
        tool_score = _clamp(out.tool_score) if tool_mode else 0
        self_score = _clamp(out.self_score)
        # I 缺陷（1122）：显著数值无工具出处 → 注记并压自评分
        if tool_mode:
            bad_nums = _unsourced_numbers(answer, question, exec_results)
            if bad_nums:
                notes.append(f"回答含工具输出未出现的数值（疑似幻觉，请复核）：{'、'.join(bad_nums)}")
                self_score = min(self_score, 60)
        # P9/P2（1122 第三轮）：端口不可能值 → 注记并压分
        if tool_mode:
            bad_port = _impossible_port(answer)
            if bad_port:
                notes.append(f"回答端口号 {bad_port} 超过 65535（不可能值，请复核）")
                self_score = min(self_score, 50)
        # P1（1122 第三轮）：否定性结论 × 实质性非空输出 → 证据无视注记
        # B1（v2.5 §7.1）：过渡期只注记不压分（首版误报率 ~85%）；B2 双条件落地后恢复压分
        if tool_mode:
            contra = _negative_contradiction(answer, exec_results)
            if contra:
                notes.append(f"回答含'未获取/没有发现'类结论，但 {contra[:40]} 存在实质性输出（疑似证据无视，请复核）")
        # B3（v2.5 §7.1）：肯定计数/存在性 × 零项输出 → 反向对账
        if tool_mode:
            zero_cmd = _positive_zero_mismatch(answer, exec_results)
            if zero_cmd:
                notes.append(f"回答为肯定性结论，但 {zero_cmd[:40]} 输出明示零项（结论与输出相反，请复核）")
                self_score = min(self_score, 55)
        # B4（v2.5 §7.1）：执行清单对账——引用"已执行"框架却提及未执行的命令
        if tool_mode:
            fab = _fabricated_cmds(answer, analysis, exec_results)
            if fab:
                notes.append(f"回答引用了本轮未执行的命令及其结果（虚构执行，请复核）：{'、'.join(fab)}")
                self_score = min(self_score, 55)
        # R2（第六轮）：计数对账——计数声明 × 绑定命令清单行数（注记不压分，首版观察）
        if tool_mode:
            cm = _count_mismatch(answer, exec_results)
            if cm:
                notes.append(f"回答计数 {cm[1]} 与 {cm[0]} 的清单行数 {cm[2]} 不符（3B 计数易漂移，请复核）")
        # R6（第六轮）：方向对账——服务输出含成功启动标记 × answer 否定状态（注记不压分）
        if tool_mode:
            dm = _direction_mismatch(answer, exec_results)
            if dm:
                notes.append(f"回答称'未启用/未启动'，但 {dm[:40]} 输出显示已启动/装载（结论与输出方向相反，请复核）")
    else:
        degraded = True
        analysis = f"{header}。组织模块LLM调用失败，降级为逐命令摘要"
        answer = _degrade_digest(exec_results)
        tool_score = 0 if not tool_mode else _clamp(round(100 * sum(1 for r in exec_results if r.status == "ok") / len(exec_results)))
        self_score = 40
        notes.append("组织模块LLM降级，回答为逐命令摘要")

    conformity = calc_conformity(path_score, tool_score, self_score, tool_mode)
    cr = ComposeResult(reply="", conformity=conformity, path_score=path_score, tool_score=tool_score,
                       self_score=self_score, tool_mode=tool_mode, capability_notes=notes,
                       answer=answer, analysis=analysis, degraded=degraded)
    cr.reply = _assemble(restated, analysis, answer, cr)
    return cr


def compose_out_of_domain(question: str, restated: str = "", collab_note: str = "") -> ComposeResult:
    restated = restated or question
    analysis = "该问题超出本agent功能范围（本机Linux系统信息查询），未执行工具调用"
    answer = "按纪律1，不解答功能范围之外的提问。" + (f"\n{collab_note}" if collab_note else "")
    cr = ComposeResult(reply="", conformity=0, path_score=0, tool_score=0, self_score=0,
                       tool_mode=False, capability_notes=[], answer=answer, analysis=analysis)
    cr.reply = _assemble(restated, analysis, answer, cr)
    return cr
