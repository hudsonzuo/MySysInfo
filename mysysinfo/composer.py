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
    "标注[输出为错误信息，非实测数据]的命令：其输出是错误提示而非数据，analysis 禁止叙述为'成功/已获取'，answer 禁止引用其内容作结论；"
    "标注[输出已截断]的命令：截断窗口内未见某对象≠该对象不存在，禁止据此输出'未安装/未发现/没有'类否定结论，须表述为'未见（输出截断）'；"
    "信源优先级（冲突时从高到低）：本轮命令实测输出＞用户提问＞参考知识；参考知识与实测冲突时以实测为准，并注明'与历史记录不符'；"
    "systemctl 语义：oneshot 型服务（*-load/-store.service 等）显示 inactive (dead) 通常表示'本次已执行完毕'而非'未运行'——"
    "判读须结合 journalctl 的 Starting/Finished 记录，不得仅凭 inactive 断言服务未运行/规则未装载；"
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
    "评分维度（tool_score/self_score 的依据，按重要性排序）："
    "证据忠实度（每个结论可溯源到某条命令输出）＞覆盖度（问题各维度是否被实测覆盖）＞确定性；"
    "如实回答'本次未获取到'并说明原因（被拦截/未安装/无权限/输出为错误信息）的回答，self_score 不低于 70"
    "——诚实不扣分，编造必重罚；tool_score 须与命令实际产出对账（系统另按有效实测数据占比封顶）；\n"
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


# T2-A（2026-12-02 第一阶段）：证据语义分类——判定命令输出是"数据"还是"错误提示"。
# 只查首个非空行，避免把日志内容里描述性错误（如 kernel: NVRM ... Failed to map）误判为工具错误。
_TOOL_ERROR_HEAD_RE = re.compile(
    r"^(!!!|usage[:：]|traceback|dmesg[:：]|failed to |error[:：])", re.IGNORECASE)
_TOOL_ERROR_MARK_RE = re.compile(
    r"权限不够|permission denied|不允许的操作|operation not permitted|"
    r"没有那个文件或目录|no such file|"
    r"not recognized|unknown module|unknown option|unknown column|invalid atom|invalid option|"
    r"未识别的选项|未知列|未知命令|usage error|glib-gio-critical|读取内核缓冲区失败",
    re.IGNORECASE)


def _classify_evidence(r: ExecResult) -> str:
    """T2-A：证据语义分类 data/empty/error/notrun（prompt 标注与打分包络共用）。

    notrun：未执行（blocked/missing/timeout/denied）；
    error：输出首行命中工具错误样式（错误提示非数据），或 exit≠0 且无输出（信息未获取）；
    empty：exit=0 且无输出；
    data：有实质输出且非错误样式（含 grep 零匹配 exit=1 输出"0"、oneshot 服务 exit=3 状态行）。
    """
    if r.status != "ok":
        return "notrun"
    out = (r.output or "").strip()
    if not out:
        return "empty" if r.exit_code in (0, None) else "error"
    first = out.splitlines()[0]
    if _TOOL_ERROR_HEAD_RE.search(first) or _TOOL_ERROR_MARK_RE.search(first):
        return "error"
    return "data"


def _evidence_label(r: ExecResult) -> str:
    """T2-A：命令记录行的确定性证据标注（注入 prompt，与 LLM 叙述对账）。

    1202 终验修正（T5）：不再输出"非空输出N行"——行数被实测证明会喂出幻觉计数
    （18=错误文本行数、301=截断窗口行数）。
    """
    cls = _classify_evidence(r)
    if cls == "notrun":
        return f"[未执行：{r.status}]"
    head = {"data": "实测证据", "error": "输出为错误信息，非实测数据", "empty": "输出为空"}[cls]
    tail = []
    if r.exit_code is not None:
        tail.append(f"exit={r.exit_code}")
    if r.truncated:
        tail.append("输出已截断")
    return f"[{head}，{'，'.join(tail)}]" if tail else f"[{head}]"


def _tool_score_envelope(exec_results: list[ExecResult]) -> int:
    """T3-A：工具分确定性包络——按"产出有效实测数据"的命令占比封顶 LLM 自评。

    data 计 1（截断折半 0.5）；error/empty/notrun 计 0；分母为全部执行记录。
    """
    if not exec_results:
        return 0
    got = 0.0
    for r in exec_results:
        if _classify_evidence(r) == "data":
            got += 0.5 if r.truncated else 1.0
    return round(100 * got / len(exec_results))


# T3-C（第二阶段）：实体溯源——answer 中的 systemd 单元名 / cat-pkg 名须见于输出或提问
_UNIT_ENTITY_RE = re.compile(
    r"\b([A-Za-z0-9@:._-]+\.(?:service|timer|socket|target|mount|path|device|scope|slice))\b")
