from typing import Literal
import math
import re
import sys
import time

from pydantic import BaseModel

from . import config
from .llm import LLMError, chat_structured, make_client
from .treeindex import TreeIndex, seg_variants

MAX_PATHS = 3
MAX_CANDIDATES = 8
FALLBACK_CONFORMITY = 60
VETO_CONFORMITY_CAP = 80

# D5：LEAF_PAT 只管 leaf 判定；INTENT_PAT 只管证据加权（词表未认领时的回落）
LEAF_PAT = re.compile(
    r"(多少|哪些|什么型号|什么规格|还剩|占用|当前|现在|列出|开了|用了|版本是|多大|多快|状态|清单|日志|支持|生效|启用|激活)"
)
CONCEPT_PAT = re.compile(
    r"(什么是|指什么|为什么|原理|概念|介绍|概述|总结|思路|方法论|怎么理解|区别|详解|讲解|有哪些方面|哪些方面|"
    r"(怎么|如何)(配置|修改|设置|更换|管理|调整|更改|调优|清理|安装|卸载|启用|关闭|开启|禁用))"
)
INTENT_PAT = re.compile(r"(多大|大小|多少|哪些|清单|版本|归属|运行态|状态|占用|水位|剩余|耗时|型号|规格)")

WEIGHT_SUBJECT = 3
WEIGHT_INTENT = 2
WEIGHT_PLAIN = 1
QWORD_STOP = frozenset({"哪些", "什么", "多少", "怎么", "如何", "为什么", "哪个", "几个", "怎样", "啥"})

