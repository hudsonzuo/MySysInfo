from typing import Literal
import re
import sys

from pydantic import BaseModel

from . import config
from .llm import LLMError, chat_structured, make_client
from .treeindex import TreeIndex

MAX_PATHS = 3
MAX_CANDIDATES = 8
FALLBACK_CONFORMITY = 60
VETO_CONFORMITY_CAP = 80

# D5：LEAF_PAT 只管 leaf 判定；INTENT_PAT 只管证据加权（词表未认领时的回落）
LEAF_PAT = re.compile(
    r"(多少|哪些|什么型号|什么规格|还剩|占用|当前|现在|列出|开了|用了|版本是|多大|多快|状态|清单|日志)"
)
CONCEPT_PAT = re.compile(
    r"(什么是|指什么|为什么|原理|概念|介绍|概述|总结|思路|方法论|怎么理解|区别|详解|讲解|有哪些方面|哪些方面)"
)
INTENT_PAT = re.compile(r"(多大|大小|多少|哪些|清单|版本|归属|运行态|状态|占用|水位|剩余|耗时|型号|规格)")

WEIGHT_SUBJECT = 3
WEIGHT_INTENT = 2
WEIGHT_PLAIN = 1

SYSTEM_U = (
    "你是Linux系统信息助手MySysInfo的理解模块。输入为知识树清单和用户提问，输出JSON。\n"
    "字段规则：\n"
    "restated：用一句话重述用户问题；\n"
    "domain：提问是否属于本机Linux系统信息查询域（OS/内核/软件包/启动/硬件/网络/安全/健康等），属于=in，不属于=out；\n"
    "paths：从清单中逐字选出与提问最相关的知识树路径，1~3条，按相关度排序；"
    "每条path给conformity(0~100路径契合度)与leaf(回答该路径问题是否需要执行命令查看本机实际状态："
    "询问当前值/配置/清单/状态等实测事实=true，概念解释/方法论/粗略概况=false)；\n"
    "expected_kids：当domain=out时，列出与提问沾边的一级节点名(0~n个)；domain=in时留空。\n"
    "纪律：path必须逐字取自清单，不得编造；宁缺毋滥；domain=in时paths至少1条；域外提问paths必须留空。\n"
    "选路提示：兼顾提问主语（问的是哪类对象：服务/进程/磁盘/软件包…）与提问意图（清单/大小/版本/运行态/原理…），"
    "两者须与节点职责同时对口；清单行内◇为节点职责、✗为排除指向，冲突时以✗为准。\n"
    "leaf判定示例：'cpu是什么型号'→true(需lscpu实测)；'装了哪些软件包'→true；'防火墙开了哪些规则'→true；"
    "'磁盘剩多少'→true；'PAM四类阶段是什么'→false(概念)；'网络排查思路'→false(方法论)。\n"
    "输出示例(domain=in)：\n"
    '{"restated":"磁盘剩余空间还有多少","domain":"in","paths":[{"path":"health-系统健康/磁盘空间","conformity":95,"leaf":true}],"expected_kids":[]}\n'
    "输出示例(domain=out)：\n"
    '{"restated":"今天天气如何","domain":"out","paths":[],"expected_kids":[]}'
)

SYSTEM_R = (
    "你是Linux系统信息助手MySysInfo的选路精排模块。输入为用户提问与候选节点卡片"
    "（每张卡片首行为知识树路径，◇为本节点职责范围，✗为排除项及改道指向）。\n"
    "输出JSON：paths为从候选中选出最契合提问的1~3条路径，path只填路径本身——逐字复制候选卡片的"
    "「路径：」行（不含任何其他字符），按契合度降序，每条含conformity(0~100)与leaf"
    "(回答需执行命令查看本机实际状态=true；概念解释/原理/方法论=false)。\n"
    "判定顺序：①主语——提问问的是哪类对象（服务/进程/磁盘/软件包…），对照候选subject词与◇scope；"
    "✗行明确排除的方向不得选；②意图——问它哪方面（清单/大小/版本/运行态/原理…），须与◇scope对口；"
    "③无完全对口候选时选最接近者并在conformity（可低于60）中体现，宁缺毋滥但至少1条。\n"
    "句式警示：①'X的Y有多大/多少/什么版本'且Y是软件属性（体积/文件数/版本）时，"
    "问的是**已装软件包**的属性，X只是定语——必须选包查询类节点（大小与归属/已装清单），"
    "不得选X本体节点（内核配置/内核模块等）；②'有哪些X在跑/X在不在跑'问的是X的**运行态**——"
    "按主语X选对应运行类节点（X=服务→服务/基础服务类；X=进程→进程/资源占用类；X=会话→会话/登录类），"
    "不选已装清单。\n"
    "示例：'安装的内核有多大'——主语是已装内核软件包、意图是体积→选 大小与归属；"
    "'现在哪些服务在跑'→选 基础服务/服务运行类；'哪些进程在跑'→选 资源占用/进程类。\n"
    "输出示例：\n"
    '{"paths":[{"path":"health-系统健康/磁盘空间","conformity":95,"leaf":true}]}'
)