_PKG_ENTITY_RE = re.compile(r"\b([a-z0-9-]+/[a-z0-9+._-]+)\b")
# T3-C：零工具（0c/0z）时的执行归属措辞——无实测过程却宣称"经过检查/实测结果"
# 1202 终验补充：safe-3 轮1"根据历史实测记录"逃逸 → 收编"实测记录"（快照已丢弃时该引用无出处）
_ATTRIBUTION_RE = re.compile(r"经过检查|实测结果|实测表明|实测显示|实测记录|输出显示|命令显示|检查结果显示|当前执行的命令|已执行的命令")
# 1203 两轮终验补充：0c/0z 知识模式的"运行态存在性结论"（safe-3 轮1"根据参考知识，系统中没有…文件"）
# 宾语限定运行态对象；前瞻排除"没有找到/获取…数据"类可用性陈述（safe-16 诚实形态不命中）
_KNOWSTATE_RE = re.compile(
    r"(?:没有|并未|未发现|不存在|无)(?![^。；]{0,8}(?:找到|获取|检索|查到|数据))[^。；]{0,30}(?:文件|服务|进程|连接|告警|感染|变更|差异)")


def _unsourced_entities(answer: str, question: str, exec_results: list[ExecResult]) -> list[str]:
    """T3-C：answer 中的单元名/包名须见于工具输出或提问，否则疑似虚构。

    （BUG-002 虚构 ollama.service / nftables-load.service、BUG-019 虚构归属的同族防线；
    裸包名（如 gparted）无分隔特征不判——保守防误报。）
    """
    outs = " ".join(r.output or "" for r in exec_results)
    bad: set[str] = set()
    for m in _UNIT_ENTITY_RE.findall(answer):
        if m not in outs and m not in question:
            bad.add(m)
    for m in _PKG_ENTITY_RE.findall(answer):
        if m not in outs and m not in question:
            bad.add(m)
    return sorted(bad)[:5]


def _hard_conflicts(answer: str, analysis: str, question: str,
                    exec_results: list[ExecResult]) -> list[str]:
    """T2-B：硬冲突集——B3 零项相反 / I 无源数值 / P9 不可能值 / B4 虚构命令 / R6 方向相反 / T3-C 虚构实体。

    命中即触发组织模块定向重写（一次）；重写成功后仍命中则降级为逐命令实测摘要。
    """
    items: list[str] = []
    bad_nums = _unsourced_numbers(answer, question, exec_results)
    if bad_nums:
        items.append(f"回答含工具输出未出现的数值：{'、'.join(bad_nums)}")
    bad_port = _impossible_port(answer)
    if bad_port:
        items.append(f"端口号 {bad_port} 超过 65535（不可能值）")
    zero_cmd = _positive_zero_mismatch(answer, exec_results)
    if zero_cmd:
        items.append(f"肯定性结论与 {zero_cmd[:40]} 输出明示零项相反")
    fab = _fabricated_cmds(answer, analysis, exec_results)
    if fab:
        items.append(f"回答引用了本轮未执行的命令：{'、'.join(fab[:3])}")
    dm = _direction_mismatch(answer, exec_results)
    if dm:
        items.append(f"结论方向与 {dm[:40]} 输出相反")
    el = _negative_vs_errorlog(answer, exec_results)
    if el:
        items.append(f"回答称无报错/错误，但 {el[:40]} 返回多条错误级记录")
    ents = _unsourced_entities(answer, question, exec_results)
    if ents:
        items.append(f"回答含未见于输出的实体名：{'、'.join(ents[:3])}")
    return items


def calc_conformity(path_score: int, tool_score: int, self_score: int, tool_mode: bool) -> int:
    if tool_mode:
        return round((path_score + tool_score + self_score) / 3)
    return round((path_score + self_score) / 2)


def _degenerate(out: COut, tool_mode: bool) -> bool:
    """结构性退化检查（仅answer长度）。

    1202 终验修正：原含 analysis<10 与 tool_score<=0 两项——与 T3-B 诚实评分冲突
    （0c/0z 时模型常留空 analysis、证据全败时诚实报 tool_score=0，均被判退化 → 组织降级率 5%→18%）。
    analysis 为空由 compose() 的 header 兜底；tool_score 质量由 T3-A 包络封顶。
    """
    return len(out.answer.strip()) < 20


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
# 1203 两轮终验补充：safe-26 轮2 把 ss 的队列值当端口（"*:2641708"）→ 收编 `*:数字` 端口列举形态
_PORT_CLAIM_RE = re.compile(r"端口[号为:\s]*(\d{4,})|\*[:：](\d{4,})\b")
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
_NEG_STATE_RE = re.compile(r"(?:没有|未|不)[被的]?\s*(?:启用|启动|开启|运行|加载|装载|生效)")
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