SYSTEM_U = (
    "你是Linux系统信息助手MySysInfo的理解模块。输入为知识树清单和用户提问，输出JSON。\n"
    "字段规则：\n"
    "restated：用一句话重述用户问题；\n"
    "domain：提问是否属于本机Linux系统信息查询域（OS/内核/软件包/启动/硬件/网络/安全/健康等），属于=in，不属于=out；\n"
    "paths：从清单中逐字选出与提问最相关的知识树路径，1~3条，按相关度排序；"
    "每条path给conformity(0~100路径契合度)与leaf(回答该路径问题是否需要执行命令查看本机实际状态："
    "询问当前值/当前配置是什么/清单/状态等实测事实=true，概念解释/方法论（怎么改/如何配置类提问）/粗略概况=false)；\n"
    "expected_kids：当domain=out时，列出与提问沾边的一级节点名(0~n个)；domain=in时留空。\n"
    "纪律：path必须逐字取自清单，不得编造；宁缺毋滥；domain=in时paths至少1条；域外提问paths必须留空。\n"
    "选路提示：兼顾提问主语（问的是哪类对象：服务/进程/磁盘/软件包…）与提问意图（清单/大小/版本/运行态/原理…），"
    "两者须与节点职责同时对口；清单行内◇为节点职责、✗为排除指向，冲突时以✗为准。\n"
    "leaf判定示例：'cpu是什么型号'→true(需lscpu实测)；'装了哪些软件包'→true；'防火墙开了哪些规则'→true；"
    "'磁盘剩多少'→true；'PAM生效了吗'→true(状态，需查本机配置与日志)；'PAM四类阶段是什么'→false(概念)；'网络排查思路'→false(方法论)。\n"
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


def _ps_brief(paths: list[PathScore]) -> list[tuple]:
    return [(ps.path, ps.conformity, ps.leaf) for ps in paths]


def _clamp(n: int) -> int:
    return max(0, min(100, int(n)))


def _safe_restated(restated: str, question: str, index: TreeIndex | None = None) -> str:
    """restated 校验（D3+F4）：字符重叠过低，或提问中的 subject 级主题词被改写丢弃（键盘≠输入法）时回退原文。"""
    if not restated:
        return question
    r, q = set(_nospace(restated)), set(_nospace(question))
    if not q or len(r & q) * 2 < len(q):
        return question
    if index is not None:
        r_ns, q_ns = _nospace(restated), _nospace(question)
        for info in index.key_info.values():
            for t in info.get("subject", []):
                t_ns = _nospace(t)
                if len(t_ns) >= 2 and t_ns in q_ns and t_ns not in r_ns:
                    return question
    return restated


def _nospace(s: str) -> str:
    return re.sub(r"\s+", "", s)


def _owned_terms(path: str, index: TreeIndex) -> set[str]:
    return index.owned_terms(path)


def _own_covered(path: str, maximal: list[str] | set[str], index: TreeIndex) -> int:
    """自有命中数：来自自有词表或末段变体的证据词元数（继承前缀段不算）。"""
    own = {_nospace(t) for t in index.key_terms(path)}
    for v in seg_variants(path.split("/")[-1]):
        own.add(_nospace(v))
    return sum(1 for t in maximal if t in own)


def _present_terms(question_ns: str, index: TreeIndex) -> set[str]:
    present: set[str] = set()
    for p in index.paths:
        for t in _owned_terms(p, index):
            if t in question_ns and t not in QWORD_STOP:
                present.add(t)
    return present


def _maximal_terms(question_ns: str, index: TreeIndex) -> list[str]:
    present = _present_terms(question_ns, index)
    return [t for t in present if not any(t != o and t in o for o in present)]


def _path_evidence(question_ns: str, path: str, index: TreeIndex, maximal: list[str] | None = None) -> float:
    """词类加权×IDF 证据：subject×3 / intent×2 / 普通×1，idf=log(N/df)（D4' 路1，P1）。"""
    if maximal is None:
        maximal = _maximal_terms(question_ns, index)
    owned = _owned_terms(path, index)
    tc = index.terms_by_class(path)
    subj_ns = {_nospace(t) for t in tc["subject"]}
    intent_ns = {_nospace(t) for t in tc["intent"]}
    df = index.term_df()
    n = len(index.paths)
    ev = 0.0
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
        idf = math.log(n / df[t]) if n and df.get(t) else 0.0
        ev += len(t) * w * idf
    return ev


def keyword_fallback(question: str, index: TreeIndex) -> list[PathScore]:
    qns = _nospace(question)
    maximal = _maximal_terms(qns, index)
    scored: list[tuple[float, int, int, str]] = []
    for p in sorted(index.paths):
        ev = _path_evidence(qns, p, index, maximal)
        if ev > 0:
            oc = _own_covered(p, maximal, index)
            scored.append((-ev, -oc, -p.count("/"), p))
    scored.sort()
    picked: list[str] = []
    ev_of: dict[str, float] = {}
    for neg_ev, _, _, p in scored:
        if any(p == q or p.startswith(q + "/") or q.startswith(p + "/") for q in picked):
            continue
        picked.append(p)
        ev_of[p] = -neg_ev
        if len(picked) == MAX_PATHS:
            break
    return [PathScore(path=p,
                      conformity=60 + min(25, int(ev_of[p])),
                      leaf=index.is_leaf(p)) for p in picked]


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
    """纠偏+去重+父子去重+截断（护栏①，P5）。"""
    seen: set[str] = set()
    out: list[PathScore] = []
    for ps in raw:
        fixed = index.correct(ps.path) if ps.path else None
        if not fixed or fixed in seen:
            continue
        if any(fixed.startswith(q + "/") or q.startswith(fixed + "/") for q in seen):
            continue
        seen.add(fixed)
        raw_ns = (ps.path or "").strip().strip("/")
        conf = _clamp(ps.conformity - 10) if fixed != raw_ns else _clamp(ps.conformity)
        out.append(PathScore(path=fixed, conformity=conf, leaf=bool(ps.leaf)))
        if len(out) == MAX_PATHS:
            break
    return out

"""召回函数，三路"""
def _recall(question: str, index: TreeIndex, direct_paths: list[str], *,
            debug: bool | None = None, client=None,
            embedder=None) -> list[str]:
    """三族并集 → 候选池 top-8（D4'+M1+E）：LLM直选 ∪ 词法证据(IDF,P1/P2) ∪ embedding余弦。"""
    debug = config.debug_on("_recall") if debug is None else debug
    if debug:
        _dbg(f"_recall: direct={direct_paths}")
    q_ns = _nospace(question)
    maximal = _maximal_terms(q_ns, index)
    if debug:
        _dbg(f"_recall: question={question!r} maximal={maximal}")
    scored: list[tuple[float, int, int, str]] = []
    for p in sorted(index.paths):
        ev = _path_evidence(q_ns, p, index, maximal)
        if ev > 0:
            oc = _own_covered(p, maximal, index)
            scored.append((-ev, -oc, -p.count("/"), p))
    scored.sort()
    r1 = [p for *_, p in scored][:MAX_CANDIDATES]
    if debug:
        _dbg(f"词证 top{MAX_CANDIDATES}: "
             f"{[(p, round(-s, 1), -c) for s, c, _, p in scored[:MAX_CANDIDATES]]}")
    r2: list[str] = []
    if embedder is not None:
        try:
            r2 = [p for p, _ in (embedder(question, index) or [])]
        except Exception:
            r2 = []
    elif client is not None:
        from .embedding import topk_paths
        picks = topk_paths(question, index, client, debug=debug)
        r2 = [p for p, _ in (picks or [])]
    if debug:
        _dbg(f"embedding top{config.EMBED_TOPK}: {r2 if r2 else '（不可用，跳过）'}")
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


def _phrase_hits(phrase: str, terms: set[str]) -> set[str]:
    ph = _nospace(phrase)
    hits: set[str] = set()
    for t in terms:
        if t in ph or (len(ph) >= 2 and ph in t):
            hits.add(t)
    return hits


_BRANCH_SPLIT = re.compile(r"[与或和、/]")


def _phrase_head_hits(phrase: str, terms: set[str]) -> tuple[str, str] | None:
    """分支中心语命中（V1）：按联合连接词拆分支，命中词须为某分支后缀（覆盖中心语）。"""
    ph = _nospace(phrase)
    for branch in _BRANCH_SPLIT.split(ph):
        branch = branch.strip()
        if len(branch) < 2:
            continue
        for t in terms:
            if len(t) >= 2 and (branch == t or branch.endswith(t)):
                return (branch, t)
    return None


def _veto_redirect(path: str, maximal: set[str], present: set[str], index: TreeIndex,
                   debug: bool = False) -> str | None:
    """改道判定：①自身route(中心语命中,V1) ②自有词元豁免 ③祖先route(present粒度) → 目标或 None。"""
    best: tuple[int, str, str, str] | None = None
    for order, (phrase, target) in enumerate(index.route_entries(path)):
        if target == path or not index.has(target):
            continue
        hit = _phrase_head_hits(phrase, maximal)
        if hit and (best is None or len(hit[1]) > len(best[2])):
            best = (order, phrase, hit[1], target)
    if best:
        if debug:
            _dbg(f"① 自身route命中(中心语): {path} 的 {best[1]!r} 中心语≈{best[2]!r} → {best[3]}")
        return best[3]
    owned = _owned_terms(path, index)
    immune = {m for m in maximal if m in owned}
    if immune:
        if debug:
            _dbg(f"② 豁免: {path} 自有词元覆盖 {sorted(immune, key=len)} → 保留")
        return None
    parts = path.split("/")
    for i in range(len(parts) - 1, 0, -1):
        anc = "/".join(parts[:i])
        for phrase, target in index.route_entries(anc):
            if target == path or not index.has(target):
                continue
            hits = _phrase_hits(phrase, present)
            if hits:
                if debug:
                    _dbg(f"③ 祖先route命中: {anc} 的 {phrase!r}∋{sorted(hits, key=len)} → {target}")
                return target
    if debug:
        _dbg(f"④ 无改道: {path} → 保留")
    return None


def _subject_backstop(paths: list[PathScore], question: str,
                      index: TreeIndex) -> list[PathScore]:
    """F3 subject 字面保底：提问含某节点 subject（≥2字）而精排未选 → len<3 时末位并入。"""
    qns = _nospace(question)
    chosen = {p.path for p in paths}
    for p in sorted(index.leaves):
        if p in chosen or len(paths) >= MAX_PATHS:
            continue
        for t in index.terms_by_class(p)["subject"]:
            t_ns = _nospace(t)
            if len(t_ns) >= 2 and t_ns in qns:
                paths.append(PathScore(path=p, conformity=FALLBACK_CONFORMITY,
                                       leaf=index.is_leaf(p)))
                break
    return paths


def _route_veto(paths: list[PathScore], question: str, index: TreeIndex, *,
                debug: bool | None = None) -> list[PathScore]:
    """护栏④：route 改道（D4'/D5）。自身route显式排除 > 自有词元豁免 > 祖先route改道。"""
    debug = config.debug_on("_route_veto") if debug is None else debug
    qns = _nospace(question)
    present = _present_terms(qns, index)
    if not present:
        if debug:
            _dbg(f"_route_veto: question={question!r} 无命中词 → 全部放行")
        return paths
    maximal = {t for t in present if not any(t != o and t in o for o in present)}
    if debug:
        _dbg(f"_route_veto: question={question!r}")
        _dbg(f"present={sorted(present, key=len)} maximal={sorted(maximal, key=len)}")
    out: list[PathScore] = []
    seen: set[str] = set()
    for ps in paths:
        redirect = _veto_redirect(ps.path, maximal, present, index, debug=debug)
        if redirect is None:
            if ps.path not in seen:
                out.append(ps)
                seen.add(ps.path)
        elif redirect not in seen:
            seen.add(redirect)
            capped = min(ps.conformity, VETO_CONFORMITY_CAP)
            out.append(
                PathScore(
                    path=redirect,
                    conformity=capped,
                    leaf=_leaf_heuristic(question, redirect, True, index),
                )
            )
            if debug:
                _dbg(f"→ 改道: {ps.path}({ps.conformity}) ⇒ {redirect}({capped})")
    out.sort(key=lambda ps: ps.conformity, reverse=True)
    if debug:
        _dbg(f"veto后: {_ps_brief(out[:MAX_PATHS])}")
    return out[:MAX_PATHS]


def _rerank(question: str, candidates: list[str], index: TreeIndex, client,
            retries: int | None = None) -> list[PathScore] | None:
    """LLM 精排：候选带 scope/not 全文选 1~3 条；失败返回 None（走降级）。"""
    try:
        r = chat_structured(ROut, SYSTEM_R, build_user_r(question, candidates, index),
                            client=client, retries=retries)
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
            if any(fixed.startswith(q + "/") or q.startswith(fixed + "/") for q in picked):
                continue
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


def understand(question: str, index: TreeIndex, *, client=None, debug: bool | None = None) -> UOut:
    """召回-精排两段式（D4'）：直选(LLM①，召回信号) → 三族召回 → LLM精排 → 护栏(route否决+leaf启发)。

    debug 级联：MYSYSINFO_DEBUG=understand 时 _recall/_route_veto 明细一并输出（全链路 trace）。
    """
    debug = config.debug_on("understand") if debug is None else debug
    cascade = debug or None
    t0 = time.monotonic()
    client = client or make_client()
    if debug:
        _dbg(f"understand: question={question!r}")

    def _finish(out: UOut) -> UOut:
        if debug:
            _dbg(f"输出: domain={out.domain} restated={out.restated!r} "
                 f"paths={_ps_brief(out.paths)} 总耗时={time.monotonic() - t0:.1f}s")
        return out

    user_U = build_user_u(question, index)
    O_direct: UOut | None = None
    O_last: UOut | None = None
    for _ in range(2):
        t_call = time.monotonic()
        try:
            out = chat_structured(UOut, SYSTEM_U, user_U, client=client)
        except LLMError:
            if debug:
                _dbg(f"直选(LLM①)调用失败 耗时={time.monotonic() - t_call:.1f}s")
            break
        if out.domain == "in" and not out.paths:
            if debug:
                _dbg(f"直选(LLM①)domain=in但paths为空 → 追加提示重试 耗时={time.monotonic() - t_call:.1f}s")
            user_U += "\n\n注意：上次输出paths为空。domain=in时必须从清单中选出至少1条路径。"
            O_last = out
            continue
        O_direct = out
        O_direct.restated = _safe_restated(O_direct.restated, question, index)
        if debug:
            _dbg(f"直选(LLM①)成功 耗时={time.monotonic() - t_call:.1f}s")
        break
    if O_direct is not None and debug:
        _dbg(f"直选(LLM①): restated={O_direct.restated!r} domain={O_direct.domain} "
             f"paths={_ps_brief(O_direct.paths)} kids={O_direct.expected_kids}")
    if O_direct is None:
        restated = _safe_restated(O_last.restated if O_last and O_last.restated else "", question, index)
        candidates = _recall(question, index, [], client=client, debug=cascade)
        paths: list[PathScore] | None = None
        if len(candidates) > 1:
            picks = _rerank(question, candidates, index, client, retries=0)
            if debug:
                _dbg(f"降级精排(LLM②单次): "
                     f"{_ps_brief(picks) if picks else '失败/无效 → 词法梯度序'}")
            paths = picks
        if paths is None:
            paths = keyword_fallback(question, index)
        if not paths and candidates:
            only = candidates[0]
            paths = [PathScore(path=only, conformity=FALLBACK_CONFORMITY, leaf=index.is_leaf(only))]
        if paths:
            guarded = _route_veto(_leaf_fix(paths, question, index), question, index, debug=cascade)
            return _finish(UOut(restated=restated, domain="in", paths=guarded, expected_kids=[]))
        if debug:
            _dbg("→ 域外(out)，无任何召回命中")
        return _finish(UOut(restated=restated, domain="out", paths=[], expected_kids=[]))
    if O_direct.domain == "out":
        qns = _nospace(question)
        maximal = _maximal_terms(qns, index)
        kw = keyword_fallback(question, index)
        ev = _path_evidence(qns, kw[0].path, index, maximal) if kw else 0
        if debug:
            _dbg(f"直选判域外 → 关键词复核: kw={_ps_brief(kw)} 首路径ev={ev}")
        if kw and ev >= 3:
            O_direct = UOut(restated=O_direct.restated, domain="in", paths=kw, expected_kids=[])
        else:
            O_direct.paths = []
            if debug:
                _dbg("→ 维持域外(out)")
            return _finish(O_direct)
    direct_valid = _normalize_paths(O_direct.paths, index)
    if debug:
        _dbg(f"直选纠偏(_normalize): {_ps_brief(direct_valid)}")
    #直选成功，然后作为一路来源，进行三路
    candidates = _recall(question, index, [ps.path for ps in direct_valid],
                         client=client, debug=cascade)
    if not candidates:
        fb = keyword_fallback(question, index)
        if debug:
            _dbg(f"候选池为空 → keyword_fallback: {_ps_brief(fb)}")
        if fb:
            O_direct.paths = _route_veto(_leaf_fix(fb, question, index), question, index, debug=cascade)
            return _finish(O_direct)
        O_direct.domain = "out"
        O_direct.paths = []
        if debug:
            _dbg("→ 域外(out)")
        return _finish(O_direct)
    if len(candidates) > 1:
        t_call = time.monotonic()
        picks = _rerank(question, candidates, index, client)
        if picks:
            O_direct.paths = picks
            if debug:
                _dbg(f"精排(LLM②): {_ps_brief(picks)} 耗时={time.monotonic() - t_call:.1f}s")
        else:
            O_direct.paths = _fallback_order(direct_valid, candidates)
            if debug:
                _dbg(f"精排失败/无效 → 降级召回序: {_ps_brief(O_direct.paths)} 耗时={time.monotonic() - t_call:.1f}s")
    else:
        O_direct.paths = direct_valid or [
            PathScore(path=candidates[0], conformity=FALLBACK_CONFORMITY, leaf=index.is_leaf(candidates[0]))
        ]
        if debug:
            _dbg(f"单候选跳过精排: {_ps_brief(O_direct.paths)}")
    O_direct.paths = _leaf_fix(O_direct.paths, question, index)
    O_direct.paths = _route_veto(O_direct.paths, question, index, debug=cascade)
    O_direct.paths = _subject_backstop(O_direct.paths, question, index)
    return _finish(O_direct)