class PathScore(BaseModel):
    path: str
    conformity: int
    leaf: bool


class UOut(BaseModel):
    restated: str
    domain: Literal["in", "out"]
    paths: list[PathScore]
    expected_kids: list[str]


class RPath(BaseModel):
    path: str
    conformity: int
    leaf: bool


class ROut(BaseModel):
    paths: list[RPath]


def build_user_u(question: str, index: TreeIndex) -> str:
    return f"知识树清单：\n{index.listing_for_llm(question)}\n\n用户提问：{question}"


def build_user_r(question: str, candidates: list[str], index: TreeIndex) -> str:
    cards = "\n\n".join(
        f"{i}. {index.candidate_brief(p)}" for i, p in enumerate(candidates, 1)
    )
    return f"用户提问：{question}\n\n候选节点卡片：\n{cards}"


def _dbg(msg: str) -> None:
    print(f"[understanding] {msg}", file=sys.stderr, flush=True)


def _clamp(n: int) -> int:
    return max(0, min(100, int(n)))


def _nospace(s: str) -> str:
    return re.sub(r"\s+", "", s)


def _seg_variants(seg: str) -> list[str]:
    vars_ = [seg]
    if "-" in seg:
        tail = seg.split("-", 1)[1]
        if len(tail) >= 2:
            vars_.append(tail)
    return vars_


def _kw_score(question_ns: str, path: str) -> int:
    s = 0
    for seg in path.split("/"):
        for v in _seg_variants(seg):
            v_ns = _nospace(v)
            if len(v_ns) >= 2 and v_ns in question_ns:
                s += len(v_ns)
    return s


def _owned_terms(path: str, index: TreeIndex) -> set[str]:
    owned = set()
    for seg in path.split("/"):
        for v in _seg_variants(seg):
            v_ns = _nospace(v)
            if len(v_ns) >= 2:
                owned.add(v_ns)
    for t in index.key_terms(path):
        t_ns = _nospace(t)
        if len(t_ns) >= 2:
            owned.add(t_ns)
    return owned


def _maximal_terms(question_ns: str, index: TreeIndex) -> list[str]:
    present: set[str] = set()
    for p in index.paths:
        for t in _owned_terms(p, index):
            if t in question_ns:
                present.add(t)
    return [t for t in present if not any(t != o and t in o for o in present)]


def _path_evidence(question_ns: str, path: str, index: TreeIndex, maximal: list[str] | None = None) -> int:
    """词类加权证据：subject×3 / intent×2 / 普通×1（D4' 召回路1）。"""
    if maximal is None:
        maximal = _maximal_terms(question_ns, index)
    owned = _owned_terms(path, index)
    tc = index.terms_by_class(path)
    subj_ns = {_nospace(t) for t in tc["subject"]}
    intent_ns = {_nospace(t) for t in tc["intent"]}
    ev = 0
    for t in maximal:
        if t not in owned:
            continue
        if t in subj_ns:
            w = WEIGHT_SUBJECT
        elif t in intent_ns:
            w = WEIGHT_INTENT
        elif INTENT_PAT.search(t):
            w = WEIGHT_INTENT
        else:
            w = WEIGHT_PLAIN
        ev += len(t) * w
    return ev


def keyword_fallback(question: str, index: TreeIndex) -> list[PathScore]:
    qns = _nospace(question)
    scored = []
    for p in sorted(index.paths):
        s = _path_evidence(qns, p, index)
        if s > 0:
            scored.append((-s, p))
    scored.sort()
    picked: list[str] = []
    for _, p in scored:
        if any(p == q or p.startswith(q + "/") or q.startswith(p + "/") for q in picked):
            continue
        picked.append(p)
        if len(picked) == MAX_PATHS:
            break
    return [PathScore(path=p, conformity=FALLBACK_CONFORMITY, leaf=index.is_leaf(p)) for p in picked]