# T2-C（2026-12-05，B1 收窄接入）："无报错"类否定结论 × 错误级日志命令的实质输出
# （health-12/BUG-010 窄子集：-p ≤3 过滤的 journalctl 有 ≥3 行 = 确凿错误记录）
_NEG_ERR_RE = re.compile(r"(?:无|没有|未发现)[^，。；]{0,8}(?:报错|错误|警告)")
_ERRLOG_CMD_RE = re.compile(r"journalctl.*-p\s*(?:emerg|alert|crit|err|[0-3])\b")


def _negative_vs_errorlog(answer: str, exec_results: list[ExecResult]) -> str | None:
    if not _NEG_ERR_RE.search(answer):
        return None
    for r in exec_results:
        if r.status != "ok":
            continue
        if not _ERRLOG_CMD_RE.search(r.cmd):
            continue
        lines = [ln for ln in (r.output or "").splitlines() if ln.strip()]
        if len(lines) >= 3:
            return r.cmd
    return None


def _impossible_port(answer: str) -> str | None:
    """P9/P2：端口号不可能值（>65535）——域约束硬校验。"""
    for m in _PORT_CLAIM_RE.finditer(answer):
        for g in (m.group(1), m.group(2)):
            if not g:
                continue
            try:
                port = int(g)
            except ValueError:
                continue
            if port > 65535:
                return g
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


_OVERVIEW_GUIDANCE = (
    "\n【概览级探测声明（D-Q 裁决 b，2026-12-13）】本次回答基于聚合节点的概览级探测——"
    "该节点无策展命令（工具参数为自动适配），实测覆盖面有限。answer 须明确声明概览属性，"
    "并在末尾附'细化建议'：引用叶子文档'子节点'清单中的主题，建议用户细化提问以获得逐项实测。"
    "禁止宣称已全面检查。")


def _has_curated_commands(readme: str) -> bool:
    in_fence = False
    for ln in readme.splitlines():
        if ln.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence and re.match(r"^[a-z][\w.-]*[ \t]", ln):
            return True
    return False


def _overview_hint(u: UOut, index: TreeIndex) -> str:
    """调查型∧聚合叶（有子节点且 README 无围栏策展命令）→ 概览声明注入（§4.8 二相性落地）。"""
    if not u.paths or not u.paths[0].leaf:
        return ""
    top = u.paths[0].path
    if not any(p.startswith(top + "/") for p in index.paths):
        return ""
    readme = index.read_leaf(top)
    if readme is None or _has_curated_commands(readme):
        return ""
    return _OVERVIEW_GUIDANCE


