from types import SimpleNamespace
import re
import sys
import time

from . import config
from .composer import ComposeResult, compose, compose_out_of_domain
from .executor import ExecResult, run_all, run
from .llm import LLM_STATS, make_client, reset_llm_stats, set_phase
from .planner import PlanResult, plan, retry_adapt_with_hints
from .treeindex import TreeIndex
from .understanding import understand


def _dbg(msg: str) -> None:
    print(f"[agent] {msg}", file=sys.stderr, flush=True)


# L5（v2.7 §5.5）：值域提示类错误特征——输出含合法值线索的命令错误
_VALUE_HINT_RE = re.compile(
    r"未知列|unknown column|invalid option|unknown option|"
    r"Use -t help|available columns|unknown.*type|not recognized|"
    r"可用值|allowed values|Available unit types"
)


def _is_value_hint_error(r: ExecResult) -> bool:
    """L5 (v2.7 §5.5)：exit≠0 且输出含值域提示。

    区别于 grep 类零匹配（exit=1 输出 "0"/空——特征词不命中）。
    """
    if r.status != "ok" or r.exit_code in (0, None):
        return False
    out = r.output or ""
    if not out.strip():
        return False
    return bool(_VALUE_HINT_RE.search(out))


def _loop_decision(plan_res: PlanResult | None,
                   exec_results: list[ExecResult]) -> tuple[bool, list[tuple[str, str]], set[str], set[str]]:
    """D8+L5 触发判定：触发={blocked,missing} ∪ L5={exit≠0∧值域提示}；timeout/普通exit≠0 仅入上下文（§5.5 口径）。"""
    blocked = list(plan_res.blocked) if plan_res else []
    missing = [(r.cmd, f"工具未安装：{r.missing_bin}") for r in exec_results if r.status == "missing"]
    # L5 (v2.7 §5.5)：值域提示类失败触发回路，错误输出作为失败上下文
    value_hints = [(r.cmd, f"参数错误（值域线索，含合法值清单）：{(r.output or '')[:120]}")
                   for r in exec_results if _is_value_hint_error(r)]
    context = blocked + missing + value_hints + [
        (r.cmd, f"status={r.status} exit={r.exit_code}")
        for r in exec_results
        if r.status == "timeout" or (r.status == "ok" and r.exit_code not in (0, None))
    ]
    trigger = bool(blocked or missing or value_hints)
    exclude: set[str] = {pc.cmd for pc in plan_res.commands} if plan_res else set()
    exclude |= {c for c, _ in blocked}
    missing_bins: set[str] = set()
    for r in exec_results:
        if r.status == "missing" and r.missing_bin:
            missing_bins.update(r.missing_bin.split(","))
    return trigger, context, exclude, missing_bins


def _uses_missing_bin(pc, missing_bins: set[str]) -> bool:
    return bool(pc.tool and any(s.name in missing_bins for s in pc.tool.segs))


def _collab_compose(restated: str, res) -> ComposeResult:
    reply = (
        f"【问题】{restated}\n"
        f"【分析与工具调用】该问题超出本agent能力域，已委托 {res.peer_id} 查证（task {res.task_id}）\n"
        f"【回答】{res.reply}\n"
        f"【符合度】{res.conformity}%（沿用应答方自报符合度）"
    )
    return ComposeResult(reply=reply, conformity=res.conformity, path_score=0, tool_score=0,
                         self_score=res.conformity, tool_mode=False, capability_notes=[],
                         answer=res.reply, analysis=f"协作委托 {res.peer_id}")


