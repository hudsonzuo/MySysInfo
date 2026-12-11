"""TreeBuilder S3 起草（详设-TreeBuilder §4.3，唯一 LLM 环节）。

qwen3:14b + think=False + 大预算（num_ctx=16384/num_predict=8192，整文件草稿所需）；
S1 命令集封闭（提示词纪律 + W1 机械兜底）；打回回路 ≤1 轮（§4.4）；
坏 JSON 由 chat_structured 内部重试，耗尽 → 该节点 needs_human（§9，不阻塞其余节点）。
as-built：输入用原文全文而非 refine_reference 剥离版——D-T4 整文件重写要求逐字保留原文，
剥离版丢失快照表将导致 W3⑤ 必然拒绝（设计 §4.3 该句不适用于整文件模式，已记档）。
"""
from datetime import date

from pydantic import BaseModel

from mysysinfo import llm as llm_mod
from mysysinfo.treeindex import TreeIndex

from .collect import _match
from .contract import DraftEdit, NodeFinding, ProbeResult, VerifyReport
from .verify import verify as _verify

DEFAULT_MODEL = "qwen3:14b"
PROBE_OUT_CAP = 800
README_CAP = 4000
NUM_CTX = 8192
NUM_PREDICT = 3072
DRAFT_TIMEOUT_S = 300


class DraftError(Exception):
    """启动级错误（模型缺失等）——CLI 层打印求助并退出，不静默降级。"""


class DraftBatch(BaseModel):
    edits: list[DraftEdit]


class NeedsHuman(BaseModel):
    path: str
    reasons: list[str]


class DraftOutcome(BaseModel):
    drafts: list[DraftEdit] = []
    reports: list[VerifyReport] = []
    needs_human: list[NeedsHuman] = []


SYSTEM = """你是 Linux 知识树（tree/）的重建起草器。针对失效节点产出"整文件修正草稿"，\
产物由机械校验层把关（W1 命令保真 / W2 数值溯源 / W3 结构合法与未点名段落逐字保留），\
你产出的每份草稿必须能全部通过校验。

铁律（违反即被机械校验拒绝）：
1. 整文件输出：除白名单区外，原文一字不差保留（含空行、标点）。白名单区=失效点名的行、\
"## 历史实测/快照/当前环境实测"快照节、"验证："行、父节点"## 子节点"清单。\
白名单区之外禁止增删改任何字符。
2. 修坏命令：替换命令只能从"可用命令清单"（已探测 exit==0）中逐字选用；\
也可删除该坏命令行。禁止发明任何命令、参数、路径、占位符。
3. 数值：你**新写入**的每个数值必须逐字复制自探测输出，且必须在 claims 里声明来源命令\
（value + source_cmd）。原文快照区保留的旧行不发 claims（以"原文保留"豁免）。\
**探测输出可能被截断——禁止以可见行数估算总数/计数**：输出里没有逐字对应的数值就写不进新行，\
此时写**不含数值的说明行**，如"- 快照（<今日> 复测）：.desktop 数未逐字复测（探测输出无计数值）"。\
两类典型错误（都会被机械校验拒绝）：①数一数输出可见行数当计数；\
②为草稿中不存在的数值发 claims（claims 只覆盖草稿文本实际写入的新数值）。\
禁止推断、计算、编造任何数值。
4. 快照节：必须含"快照日期："行与"勿作现状"标注；快照日期更新为今日。\
**旧行 append-only——快照=历史，旧数值过时是预期状态，不是要修正的错误**：\
原快照节中以 "|" 或 "- " 开头的数据行一字不改原样保留；\
处置 output_drift 失效的唯一正确方式是**在既有快照节内追加新行**（行内标注复测日期），\
**禁止另建第二个快照节/新节**；\
若探测输出中有逐字对应的新值则写入并配 claim；若无（如计数不在输出中）则只追加说明行（不含数值）。\
修改范式（**仅示意，禁止把示例文本抄进 README**）：
原文：  快照日期：<旧日期>
        - 快照当时：<旧实测行>
草稿：  快照日期：<今日>
        - 快照当时：<旧实测行>
        - 快照（<今日> 复测）：<新实测行>
新数值的溯源声明写入 **JSON 输出的 claims 字段**（不是 README 文本行），\
每数值一条：claims = [{{"value": "<数值>", "source_cmd": "<来源命令>"}}]
5. "验证："行更新为今日（格式：验证：YYYY-MM-DD）。
6. 新建节点是**最后手段**：仅当某内容确实无法归入当前节点（当前节点主题完全不符）时才可新建，\
且只能新建二级及以下，父路径必须已存在（一级 8 节点冻结：不增、不减、不改名）；\
须同时产出父节点 README 草稿并在其"## 子节点"清单登记新节点；\
新节点 README 头部须有"定位：""来源：实测 …""验证：YYYY-MM-DD"，\
并配套 keys.md（intent/alias/keys/route/scope/not 字段逐个声明）。\
**本任务的主产出永远是目标节点自身的 README.md 整文件草稿**——\
修坏命令、更新快照、清理失效声明都在当前节点内完成，不要借新建节点转移内容。
7. 既有节点的 keys.md 一律不出草稿（既有节点只改 README）。
8. rationale 必须逐项说明修改理由与依据（引用失效证据或探测输出）。
"""