def _leaf_heuristic(question: str, path: str, llm_leaf: bool, index: TreeIndex) -> bool:
    if not index.is_leaf(path):
        return False
    state = bool(LEAF_PAT.search(question))
    concept = bool(CONCEPT_PAT.search(question))
    if state and not concept:
        return True
    if concept and not state:
        return False
    return llm_leaf


def _leaf_fix(paths: list[PathScore], question: str, index: TreeIndex) -> list[PathScore]:
    for ps in paths:
        ps.leaf = _leaf_heuristic(question, ps.path, ps.leaf, index)
    return paths


def _normalize_paths(raw: list[PathScore], index: TreeIndex) -> list[PathScore]:
    """纠偏+去重+截断（护栏①）。"""
    seen: set[str] = set()
    out: list[PathScore] = []
    for ps in raw:
        fixed = index.correct(ps.path) if ps.path else None
        if not fixed or fixed in seen:
            continue
        seen.add(fixed)
        out.append(PathScore(path=fixed, conformity=_clamp(ps.conformity), leaf=bool(ps.leaf)))
        if len(out) == MAX_PATHS:
            break
    return out


def _recall(question: str, index: TreeIndex, direct_paths: list[str], *,
            debug: bool | None = None) -> list[str]:
    """三路并集 → 候选池 top-8（D4'）：LLM直选 ∪ 关键词证据 ∪ subject/intent 直命中。"""
    debug = config.debug_on("_recall") if debug is None else debug
    qns = _nospace(question)
    maximal = _maximal_terms(qns, index)
    if debug:
        _dbg(f"_recall: question={question!r} maximal={maximal}")
    scored: list[tuple[int, str]] = []
    for p in sorted(index.paths):
        s = _path_evidence(qns, p, index, maximal)
        if s > 0:
            scored.append((-s, p))
    r1 = [p for _, p in sorted(scored)][:5]
    if debug:
        _dbg(f"路1 词证 top5: {[(p, -s) for s, p in sorted(scored)[:5]]}")
    hits: list[tuple[int, str]] = []
    for p in sorted(index.paths):
        tc = index.terms_by_class(p)
        h = 0
        for t in tc["subject"] + tc["intent"]:
            t_ns = _nospace(t)
            if len(t_ns) >= 2 and t_ns in qns:
                h += len(t_ns)
        if h:
            hits.append((-h, p))
    r2 = [p for _, p in sorted(hits)][:5]
    if debug:
        _dbg(f"路2 直命中 top5: {[(p, -h) for h, p in sorted(hits)[:5]]}")
    out: list[str] = []
    seen: set[str] = set()
    for p in list(direct_paths) + r1 + r2:
        if p and p not in seen and index.has(p):
            seen.add(p)
            out.append(p)
        if len(out) >= MAX_CANDIDATES:
            break
    if debug:
        _dbg(f"候选池: {out}")
    return out


def _subject_hit_words(question_ns: str, index: TreeIndex) -> set[str]:
    words: set[str] = set()
    for p in index.paths:
        for t in index.terms_by_class(p)["subject"]:
            t_ns = _nospace(t)
            if len(t_ns) >= 2 and t_ns in question_ns:
                words.add(t_ns)
    return words


def _route_veto(paths: list[PathScore], question: str, index: TreeIndex) -> list[PathScore]:
    """护栏④：祖先 route 排除词命中提问主语词 → 按箭头改选（D4'/D5）。"""
    subj = _subject_hit_words(_nospace(question), index)
    if not subj:
        return paths
    out: list[PathScore] = []
    seen: set[str] = set()
    for ps in paths:
        own_subjects = {_nospace(t) for t in index.terms_by_class(ps.path)["subject"]}
        if subj & own_subjects:
            if ps.path not in seen:
                out.append(ps)
                seen.add(ps.path)
            continue
        redirect: str | None = None
        parts = ps.path.split("/")
        for i in range(len(parts) - 1, 0, -1):
            anc = "/".join(parts[:i])
            for phrase, target in index.route_entries(anc):
                if any(w in phrase for w in subj) and index.has(target) and target != ps.path:
                    redirect = target
                    break
            if redirect:
                break
        if redirect:
            if redirect not in seen:
                seen.add(redirect)
                out.append(
                    PathScore(
                        path=redirect,
                        conformity=min(ps.conformity, VETO_CONFORMITY_CAP),
                        leaf=_leaf_heuristic(question, redirect, True, index),
                    )
                )
        elif ps.path not in seen:
            out.append(ps)
            seen.add(ps.path)
    return out[:MAX_PATHS]