class Agent:
    def __init__(self, index: TreeIndex | None = None, client=None, collab_client=None):
        self.index = index or TreeIndex()
        self.client = client
        self.collab_client = collab_client
        self.last = SimpleNamespace(u=None, plan=None, exec=[], collab=None)

    def _plan_and_run(self, question: str, u_out):
        debug = config.debug_on("plan")
        t0 = time.monotonic()
        cascade = debug or None
        plan_res = None
        exec_results: list[ExecResult] = []
        if not any(p.leaf for p in u_out.paths):
            if debug:
                _dbg("无 leaf 路径 → 跳过 P/E")
            return plan_res, exec_results
        if debug:
            _dbg(f"leaf 路径 {[p.path for p in u_out.paths if p.leaf]} → plan()")
        plan_res = plan(question, self.index, u_out.paths, client=self.client,
                        debug=cascade)
        if plan_res is not None:
            # v2.4（§5.5）：不变量显式暴露——plan() 截断失效时炸出而非静默吞掉
            assert len(plan_res.commands) <= config.MAX_COMMANDS_PER_TURN, (
                f"plan() 截断失效：命令数 {len(plan_res.commands)} 超过执行总帽 "
                f"{config.MAX_COMMANDS_PER_TURN}")
        if debug:
            _dbg(f"S1 结果: {len(plan_res.commands)} 条命令, {len(plan_res.blocked)} 被拦"
                 f"  耗时={time.monotonic() - t0:.1f}s")
        if plan_res.commands:
            exec_results = run_all(plan_res.commands)
            if debug:
                for r in exec_results:
                    _dbg(f"  exec [{r.status}] exit={r.exit_code} {r.cmd[:60]}")
        # v2.4（§5.5）：有效执行记账——missing 未执行（零耗时/不进上下文），不占预算
        executed = sum(1 for r in exec_results if r.status != "missing")
        budget_left = config.MAX_COMMANDS_PER_TURN - executed
        # L5 (v2.7 §5.5)：目标性 S2 重试——值域提示类错误不走全量重规划（成本低）
        l5_cap = 2  # 每轮最多 L5 重试次数
        # v2.8：exclude 须先于 L5 判重构造（原在 _loop_decision 才赋值 → UnboundLocalError）
        exclude = {pc.cmd for pc in plan_res.commands} | {c for c, _ in plan_res.blocked}
        for r in exec_results[:]:
            if l5_cap <= 0 or budget_left <= 0:
                break
            if not _is_value_hint_error(r):
                continue
            corrected = retry_adapt_with_hints(
                question, r.cmd, r.output or "", self.client)
            if corrected and corrected.cmd not in exclude:
                if debug:
                    _dbg(f"  L5 重试: {r.cmd[:40]} → {corrected.cmd[:40]}")
                new_result = run(corrected.cmd, corrected.purpose)
                exec_results.append(new_result)
                plan_res.commands.append(corrected)
                exclude.add(corrected.cmd)
                budget_left -= 1
                l5_cap -= 1
                if new_result.status == "ok" and new_result.exit_code == 0:
                    if debug:
                        _dbg(f"  L5 成功: {corrected.cmd[:40]}")
                else:
                    if debug:
                        _dbg(f"  L5 仍失败: exit={new_result.exit_code}")
            else:
                if debug:
                    _dbg(f"  L5 无修正（S2 未产或已排除）")
        trigger, failures, exclude, missing_bins = _loop_decision(plan_res, exec_results)
        if debug:
            _dbg(f"D8 回路判定: trigger={trigger} budget_left={budget_left} "
                 f"(执行 {executed}/{len(plan_res.commands)} 计划) "
                 f"failures={len(failures)} missing_bins={missing_bins or '无'}")
        if not (trigger and budget_left > 0):
            if debug:
                _dbg(f"总耗时={time.monotonic() - t0:.1f}s")
            return plan_res, exec_results
        # v2.4（§5.5）：尝试帽（含 missing 的计划数）——D8 循环化前置条件，单轮下防御性
        if len(plan_res.commands) >= config.MAX_ATTEMPTS_PER_TURN:
            if debug:
                _dbg(f"尝试帽 {config.MAX_ATTEMPTS_PER_TURN} 已满，停止重规划")
            return plan_res, exec_results
        if debug:
            _dbg(f"→ 重规划（排除 {len(exclude)} 条已试命令, "
                 f"失败上下文 {len(failures)} 条）")
        plan2 = plan(question, self.index, u_out.paths, client=self.client,
                     previous_failures=failures, exclude=exclude, debug=cascade)
        new_cmds = [pc for pc in plan2.commands
                    if pc.cmd not in exclude and not _uses_missing_bin(pc, missing_bins)]
        new_cmds = new_cmds[:budget_left]
        if debug:
            _dbg(f"重规划产出 {len(plan2.commands)} 条 → 过滤后新增 {len(new_cmds)} 条")
        if not new_cmds:
            if debug:
                _dbg(f"无新增 → 不执行  总耗时={time.monotonic() - t0:.1f}s")
            return plan_res, exec_results
        exec_results = exec_results + run_all(new_cmds)
        plan_res.commands = plan_res.commands + new_cmds
        seen_blocked = {b[0] for b in plan_res.blocked}
        plan_res.blocked = plan_res.blocked + [b for b in plan2.blocked if b[0] not in seen_blocked]
        if debug:
            for r in exec_results[len(exec_results) - len(new_cmds):]:
                _dbg(f"  exec+ [{r.status}] exit={r.exit_code} {r.cmd[:60]}")
            _dbg(f"合并后: {len(plan_res.commands)} 条命令, {len(exec_results)} 条执行记录"
                 f"  总耗时={time.monotonic() - t0:.1f}s")
        return plan_res, exec_results

    def chat(self, question: str, force_collab: bool = False) -> ComposeResult:
        timing = config.debug_on("timing")
        reset_llm_stats()
        t_start = time.monotonic()
        set_phase("U")
        u_s = understand(question, self.index, client=self.client)
        t_u = time.monotonic() - t_start
        restated = u_s.restated or question
        if (u_s.domain == "out" or force_collab) and self.collab_client is not None:
            res = self.collab_client.ask_around(question, u_s.expected_kids or None)
            if res is not None:
                self.last = SimpleNamespace(u=u_s, plan=None, exec=[], collab={
                    "peer_id": res.peer_id, "task_id": res.task_id, "question": question,
                    "conformity": res.conformity, "reply_brief": res.reply[:200],
                })
                return _collab_compose(restated, res)
            collab = {"unmet": True, "question": question}
            self.last = SimpleNamespace(u=u_s, plan=None, exec=[], collab=collab)
            note = "（协作未达成：无应答agent，降级处理）" if u_s.domain == "out" else "（协作未达成，转本agent自行处理）"
            if u_s.domain == "out":
                return compose_out_of_domain(question, restated=restated, collab_note=note)
        elif u_s.domain == "out":
            self.last = SimpleNamespace(u=u_s, plan=None, exec=[], collab=None)
            return compose_out_of_domain(question, restated=restated)
        set_phase("P")
        plan_res, exec_results = self._plan_and_run(question, u_s)
        t_pe = time.monotonic() - t_start - t_u
        self.last = SimpleNamespace(u=u_s, plan=plan_res, exec=exec_results, collab=None)
        set_phase("C")
        result = compose(question, u_s, plan_res, exec_results, index=self.index, client=self.client)
        if timing:
            self._print_timing(t_u, t_pe, time.monotonic() - t_start - t_u - t_pe,
                               exec_results, time.monotonic() - t_start)
        return result

    @staticmethod
    def _print_timing(t_u: float, t_pe: float, t_c: float,
                      exec_results: list, total: float) -> None:
        e_ms = sum(r.duration_ms for r in exec_results)

        def phase_llm_wall(phase):
            return sum(s["wall_ms"] for s in LLM_STATS if s["phase"] == phase) / 1000

        parts = [f"U={t_u:.1f}s（LLM 墙钟 {phase_llm_wall('U'):.1f} + 非LLM {t_u - phase_llm_wall('U'):.1f}）"]
        parts.append(f"P/E={t_pe:.1f}s（LLM 墙钟 {phase_llm_wall('P'):.1f}；E 执行 {e_ms / 1000:.1f}s / {len(exec_results)} 条）")
        parts.append(f"C={t_c:.1f}s（LLM 墙钟 {phase_llm_wall('C'):.1f}）")
        _dbg(f"耗时分解: {' | '.join(parts)} | 总={total:.1f}s")
        if LLM_STATS:
            pt = sum(s["prompt_toks"] or 0 for s in LLM_STATS)
            et = sum(s["eval_toks"] or 0 for s in LLM_STATS)
            ems = sum(s["eval_ms"] for s in LLM_STATS)
            rate = et / (ems / 1000) if ems > 0 and et else 0
            gap = sum(s["wall_ms"] - s["prompt_ms"] - s["eval_ms"] - s["load_ms"]
                      for s in LLM_STATS) / 1000
            _dbg(f"LLM: {len(LLM_STATS)} 次调用，prompt {pt} tok / eval {et} tok，"
                 f"eval 均速 {rate:.0f} tok/s；墙钟-报告差（队列/HTTP）{gap:.1f}s")
            for i, s in enumerate(LLM_STATS, 1):
                _dbg(f"  #{i}[{s['phase']}] {s['model']}:"
                     f" 墙钟 {s['wall_ms'] / 1000:.1f}s"
                     f"（载 {s['load_ms'] / 1000:.1f}｜prompt评 {s['prompt_ms'] / 1000:.1f}｜生成 {s['eval_ms'] / 1000:.1f}）"
                     f" prompt {s['prompt_toks']} tok eval {s['eval_toks']} tok")
