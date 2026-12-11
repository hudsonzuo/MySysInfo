"""TreeBuilder 契约（详设-TreeBuilder §3）：五段流水线数据模型。

ProbeResult(S1 采集) / NodeFinding(S2 失效) / DraftEdit+Claim(S3 起草) /
GateResult+VerifyReport(S4 校验)——pydantic v2，字段必填防语法约束下最小输出。
"""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, field_validator, model_validator

ProbeStatus = Literal["ok", "missing", "timeout", "denied"]
FindingKind = Literal["cmd_failed", "output_drift", "tool_missing", "file_gone", "snapshot_stale"]
DraftFile = Literal["README.md", "keys.md"]
GateName = Literal["W1", "W2", "W3"]


class ProbeResult(BaseModel):
    path: str                          # tree 路径串，如 pkg-软件信息/已装清单
    cmd: str                           # 再验证命令原文
    exit: int | None                   # None=超时/缺失
    status: ProbeStatus
    out_path: str                      # 实测输出存档文件（逐字节，供 W2 溯源）
    ran_at: datetime

    @field_validator("path", "cmd", "out_path")
    @classmethod
    def _nonempty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不可为空")
        return v

    @model_validator(mode="after")
    def _exit_status_consistent(self) -> "ProbeResult":
        if self.status in ("missing", "timeout") and self.exit is not None:
            raise ValueError(f"status={self.status} 时 exit 须为 None")
        if self.status in ("ok", "denied") and self.exit is None:
            raise ValueError(f"status={self.status} 时 exit 须为整数")
        return self


class NodeFinding(BaseModel):
    path: str
    kind: FindingKind
    evidence: str                      # diff 证据行（含新旧两侧）

    @field_validator("path", "evidence")
    @classmethod
    def _nonempty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不可为空")
        return v


class Claim(BaseModel):
    value: str                         # 数值/路径/包名/版本串
    source_cmd: str                    # 声称来自哪条再验证命令

    @field_validator("value", "source_cmd")
    @classmethod
    def _nonempty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不可为空")
        return v


class DraftEdit(BaseModel):
    path: str
    file: DraftFile
    new_text: str                      # 整文件草稿（D-T4；diff 生成交给 git）
    rationale: str                     # T5 纪律：无 rationale 的草稿作废
    claims: list[Claim] = []

    @field_validator("path", "new_text", "rationale")
    @classmethod
    def _nonempty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不可为空")
        return v


class GateResult(BaseModel):
    passed: bool
    rejects: list[str] = []            # 该关未过项证据（打回 S3 的依据）


class VerifyReport(BaseModel):
    path: str
    passed: bool
    gates: dict[GateName, GateResult]
    rejects: list[str] = []            # 汇总未过项证据

    @field_validator("gates")
    @classmethod
    def _gates_complete(cls, v: dict) -> dict:
        missing = {"W1", "W2", "W3"} - set(v)
        if missing:
            raise ValueError(f"三关必须齐全，缺 {sorted(missing)}")
        return v

    @model_validator(mode="after")
    def _passed_consistent(self) -> "VerifyReport":
        if self.passed and any(not g.passed for g in self.gates.values()):
            raise ValueError("passed=true 与存在未过关矛盾")
        return self
