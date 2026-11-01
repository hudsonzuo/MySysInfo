from types import SimpleNamespace

from .composer import ComposeResult, compose, compose_out_of_domain
from .llm import make_client
from .planner import plan
from .executor import run_all
from .treeindex import TreeIndex
from .understanding import understand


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

    def chat(self, question: str, force_collab: bool = False) -> ComposeResult:
        u = understand(question, self.index, client=self.client)
        restated = u.restated or question
        if (u.domain == "out" or force_collab) and self.collab_client is not None:
            res = self.collab_client.ask_around(question, u.expected_kids or None)
            if res is not None:
                self.last = SimpleNamespace(u=u, plan=None, exec=[], collab={
                    "peer_id": res.peer_id, "task_id": res.task_id, "question": question,
                    "conformity": res.conformity, "reply_brief": res.reply[:200],
                })
                return _collab_compose(restated, res)
            collab = {"unmet": True, "question": question}
            self.last = SimpleNamespace(u=u, plan=None, exec=[], collab=collab)
            note = "（协作未达成：无应答agent，降级处理）" if u.domain == "out" else "（协作未达成，转本agent自行处理）"
            if u.domain == "out":
                return compose_out_of_domain(question, restated=restated, collab_note=note)
        elif u.domain == "out":
            self.last = SimpleNamespace(u=u, plan=None, exec=[], collab=None)
            return compose_out_of_domain(question, restated=restated)
        leaf_paths = [p for p in u.paths if p.leaf]
        plan_res = None
        exec_results = []
        if leaf_paths:
            plan_res = plan(question, self.index, u.paths, client=self.client)
            if plan_res.commands:
                exec_results = run_all(plan_res.commands)
        self.last = SimpleNamespace(u=u, plan=plan_res, exec=exec_results, collab=None)
        return compose(question, u, plan_res, exec_results, index=self.index, client=self.client)
