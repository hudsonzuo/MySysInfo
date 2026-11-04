from typing import Literal
import re

from pydantic import BaseModel

from .llm import LLMError, chat_structured, make_client
from .treeindex import TreeIndex

MAX_PATHS = 3
FALLBACK_CONFORMITY = 60

STATE_PAT = re.compile(
    r"(多少|哪些|几个|什么型号|什么规格|还剩|占用|当前|现在|列出|开了|用了|版本是|多大|多快|状态|清单|日志)"
)
CONCEPT_PAT = re.compile(
    r"(什么是|指什么|为什么|原理|概念|介绍|概述|总结|思路|方法论|怎么理解|区别|详解|讲解|有哪些方面|哪些方面)"
)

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
    "选路纪律：先判定提问意图（多大/大小、版本、清单、状态、原理概念等），再结合主语选路径——"
    "意图词决定分支，主语词只是定语；主语命中某节点但意图不在该节点scope内时不得选它（参考清单中✗标记的排除项）。\n"
    "leaf判定示例：'cpu是什么型号'→true(需lscpu实测)；'装了哪些软件包'→true；'防火墙开了哪些规则'→true；"
    "'磁盘剩多少'→true；'PAM四类阶段是什么'→false(概念)；'网络排查思路'→false(方法论)。\n"
    "选路示例：'安装的内核有多大'→意图是'多大'（软件包体积），主语'内核'只是定语，"
    "应选 pkg-软件信息/大小与归属（scope含'多大'），而非 OS-基础信息/内核 下的配置/模块节点；"
    "'内核版本是多少'→用 uname -r 直接来源（✗标记已注明勿在内核配置里grep版本）。\n"
    "输出示例(domain=in)：\n"
    '{"restated":"磁盘剩余空间还有多少","domain":"in","paths":[{"path":"health-系统健康/磁盘空间","conformity":95,"leaf":true}],"expected_kids":[]}\n'
    "输出示例(domain=out)：\n"
    '{"restated":"今天天气如何","domain":"out","paths":[],"expected_kids":[]}'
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


def build_user_u(question: str, index: TreeIndex) -> str:
    return f"知识树清单：\n{index.listing_for_llm(question)}\n\n用户提问：{question}"


def _clamp(n: int) -> int:
    return max(0, min(100, int(n)))


def _seg_variants(seg: str) -> list[str]:
    vars_ = [seg]
    if "-" in seg:
        tail = seg.split("-", 1)[1]
        if len(tail) >= 2:
            vars_.append(tail)
    return vars_


def _nospace(s: str) -> str:
    return re.sub(r"\s+", "", s)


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


def _term_weight(t: str) -> int:
    return 2 if STATE_PAT.search(t) else 1


def _path_evidence(question_ns: str, path: str, index: TreeIndex, maximal: list[str] | None = None) -> int:
    if maximal is None:
        maximal = _maximal_terms(question_ns, index)
    owned = _owned_terms(path, index)
    return sum(len(t) * _term_weight(t) for t in maximal if t in owned)


def keyword_fallback(question: str, index: TreeIndex) -> list[PathScore]:
    qns = _nospace(question)
    maximal = _maximal_terms(qns, index)
    scored = []
    for p in sorted(index.paths):
        s = _path_evidence(qns, p, index, maximal)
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
    state = bool(STATE_PAT.search(question))
    concept = bool(CONCEPT_PAT.search(question))
    if state and not concept:
        return True
    if concept and not state:
        return False
    return llm_leaf


def _normalize(out: UOut, index: TreeIndex, question: str) -> UOut:
    seen: set[str] = set()
    paths: list[PathScore] = []
    for ps in out.paths:
        fixed = index.correct(ps.path) if ps.path else None
        if not fixed or fixed in seen:
            continue
        seen.add(fixed)
        paths.append(
            PathScore(path=fixed, conformity=_clamp(ps.conformity), leaf=_leaf_heuristic(question, fixed, bool(ps.leaf), index))
        )
        if len(paths) == MAX_PATHS:
            break
    qns = _nospace(question)
    maximal = _maximal_terms(qns, index)
    if len(paths) > 1:
        paths.sort(key=lambda p: -_path_evidence(qns, p.path, index, maximal))
    if paths and max((_path_evidence(qns, p.path, index, maximal) for p in paths), default=0) == 0:
        kw = keyword_fallback(question, index)
        if kw and _path_evidence(qns, kw[0].path, index, maximal) >= 4 and kw[0].path != paths[0].path:
            seen_kw = {k.path for k in kw}
            paths = (kw + [p for p in paths if p.path not in seen_kw])[:MAX_PATHS]
    if paths:
        covered: set[str] = set()
        for p in paths:
            covered |= _owned_terms(p.path, index)
        uncovered = [t for t in maximal if t not in covered]
        if uncovered:
            for k in keyword_fallback(question, index):
                if k.path in seen:
                    continue
                k_owned = _owned_terms(k.path, index)
                if not any(t in k_owned for t in uncovered):
                    continue
                paths.insert(0, k)
                seen.add(k.path)
                uncovered = [t for t in uncovered if t not in k_owned]
                if not uncovered:
                    break
            paths = paths[:MAX_PATHS]
    out.paths = paths
    if out.domain == "in" and not paths:
        fb = keyword_fallback(question, index)
        if fb:
            out.paths = fb
        else:
            out.domain = "out"
            out.expected_kids = []
    if out.domain == "out":
        kw = keyword_fallback(question, index)
        if kw and _path_evidence(qns, kw[0].path, index, maximal) >= 3:
            out.domain = "in"
            out.paths = kw
            out.expected_kids = []
        else:
            out.paths = []
    return out


def understand(question: str, index: TreeIndex, *, client=None) -> UOut:
    client = client or make_client()
    user = build_user_u(question, index)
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
        return _normalize(out, index, question)
    fb = keyword_fallback(question, index)
    if fb:
        restated = last.restated if last and last.restated else question
        return UOut(restated=restated, domain="in", paths=fb, expected_kids=[])
    return UOut(restated=question, domain="out", paths=[], expected_kids=[])