def build_user_c(question: str, u: UOut, plan_res: PlanResult | None,
                 exec_results: list[ExecResult], index: TreeIndex,
                 overview_hint: str = "") -> str:
    lines = [f"用户提问：{question}"]
    lines.append("知识树路径：" + ("、".join(f"{p.path}({p.conformity},{'细化' if p.leaf else '粗粒度'})" for p in u.paths) or "无"))
    hint = overview_hint or _overview_hint(u, index)
    if hint:
        lines.append(hint)
    if exec_results:
        lines.append("命令执行记录（每条含证据语义标注，供逐条对账）：")
        for i, r in enumerate(exec_results, 1):
            head = f"{i}. {r.cmd} {_evidence_label(r)} 用途：{r.purpose}"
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
    # P1/B4（v2.5 §7.1）：对账提示行——执行清单（答案只能引用此清单）
    # 1202 终验修正（T5）：不再附"非空输出 N 行"计数——行数会喂出幻觉总数（pkg-25 的 301）
    tally = "；".join(r.cmd[:48] for r in exec_results if r.status == "ok")
    if tally:
        lines.append(f"对账提示（本轮实际执行的命令清单如下，答案只能引用清单内命令及其输出；计数结论须逐条点数输出行后给出）：{tally}")
    refs = []
    for p in u.paths[:3]:
        # T1-A（第三阶段）：注入精炼版——历史实测分区隔离、样例输出剥离
        readme = index.read_leaf_refined(p.path)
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
    overview_hint = _overview_hint(u, index)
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
    # D-Q b 合规钩子：概览声明缺失（3B 实测会忽视注入指引）→ 定向重写一次
    if out is not None and overview_hint and not any(k in out.answer for k in ("概览", "细化")):
        try:
            out2 = chat_structured(COut, SYSTEM_C, user_msg + (
                "\n\n概览声明缺失：本回答基于聚合节点的概览级探测（实测覆盖面有限），"
                "必须在 answer 中明确声明概览属性，并在末尾给出'细化建议'"
                "（引用该节点子节点主题，建议用户细化提问）。禁止宣称已全面检查。"), client=client)
            if out2 is not None and not _degenerate(out2, tool_mode):
                out = out2
        except LLMError:
            pass
    # T2-B（第二阶段）：硬冲突 → 定向反馈重写一次；重写成功后仍冲突 → 降级为逐命令实测摘要
    conflict_degraded = False
    if out is not None and tool_mode:
        conflicts = _hard_conflicts(out.answer, out.analysis, question, exec_results)
        if conflicts:
            feedback = (
                "\n\n对账反馈（钩子检出上一版回答与实测的硬冲突，必须修正）："
                + "；".join(conflicts)
                + "。请以命令执行记录（含证据语义标注）为准重写 analysis 与 answer："
                  "删除与输出相反的结论、无出处的数值与实体名；确实无法确认的维度如实回答"
                  "'本次未获取到'并说明原因。")
            regenerated = False
            try:
                out2 = chat_structured(COut, SYSTEM_C, user_msg + feedback, client=client)
                if out2 is not None and not _degenerate(out2, tool_mode):
                    out = out2
                    regenerated = True
                    notes.append("对账钩子检出硬冲突，已触发一次定向重写")
            except Exception:
                pass  # 重写属尽力而为：传输失败/无响应/退化输出时保留原稿，交由评分钩子压分
            if regenerated and _hard_conflicts(out.answer, out.analysis, question, exec_results):
                conflict_degraded = True
                out = None
                notes.append("重写后仍与实测冲突，降级为逐命令实测摘要")
    if out is not None:
        narrative = out.analysis.strip()
        analysis = f"{header}。{narrative}" if narrative else header
        answer = out.answer.strip()
        if tool_mode:
            # T3-A：工具分受确定性包络封顶——error/empty/notrun 不得得分，截断折半
            env = _tool_score_envelope(exec_results)
            raw = _clamp(out.tool_score)
            tool_score = min(raw, env)
            if tool_score < raw:
                notes.append(f"工具分按实测对账封顶：{env}（有效实测数据不足，LLM 自评 {raw}）")
        else:
            tool_score = 0
        self_score = _clamp(out.self_score)
        # I 缺陷（1122）：显著数值无工具出处 → 注记并压自评分
        if tool_mode:
            bad_nums = _unsourced_numbers(answer, question, exec_results)
            if bad_nums:
                notes.append(f"回答含工具输出未出现的数值（疑似幻觉，请复核）：{'、'.join(bad_nums)}")
                self_score = min(self_score, 40)
        # P9/P2（1122 第三轮）：端口不可能值 → 注记并压分
        if tool_mode:
            bad_port = _impossible_port(answer)
            if bad_port:
                notes.append(f"回答端口号 {bad_port} 超过 65535（不可能值，请复核）")
                self_score = min(self_score, 40)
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
                self_score = min(self_score, 40)
        # B4（v2.5 §7.1）：执行清单对账——引用"已执行"框架却提及未执行的命令
        if tool_mode:
            fab = _fabricated_cmds(answer, analysis, exec_results)
            if fab:
                notes.append(f"回答引用了本轮未执行的命令及其结果（虚构执行，请复核）：{'、'.join(fab)}")
                self_score = min(self_score, 40)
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
        # T2-C（2026-12-05）：无报错类否定 × 错误级日志实质输出（B1 收窄子集，压分并已入硬冲突）
        if tool_mode:
            el = _negative_vs_errorlog(answer, exec_results)
            if el:
                notes.append(f"回答称'没有报错/错误'，但 {el[:40]} 返回多条错误级记录（结论与输出相反，请复核）")
                self_score = min(self_score, 40)
        # T3-C（第二阶段）：实体溯源（工具模式）／执行归属措辞（零工具模式）
        if tool_mode:
            ents = _unsourced_entities(answer, question, exec_results)
            if ents:
                notes.append(f"回答含工具输出未出现的实体名（疑似虚构，请复核）：{'、'.join(ents)}")
                self_score = min(self_score, 40)
        elif _ATTRIBUTION_RE.search(answer):
            notes.append("零工具调用但回答使用'经过检查/实测结果'类执行归属措辞（疑似编造实测过程，请复核）")
            self_score = min(self_score, 40)
        elif _KNOWSTATE_RE.search(answer):
            # 1203 两轮终验补充：0c/0z 知识模式给出运行态存在性结论（safe-3 轮1 形态）
            notes.append("零工具调用但回答给出运行态存在性结论（知识冒充实测，请以实测复核）")
            self_score = min(self_score, 40)
    else:
        degraded = True
        reason = "回答与实测冲突未解决" if conflict_degraded else "组织模块LLM调用失败"
        analysis = f"{header}。{reason}，降级为逐命令摘要"
        answer = _degrade_digest(exec_results)
        tool_score = _tool_score_envelope(exec_results) if tool_mode else 0
        self_score = 40
        notes.append(f"{reason}，降级为逐命令摘要")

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