def check_model(client, model: str) -> None:
    try:
        resp = client.list()
        names = {m.get("model") or m.get("name") for m in resp.get("models", [])}
    except Exception as exc:
        raise DraftError(f"ollama 不可达：{exc}——请管理员检查 ollama 服务") from exc
    if model not in names:
        raise DraftError(
            f"模型 {model} 不在 ollama（现有：{sorted(names)}）——"
            f"请管理员拉取：sudo ollama pull {model}（纪律 T2：不静默降级到 3B）")


def _read(index: TreeIndex, path: str, cap: int) -> str:
    try:
        text = (index.root / path / "README.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return text[:cap]


def _probe_block(probes: list[ProbeResult]) -> str:
    lines = []
    for p in probes:
        out = ""
        try:
            with open(p.out_path, encoding="utf-8", errors="replace") as f:
                out = f.read(PROBE_OUT_CAP)
        except OSError:
            pass
        lines.append(f"### {p.cmd}    [exit={p.exit} status={p.status}]\n{out.rstrip()}")
    return "\n".join(lines)


_DISPOSAL = {
    "cmd_failed": "→ 处置：替换（只能从可用命令清单逐字选）或删除该命令行；若失败是环境真实状态（如未挂载），保留原样并在快照节追加复测说明行。**正文散文行（示例、判定、交叉引用）一律不改**——即使内容与被修命令相关；替换命令若不在可用命令清单（如散文里的正确写法未探测过），只能删除或保留原命令行",
    "output_drift": "→ 处置：旧行原样保留（快照=历史）。**仅当探测输出含逐字新值才追加数值行**；输出中没有逐字对应值（尤其计数类）就只追加无数值说明行或不动——禁止数输出可见行数当计数",
    "tool_missing": "→ 处置：从来源行删除该工具声明（求助清单已另行记录）",
    "file_gone": "→ 处置：从来源行删除该路径声明",
    "snapshot_stale": "→ 处置：快照日期/验证行更新为今日，旧数据行保留",
}


def _findings_block(findings: list[NodeFinding]) -> str:
    return "\n".join(f"- [{f.kind}] {f.evidence} {_DISPOSAL.get(f.kind, '')}".rstrip()
                     for f in findings)


def _closed_cmds_block(probes: list[ProbeResult]) -> str:
    ok = [p.cmd for p in probes if p.status == "ok" and p.exit == 0]
    return "\n".join(f"- {c}" for c in ok) or "（无——此时只能删除坏命令，不能替换）"


def build_user(path: str, readme: str, parent_path: str | None, parent_readme: str,
               findings: list[NodeFinding], probes: list[ProbeResult],
               today: date, feedback: list[str] | None = None) -> str:
    parts = [
        f"今日日期：{today.isoformat()}",
        f"\n## 目标节点：{path}",
        f"任务指令：产出 {path} 的 README.md 整文件修正草稿（edits[0].path 必须等于 {path}）；"
        "除非失效内容确实无处安放，禁止新建节点。",
        "\n## 原文 README（整文件，逐字保留基准）",
        readme,
    ]
    if parent_path and parent_readme:
        parts.append(f"\n## 父节点 {parent_path} 原文 README（新建兄弟节点时须同步其子节点清单）")
        parts.append(parent_readme)
    parts.append("\n## 失效报告（S2）")
    parts.append(_findings_block(findings) or "（无）")
    parts.append("\n## 探测输出（数值与事实的唯一合法来源，逐字引用）")
    parts.append(_probe_block(probes) or "（无探测）")
    parts.append("\n## 可用命令清单（已探测 exit==0，替换命令只能从这里选）")
    parts.append(_closed_cmds_block(probes))
    if feedback:
        parts.append("\n## 上一轮草稿被机械校验拒绝，理由如下（必须逐条修正）")
        parts.append("修正要诀：“未点名段落被改动/非白名单区插入”的唯一解法是把该行恢复为原文逐字内容（一字不改）；"
                     "“Claim 值未见于输出”的解法是删掉该数值或改用探测输出中逐字存在的值。")
        parts.extend(f"- {x}" for x in feedback)
    parts.append("\n请输出 JSON（含 edits 数组）。")
    return "\n".join(parts)


def draft_all(
    index: TreeIndex,
    probes: list[ProbeResult],
    findings: list[NodeFinding],
    *,
    client=None,
    model: str = DEFAULT_MODEL,
    retries: int = 2,
    path_filter: str | None = None,
    new_node_quota: int = 16,
    today: date | None = None,
    verify_fn=None,
) -> DraftOutcome:
    client = client or llm_mod.make_client(timeout_s=DRAFT_TIMEOUT_S)
    check_model(client, model)
    today = today or date.today()
    verify_fn = verify_fn or _verify
    findings_by_path: dict[str, list[NodeFinding]] = {}
    for f in findings:
        findings_by_path.setdefault(f.path, []).append(f)
    probes_by_path: dict[str, list[ProbeResult]] = {}
    for p in probes:
        probes_by_path.setdefault(p.path, []).append(p)

    outcome = DraftOutcome()
    for path in sorted(p for p in findings_by_path if _match(p, path_filter)):
        parent_path = path.rsplit("/", 1)[0] if "/" in path else None
        readme = _read(index, path, README_CAP)
        parent_readme = _read(index, parent_path, README_CAP) if parent_path and parent_path != path else ""
        leaf_findings = findings_by_path[path]
        leaf_probes = probes_by_path.get(path, [])
        user = build_user(path, readme, parent_path, parent_readme,
                          leaf_findings, leaf_probes, today)
        feedback: list[str] | None = None
        accepted = False
        terminal = False
        for _attempt in range(retries + 1):
            try:
                batch = llm_mod.chat_structured(
                    DraftBatch, SYSTEM, user, client=client, model=model,
                    think=False, num_ctx=NUM_CTX, num_predict=NUM_PREDICT,
                    retries=1)
            except llm_mod.LLMError as exc:
                outcome.needs_human.append(NeedsHuman(
                    path=path, reasons=[f"LLM 调用失败（含内部重试）：{exc}"]))
                terminal = True
                break
            if not batch.edits:
                outcome.needs_human.append(NeedsHuman(
                    path=path, reasons=["LLM 未产出任何草稿（edits 为空）"]))
                terminal = True
                break
            reports = verify_fn(index, batch.edits, probes, findings,
                                new_node_quota=new_node_quota)
            if all(r.passed for r in reports):
                outcome.drafts.extend(batch.edits)
                outcome.reports.extend(reports)
                accepted = True
                break
            feedback = [x for r in reports for x in r.rejects]
            user = build_user(path, readme, parent_path, parent_readme,
                              leaf_findings, leaf_probes, today, feedback=feedback)
        if not accepted and not terminal:
            outcome.needs_human.append(NeedsHuman(
                path=path, reasons=["打回重试耗尽，草稿未过三关"] + (feedback or [])))
    return outcome
