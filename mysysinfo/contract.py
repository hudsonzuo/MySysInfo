"""P 阶段目标契约（详设 §5.3，D7 载体）：Tool 段列表模型。

CmdSeg{name,args} / Tool{segs,env,discard,purpose}：管道即段链；
序列化为唯一权威 canonical 串（Tool.cmd）；README 导入器把策展命令行解析为段列表
（shlex 解析链的良性复用：审查端退役、导入端上岗）。
"""
import re
import shlex
from typing import Literal

from pydantic import BaseModel, field_validator

DISCARD_VALUES = ("", "2>/dev/null", ">/dev/null", "2>&1")
PLACEHOLDER_RE = re.compile(r"<[^>]+>")
_BARE_PH = re.compile(r"^[A-Z][A-Z0-9_]{1,}$")
_DEV_PH = re.compile(r"^/(dev|sys)/\w*[A-Z]\w*$")
INTERACTIVE_BINS = frozenset({"top", "htop", "slabtop", "watch", "less", "more"})
ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
_KV_ONLY = re.compile("^[A-Za-z_][\w.\-]*=[^\s]*$")
_PH_RE = re.compile(r"<([^<>\s]+)>")
_PH_BACK = re.compile(r"^__PH_(.*)__$")
SPLIT_OPS = (";", "&&", "||")


_GLOB_SAFE = re.compile(r"^[\w.\*?/-]+$")
_GLOB_PATH = re.compile(r"^[\w.\*?/-]*/[\w.\*?/-]+$")


def _fmt_arg(a: str) -> str:
    if _PH_RE.fullmatch(a):
        return a
    if "*" in a and "/" in a and _GLOB_PATH.fullmatch(a):
        return a
    return shlex.quote(a)


class CmdSeg(BaseModel):
    name: str
    args: list[str] = []

    @field_validator("name")
    @classmethod
    def _name_ok(cls, v: str) -> str:
        if not _NAME_RE.fullmatch(v):
            raise ValueError(f"name 须为裸 bin 名（字符白名单外）：{v!r}")
        return v

    @field_validator("args")
    @classmethod
    def _args_ok(cls, v: list[str]) -> list[str]:
        for a in v:
            if "\n" in a or "\r" in a:
                raise ValueError("args 禁含换行")
            # O6 缺陷（1122 第二轮）：LLM 输出可能夹带控制字符（如 \x08）逃逸静态检查
            if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in a):
                raise ValueError(f"args 禁含控制字符：{a!r}")
        return v


class Tool(BaseModel):
    segs: list[CmdSeg]
    env: dict[str, str] = {}
    discard: Literal[DISCARD_VALUES] = ""
    purpose: str = ""

    @field_validator("segs")
    @classmethod
    def _segs_ok(cls, v: list[CmdSeg]) -> list[CmdSeg]:
        if not 1 <= len(v) <= 4:
            raise ValueError(f"管道深度须 1~4 段：{len(v)}")
        return v

    @field_validator("env")
    @classmethod
    def _env_ok(cls, v: dict[str, str]) -> dict[str, str]:
        for k, val in v.items():
            if not ENV_KEY_RE.match(k):
                raise ValueError(f"env 键非法：{k!r}")
            if "\n" in val or "\r" in val:
                raise ValueError("env 值禁含换行")
        return v

    @property
    def cmd(self) -> str:
        env = " ".join(f"{k}={shlex.quote(val)}" for k, val in self.env.items())
        chain = " | ".join(
            " ".join([seg.name] + [_fmt_arg(a) for a in seg.args]) for seg in self.segs
        )
        s = " ".join(x for x in [env, chain] if x)
        return f"{s} {self.discard}".strip() if self.discard else s

    def needs_adapt(self) -> bool:
        if any(PLACEHOLDER_RE.search(a) for seg in self.segs for a in seg.args):
            return True
        if any(_BARE_PH.fullmatch(a) or _DEV_PH.fullmatch(a)
               for seg in self.segs for a in seg.args):
            return True
        return any(seg.name in INTERACTIVE_BINS for seg in self.segs)


class StagedTool(BaseModel):
    tool: Tool
    source: Literal["readme", "self"] = "readme"
    needs_adapt: bool = False


class S1Out(BaseModel):
    tools: list[StagedTool] = []


class S2Out(BaseModel):
    commands: list[Tool] = []


def _strip_discard(tokens: list[str]) -> tuple[list[str], str]:
    n = len(tokens)
    if n >= 3 and tokens[-3] == "2" and tokens[-2] == ">" and tokens[-1] == "/dev/null":
        return tokens[:-3], "2>/dev/null"
    if n >= 3 and tokens[-3] == "2" and tokens[-2] == ">&" and tokens[-1] == "1":
        return tokens[:-3], "2>&1"
    if n >= 2 and tokens[-2] == ">" and tokens[-1] == "/dev/null":
        return tokens[:-2], ">/dev/null"
    return tokens, ""


def import_tools(line: str, purpose: str = "") -> list[Tool]:
    """README 命令行 → Tool 列表。

    `;`/`&&`/`||` 拆多条（语义反升，详设 §5.3）；文件重定向/替换体/后台/不可解析 → 整行拒（[]）。
    """
    from .executor import _tokenize

    line = _PH_RE.sub(lambda m: f"__PH_{m.group(1)}__", line.strip())
    try:
        tokens = _tokenize(line)
    except ValueError:
        return []
    if not tokens:
        return []
    pipelines: list[list[list[str]]] = []
    cur_pipe: list[list[str]] = []
    cur_seg: list[str] = []
    for t in tokens:
        if t in ("|",):
            if cur_seg:
                cur_pipe.append(cur_seg)
                cur_seg = []
        elif t in SPLIT_OPS:
            if cur_seg:
                cur_pipe.append(cur_seg)
                cur_seg = []
            if cur_pipe:
                pipelines.append(cur_pipe)
                cur_pipe = []
        elif t == "&":
            return []
        else:
            cur_seg.append(t)
    if cur_seg:
        cur_pipe.append(cur_seg)
    if cur_pipe:
        pipelines.append(cur_pipe)

    tools: list[Tool] = []
    for pi, pipe in enumerate(pipelines):
        try:
            head = pipe[0]
            env: dict[str, str] = {}
            while head and "=" in head[0] and ENV_KEY_RE.match(head[0].split("=", 1)[0]):
                k, v = head[0].split("=", 1)
                env[k] = v
                head = head[1:]
            segs_toks = [head] + pipe[1:]
            discards: set[str] = set()
            for i, seg in enumerate(segs_toks):
                segs_toks[i], d = _strip_discard(seg)
                if d:
                    discards.add(d)
            if len(discards) > 1:
                return []
            discard = discards.pop() if discards else ""
            for seg_toks in segs_toks:
                if not seg_toks:
                    return []
                if any(t in (">", ">>", "<>", ">&", "<<", ">|") for t in seg_toks):
                    return []
                if any("`" in t or t.startswith("$(") or t in ("(", ")") for t in seg_toks):
                    return []
            while (len(segs_toks[0]) >= 2 and segs_toks[0][0] in ("sudo", "doas")
                   and not segs_toks[0][1].startswith("-")):
                segs_toks[0] = segs_toks[0][1:]
            segs = [CmdSeg(name=toks[0], args=[_PH_BACK.sub(r"<\1>", a) for a in toks[1:]])
                    for toks in segs_toks if toks]
            if not segs:
                return []
            tools.append(Tool(segs=segs, env=env if pi == 0 else {}, discard=discard, purpose=purpose))
        except ValueError:
            return []
    return tools
