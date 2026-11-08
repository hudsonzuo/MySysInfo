from dataclasses import dataclass, field
import os
import re

from pydantic import BaseModel

from . import config
from .executor import static_check
from .llm import LLMError, chat_structured, make_client
from .treeindex import TreeIndex
from .understanding import PathScore

SUDO_RE = re.compile(r"^\s*(sudo|doas)\s+")
SAME_BIN_CAP = 2

SYSTEM_P = (
    "你是Linux系统信息助手MySysInfo的工具规划模块。输入为用户提问、知识树叶子文档（README）、运行环境说明。"
    "输出JSON：commands为本机待执行命令列表，每条含cmd(完整命令行)与purpose(一句话用途)。\n"
    "要求：\n"
    "1. 只规划只读查询命令；严禁写文件/改配置/装软件/杀进程/提权；"
    "提问为'怎么改/如何配置/怎么修改'等方法论时，只规划查看现状的命令，修改步骤留给文字回答，"
    "禁止规划任何改变系统状态的命令（如 ip link set、nmcli connect、rfkill block）；"
    "禁止重定向到文件（丢弃式可用：2>/dev/null、2>&1、>/dev/null）；禁止后台；"
    "命令替换可用但替换体内命令同样必须只读；\n"
    "2. 优先采用README中提到的工具与参数——尤其'调查方法/工具/TOOL'段落给出的命令必须逐字优先采用，"
    "自行补充的命令至多1条；README中工具可能未安装，可用等价只读命令替代；"
    "README中尖括号<>内是占位符，必须替换为本机具体值（IP/设备名/用户名等），不得照抄；"
    "配置项/文件字段名不得臆造，只用README明确写出的字段；版本/基础属性类问题优先直接来源（uname、/proc/version 等）；"
    "列举目录条目用 ls 或 grep 提取字段（如 grep '^Name='），禁止 cat 整目录文件拼接；\n"
    "3. 管道仅用于只读过滤；每份README最多4条命令，按信息价值排序；\n"
    "4. 本机以普通用户运行且无法提权：禁止sudo/doas；README中需root的命令去掉提权前缀后照常规划，"
    "无权限时执行结果会如实转为能力拓展陈述——不得因需root而放弃整个信息维度，更不得用其他维度的信息（如容量）顶替；\n"
    "5. 系统locale可能为中文：过滤英文标签时加 LC_ALL=C 前缀（如 LC_ALL=C lscpu | grep Model）；"
    "交互式命令必须加批量参数（top -b -n 1、slabtop -o once）或改用 ps/vmstat，禁止裸 top/htop/slabtop；\n"
    "6. 问题不需要命令实测时commands留空。\n"
    "输出示例：\n"
    '{"commands":[{"cmd":"free -h","purpose":"查看内存占用"},{"cmd":"LC_ALL=C lscpu | grep Model","purpose":"CPU型号"}]}'
)


class Tool(BaseModel):
    cmd: str
    purpose: str


class POut(BaseModel):
    commands: list[Tool]


@dataclass
class PlannedCommand:
    cmd: str
    purpose: str
    source_path: str


@dataclass
class PlanResult:
    commands: list[PlannedCommand] = field(default_factory=list)
    blocked: list[tuple[str, str]] = field(default_factory=list)


def build_user_p(question: str, path: str, readme: str) -> str:
    return (
        f"用户提问：{question}\n\n"
        f"叶子文档（{path}）：\n{readme}\n\n"
        f"运行环境：本机Gentoo Linux；工具可能缺失；执行前有存在性预检与只读校验。"
    )


def _strip_sudo(cmd: str) -> str:
    while True:
        new = SUDO_RE.sub("", cmd, count=1)
        if new == cmd:
            return cmd
        cmd = new


def plan(question: str, index: TreeIndex, path_scores: list[PathScore], *, client=None) -> PlanResult:
    client = client or make_client()
    result = PlanResult()
    seen: set[str] = set()
    bin_counts: dict[str, int] = {}
    for ps in path_scores:
        if not ps.leaf:
            continue
        readme = index.read_leaf(ps.path)
        if readme is None:
            continue
        try:
            out = chat_structured(POut, SYSTEM_P, build_user_p(question, ps.path, readme), client=client)
        except LLMError:
            continue
        for t in out.commands:
            cmd = _strip_sudo(t.cmd.strip())
            if not cmd or cmd in seen:
                continue
            bin_name = os.path.basename(cmd.split()[0])
            if bin_counts.get(bin_name, 0) >= SAME_BIN_CAP:
                continue
            bin_counts[bin_name] = bin_counts.get(bin_name, 0) + 1
            ok, reason = static_check(cmd)
            if not ok:
                result.blocked.append((cmd, reason))
                continue
            seen.add(cmd)
            result.commands.append(PlannedCommand(cmd=cmd, purpose=t.purpose.strip(), source_path=ps.path))
            if len(result.commands) >= config.MAX_COMMANDS_PER_TURN:
                return result
    return result