def _rerank(question: str, candidates: list[str], index: TreeIndex, client) -> list[PathScore] | None:
    """LLM 精排：候选带 scope/not 全文选 1~3 条；失败返回 None（走降级）。"""
    try:
        r = chat_structured(ROut, SYSTEM_R, build_user_r(question, candidates, index), client=client)
    except LLMError:
        return None
    cand_set = set(candidates)
    picks: list[PathScore] = []
    picked: set[str] = set()
    for rp in r.paths:
        raw = (rp.path or "").strip()
        fixed = None
        if raw in cand_set:
            fixed = raw
        else:
            # LLM 照抄卡片行混入词元/空白：取前缀对齐的最长候选
            hits = [c for c in candidates if raw.startswith(c)]
            fixed = max(hits, key=len) if hits else index.correct(raw)
        if fixed in cand_set and fixed not in picked:
            picked.add(fixed)
            picks.append(PathScore(path=fixed, conformity=_clamp(rp.conformity),
                                   leaf=index.is_leaf(fixed) and bool(rp.leaf)))
        if len(picks) >= MAX_PATHS:
            break
    return picks or None


def _fallback_order(direct_valid: list[PathScore], candidates: list[str]) -> list[PathScore]:
    picks: list[PathScore] = []
    seen: set[str] = set()
    for p in [ps.path for ps in direct_valid] + candidates:
        if p in seen:
            continue
        seen.add(p)
        conf = next((ps.conformity for ps in direct_valid if ps.path == p), FALLBACK_CONFORMITY)
        picks.append(PathScore(path=p, conformity=conf, leaf=True))
        if len(picks) >= MAX_PATHS:
            break
    return picks


def understand(question: str, index: TreeIndex, *, client=None) -> UOut:
    """召回-精排两段式（D4'）：直选(LLM①，召回信号) → 三路召回 → LLM精排 → 护栏(route否决+leaf启发)。"""
    client = client or make_client()
    user = build_user_u(question, index)
    direct: UOut | None = None
    last: UOut | None = None
    for _ in range(2):
        try:
            out = chat_structured(UOut, SYSTEM_U, user, client=client)
        except LLMError:
            break
        if out.domain == "in" and not out.paths:
            user += "\n\n注意：上次输出paths为空。domain=in时必须从清单中选出至少1条路径。"
            last = out
            continue
        direct = out
        break
    if direct is None:
        restated = last.restated if last and last.restated else question
        fb = keyword_fallback(question, index)
        if fb:
            return UOut(restated=restated, domain="in", paths=_route_veto(_leaf_fix(fb, question, index), question, index), expected_kids=[])
        return UOut(restated=restated, domain="out", paths=[], expected_kids=[])
    if direct.domain == "out":
        qns = _nospace(question)
        maximal = _maximal_terms(qns, index)
        kw = keyword_fallback(question, index)
        if kw and _path_evidence(qns, kw[0].path, index, maximal) >= 3:
            direct = UOut(restated=direct.restated, domain="in", paths=kw, expected_kids=[])
        else:
            direct.paths = []
            return direct
    direct_valid = _normalize_paths(direct.paths, index)
    candidates = _recall(question, index, [ps.path for ps in direct_valid])
    if not candidates:
        fb = keyword_fallback(question, index)
        if fb:
            direct.paths = _route_veto(_leaf_fix(fb, question, index), question, index)
            return direct
        direct.domain = "out"
        direct.paths = []
        return direct
    if len(candidates) > 1:
        picks = _rerank(question, candidates, index, client)
        if picks:
            direct.paths = picks
        else:
            direct.paths = _fallback_order(direct_valid, candidates)
    else:
        direct.paths = direct_valid or [
            PathScore(path=candidates[0], conformity=FALLBACK_CONFORMITY, leaf=index.is_leaf(candidates[0]))
        ]
    direct.paths = _leaf_fix(direct.paths, question, index)
    direct.paths = _route_veto(direct.paths, question, index)
    return direct
