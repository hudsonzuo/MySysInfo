# TreeBuilder 详细设计 —— tree 知识库重建/更新辅助 agent

| 项 | 内容 |
|---|---|
| 文档版本 | v1.1（T0~T7 已交付；含 2026-12-12 修订：T7 后缺陷修复、处置核对、§12 指向化、T8/T9 计划增补） |
| 编制日期 | 2026-12-08 |
| 适用范围 | tree/ 知识库的巡检、更新草稿、新环境重建的辅助agent（**维护态工具，非运行态服务**） |
| 编制 | opencode 辅助 |
| 审核 | ______ |

**项目给定约束**（源自 AGENTS.md 与既有讨论裁决）：
1. AGENTS.md 明言 agent 纪律按 agent 划定（"和其他agent没有关系"）——TreeBuilder 拥有**独立纪律**，不受 MySysInfo"写权限仅限会话"约束；
2. tree/ 历史构建方式为"人写树、机器评测树、人按缺陷改树"（git 史实证），TreeBuilder 只升级其中"机器"角色；
3. LLM 能力裁决（2026-12-08 讨论）：本机 3B 不满足事实忠实/成败判定/命令保真（BUG-012/013、bugs_collection:701 实证），起草换 14B，**校验层为纯代码**；
4. 硬件预算：RTX 3060 12GB / RAM 16GB → qwen3:14b Q4（~9GB VRAM）可全量进 GPU；32B 级不可行。

---

## 0. 红线与裁决记录（已确认，本文档遵循）

### 0.1 两条红线（最高裁决，仅可由管理员明示修订）

| # | 红线 | 理由 |
|---|---|---|
| R1 | **不入 MySysInfo 运行时回路**：TreeBuilder 仅由管理员显式触发，MySysInfo 答题过程中发现的"知识缺口"只能终端打印求助，不得自动改树 | 无终审的自证回路：改树→下轮引用→错误持久化并自我强化 |
| R2 | **不落盘**：产出止于 git 工作区草稿 + patch 报告，commit/push 由管理员完成；**节点删除/改名、既有节点 keys 意图词与 scope/not 边界修改只出建议不出结果**；二级及以下**新增节点**免人裁决纳入草稿（D-T1），与整文件重写（D-T4）同受三关校验+git 终审双闸 | commit 终审不可让渡；删/改名/既有 keys 策展无机械校验手段；新增子节点免人裁决不等于免校验——W1~W3+护栏 N1~N6 兜底，git 终审仍在 |

### 0.2 裁决记录（2026-12-09 管理员确认）

| # | 事项 | 裁决 | 影响 |
|---|---|---|---|
| D-T1 | `rebuild` 是否允许 agent 产"建议新增节点"清单 | **超出原 a/b 两案：二级及以下子节点新增无需人裁决**；一级节点 8 个冻结——不增、不减、不改名 | R2 修订；§4.4 增新增节点护栏 N1~N6；删除/改名节点仍只出建议 |
| D-T2 | 多agent信道接入排期 | **b：永久纯 CLI**，不接入信道 | §8 存档备查；MySysInfo 求助维持终端打印 |
| D-T3 | snapshot_stale 阈值 | **固定 90 天**，不做一级节点差异化 | §4.2 维持；CLI 可调参数保留 |
| D-T4 | 起草整文件 vs 分段草稿 | **整文件**；附带安全垫：未点名段落逐字保留（W3 新增规则） | §4.3/§4.4 扩展；既有节点 keys.md 不产草稿（变更只入建议报告） |

---

## 1. 定位与总体架构

### 1.1 定位

| 项 | 内容 |
|---|---|
| 形态 | 单机命令行维护工具，CLI 触发，跑完即退，不常驻 |
| 触发者 | 管理员（新部署/周期巡检/缺陷驱动补叶子三种场景） |
| 与 MySysInfo 关系 | 同仓独立模块；**错峰运行**（重建期间 MySysInfo 闲置）；永久纯 CLI，不接入多agent信道（D-T2） |
| 模型 | qwen3:14b（仅起草 S3）；校验层零 LLM；3B 不参与 |

### 1.2 五段流水线

```
管理员触发：treebuilder <mode> [路径过滤器]
  │
  ▼ S1 采集 collect：遍历叶子 README → 提取"再验证命令" → 复用 executor 执行
  │     产物：ProbeResult 清单（实测输出存档 ~/.local/share/treebuilder/probes/）
  ▼ S2 比对 compare：新实测 vs README 既有快照/命令 → diff 定位失效节点
  │     产物：失效报告（节点、失效类型、证据行）
  ▼ S3 起草 draft：LLM(14B) 对失效节点生成修正草稿（README 正文/快照表；
  │     可新建二级及以下节点，一级冻结——D-T1）
  │     产物：DraftEdit 清单（含 rationale；新节点含 keys.md）
  ▼ S4 校验 verify：纯代码三关（W1 命令保真/W2 数值溯源/W3 结构合法）
  │     产物：VerifyReport（不通过→带证据打回 S3 重试 ≤1 轮，再败→标记人工处理）
  ▼ S5 交付 patch：写入 git 工作区（不 commit）→ 生成 diff 报告 + 求助/缺口清单
  │     终点：管理员逐 hunk 审阅 → git add/commit
```

### 1.3 目录与模块划分

```
MySysInfo.agent/
├── treebuilder/              # 本 agent（独立包，不 import mysysinfo 的 U/P/C）
│   ├── cli.py                # 入口：模式/参数解析
│   ├── collect.py            # S1：提取再验证命令（复用 mysysinfo.executor.run）
│   ├── compare.py            # S2：新旧实测比对
│   ├── draft.py              # S3：LLM 起草（复用 mysysinfo.llm，模型常量注入 qwen3:14b）
│   ├── verify.py             # S4：机械校验三关
│   ├── patch.py              # S5：工作区写入 + 报告
│   └── contract.py           # pydantic 契约（§3）
├── mysysinfo/                # 复用：executor.py / llm.py / treeindex.py（只读复用）
└── tree/                     # 目标：git 工作区草稿可写，禁 commit
```

复用清单（只读依赖，不反向耦合）：

| 复用模块 | 用途 |
|---|---|
| `mysysinfo/executor.py`（run/static_check/missing_bins） | S1 命令执行：黑名单、超时、截断、缺失检测直接继承 |
| `mysysinfo/llm.py` | S3 结构化输出调用（pydantic→JSON schema），换模型名即可 |
| `mysysinfo/treeindex.py`（refine_reference/_parse_keys） | S2/W3：README 参考块剥离、keys v2 五字段解析校验 |

---

## 2. TreeBuilder 纪律（专属，区别于 MySysInfo）

| # | 纪律 | 落地手段 |
|---|---|---|
| T1 | 写权限：`tree/`（仅 git 工作区草稿）+ `~/.local/share/treebuilder/`；**禁 git commit/push、禁写 mysysinfo 会话域** | patch.py 内置路径白名单；不链接 git 提交 API |
| T2 | 禁止安装软件（同 MySysInfo 纪律3）：S1 发现工具缺失 → 求助清单交管理员 | executor.missing_bins 产出 → 报告"求助"节 |
| T3 | 草稿必须过三关校验，校验不过不得写入工作区 | verify.py 前置于 patch.py，硬顺序 |
| T4 | 历史快照数据一律标注"快照，勿作现状"，新实测写入新快照行（保留旧快照行） | W3 结构模板强制 |
| T5 | 起草输出含 rationale（为何改/改了什么/证据行号），无 rationale 的草稿作废 | pydantic 字段必填 |

---

## 3. 输入输出契约（treebuilder/contract.py，pydantic v2）

```python
class ProbeResult(BaseModel):          # S1 采集
    path: str                          # tree 路径串，如 pkg-软件信息/已装清单
    cmd: str                           # 再验证命令原文
    exit: int | None                   # None=超时/缺失
    status: Literal["ok", "missing", "timeout", "denied"]
    out_path: str                      # 实测输出存档文件（逐字节，供 W2 溯源）
    ran_at: datetime

class NodeFinding(BaseModel):          # S2 失效报告
    path: str
    kind: Literal["cmd_failed", "output_drift", "tool_missing",
                  "file_gone", "snapshot_stale"]
    evidence: str                      # diff 证据行（含新旧两侧）

class DraftEdit(BaseModel):            # S3 起草
    path: str
    file: Literal["README.md", "keys.md"]
    new_text: str                      # 整文件草稿（非 diff——diff 生成交给 git）
    rationale: str
    claims: list[Claim]                # 草稿中的事实断言清单（W2 逐一溯源）

class Claim(BaseModel):                # 供 W2 溯源的最小事实单元
    value: str                         # 数值/路径/包名/版本串
    source_cmd: str                    # 声称来自哪条再验证命令

class VerifyReport(BaseModel):         # S4 校验
    path: str
    passed: bool
    gates: dict[str, GateResult]       # {"W1":…, "W2":…, "W3":…}
    rejects: list[str]                 # 未过项证据（打回 S3 的依据）
```

---

## 4. 五段详设

### 4.1 S1 采集（collect.py）

- 输入：tree 路径过滤器（默认全量 141 叶）；
- 命令提取：复用 README 导入器思路（shlex 解析正文代码块），仅取"再验证命令"清单与正文 ` ``` ` 命令块中的裸命令行；
- 执行：`executor.run`（继承黑名单/超时/截断）；`missing`/`denied` 不重试，直接入失效报告（工具缺失→求助清单）；
- 存档：实测输出逐字节落 `~/.local/share/treebuilder/probes/<日期>/<路径串>.out`——**W2 溯源的唯一直实来源**（LLM 看不到存档原文之外的世界）。

### 4.2 S2 比对（compare.py）

失效判定（机械规则，无 LLM）：

| kind | 规则 |
|---|---|
| cmd_failed | 再验证命令 exit≠0 |
| output_drift | 快照关键字段值 ∉ 新实测输出（如已装包数 1587 消失） |
| tool_missing | executor 报 missing |
| file_gone | README 引用的 FILE:/DIR: 源路径不存在 |
| snapshot_stale | 快照日期距今 > 90 天（D-T3 固定值，不做一级节点差异化；CLI --stale-days 可调） |

### 4.3 S3 起草（draft.py，唯一 LLM 环节）

- 模型：`qwen3:14b`（config 注入，**关闭 thinking**——避免思维链混入结构化输出）；
- 输入（每失效节点一次调用）：旧 README 参考块剥离后正文（treeindex.refine_reference）+ 该节点全部 ProbeResult 输出摘要 + 失效报告；
- 约束提示词要点：逐字引用实测输出、禁止推断数值、禁止新增命令（命令只能来自旧 README 与 ProbeResult 中的命令——**S1 命令集封闭**，杜绝 BUG-013 字面占位符与 S2 改坏命令问题）、既有节点 keys 五字段逐字平移不改写、**先归入现有节点，无法归类时方可新建二级及以下节点**（一级冻结，D-T1；护栏 N1~N6 机械兜底）；
- 输出：DraftEdit（含 claims 自报清单——LLM 必须显式声明每个数值的来源命令，供 W2 反向核对）；
- 草稿范围（D-T4）：既有节点仅产 README.md 草稿（keys 变更只入建议报告）；新建节点 README.md + keys.md 各一份。

### 4.4 S4 机械校验三关（verify.py，零 LLM——防幻觉的全部重量压在此层）

| 关 | 规则 | 防的实证缺陷 |
|---|---|---|
| W1 命令保真 | 草稿中每条命令 ∈ S1 封闭命令集 且对应 ProbeResult.exit==0 | BUG-012：exit=2 被叙述为成功；S2"适配把可用命令改坏" |
| W2 数值溯源 | 草稿每个 Claim.value **逐字出现**于 source_cmd 的实测存档输出 | BUG-012"18 行→18 个"；BUG-013"注释值 1587 冒充实测"；bugs:701 三重幻觉 |
| W3 结构合法 | ① 路径在 treeindex 索引中存在（新建节点除外，走 N1~N6）；② 新建节点 keys.md 合 v2 五字段 schema；③ 快照块含"勿作现状"标注与新日期；④ README 头部证据链字段（定位/来源/验证）完整；⑤ **未点名段落逐字保留**（D-T4 安全垫）：既有文件中，除 S2 失效报告点名区域、快照块、"验证："日期行、父节点"## 子节点"清单（仅当本草稿含该父的新增子节点）之外的段落，必须与原文件逐字一致 | ④ 维持树数据格式契约（D6）；⑤ 防整文件重写时 LLM 顺手改坏无关段落（BUG-012 S2 同款病根——W1/W2 拦得住命令与数值，拦不住散文漂移） |

**新增节点机械护栏（D-T1 落地，W3 附属规则；`draft`/`rebuild` 两模式同权适用）**：

| # | 规则 | 目的 |
|---|---|---|
| N1 | 挂载约束：父路径以 8 个一级节点之一为前缀、且父节点在 treeindex 索引中存在；一级节点集合启动时快照比对——**不增、不减、不改名** | D-T1 边界 |
| N2 | 完整性：新节点 README 头部证据链（定位/来源=实测 TOOL|FILE|DIR/验证=本次采集日期）+ keys.md v2 五字段全部非空 | 免人裁决的节点必须是"活"节点，不可裸奔 |
| N3 | 命名：节点名非空、不含 '/'、与同父既有子节点不重名（无空格化比对，复用 treeindex._nospace 思路） | 防重复与非法路径 |
| N4 | 内容同权：新节点草稿的命令过 W1、数值过 W2，与既有节点草稿同一标准 | 免人裁决 ≠ 免校验 |
| N5 | 结构同步：父节点 README"## 子节点"清单同步新增条目（父节点整文件草稿同受 ⑤ 约束——子节点清单为白名单变更区） | 防孤儿节点 |
| N6 | 配额：单次运行新增节点数上限默认 16（CLI --new-node-quota 可调），超限部分降级为建议清单并标 needs_human | 防节点爆炸 |

打回机制：任一关不过 → 拒绝理由附证据回注 S3 重试 1 轮；再败 → 该节点标记 `needs_human`，不出草稿。

### 4.5 S5 交付（patch.py）

- 写入：仅 `tree/` 下 DraftEdit.new_text 落工作区文件（路径白名单校验）；
- 报告：`~/.local/share/treebuilder/reports/<日期>.md`——失效统计/三关通过率/needs_human 清单/工具求助清单/建议的 commit message（供管理员参考，不执行）；
- 终点：`git diff` 由管理员逐 hunk 审阅后自行 add/commit。

---

## 5. 运行模式（CLI）

| 模式 | 行为 | 触达流水线 |
|---|---|---|
| `check` | 巡检：只跑 S1+S2，出失效报告，**不改任何文件** | 日常周期性 |
| `draft [path]` | 对失效节点产草稿+写工作区+报告；可含新建二级及以下子节点（N1~N6 护栏，D-T1）——J 类"补叶子"缺陷正式收编 | 缺陷驱动补叶子 |
| `rebuild` | 新环境重建：`check` 全量 + 起草填充实测数据/命令段/快照 + 新建二级及以下子节点（N1~N6）；一级骨架固定为现有 8 节点 | 新 OS 部署 |

骨架约束（D-T1 裁决落地）：一级节点 8 个冻结（不增/不减/不改名）；二级及以下**新增节点进入草稿范围，免人裁决**（护栏 N1~N6）；**删除/改名节点仍只出建议清单**，由人裁决。

---

## 6. 模型与资源预算

| 项 | 值 |
|---|---|
| 起草模型 | qwen3:14b（Q4，~9GB VRAM，全量进 GPU） |
| 校验层 | 零 LLM（纯代码） |
| 并发模型 | 无需双模型并行：维护态运行，MySysInfo 闲置；ollama keep_alive 闲置自动卸载 |
| 上下文 | 每节点单次调用（README 剥离后 ~2K + 实测摘要 ~2K），14B 32k 富余 |
| 安装 | 纪律 T2：管理员执行 `sudo ollama pull qwen3:14b` |

---

## 7. 写权限边界汇总

| 路径 | 权限 | 说明 |
|---|---|---|
| `tree/**` | 写（仅工作区草稿） | T1；不 commit/push |
| `~/.local/share/treebuilder/**` | 写 | probes 存档/reports 报告 |
| `~/.local/share/mysysinfo/**` | 禁 | MySysInfo 会话域 |
| `git`（commit/push） | 禁 | R2 终审在管理员 |
| 其他任意路径 | 禁 | 白名单制，默认拒 |

---

## 8. 多agent信道接入（D-T2=b 已裁决不采纳；本节存档备查）

裁决（2026-12-09）：**永久纯 CLI，不接入信道**。以下为被否决方案，存档供未来复议；若复议，须先解决"serve 模式接受 draft 任务即绕过 R1 触发约束"的问题（只读任务可解，写任务难解）。

- 注册：`/run/agent/TreeBuilder-<pid>.json`，capabilities `["tree-rebuild","tree-check"]`；
- can_help 应答策略：**仅管理员维护窗口开启 CLI `--serve` 时 accept**，其余时间不注册（R1 的信道化落地：MySysInfo 运行态永远问不到一个不在线的 agent）；
- task_result 复用四段式+符合度（与人类交互产物同构，可审计）；
- 协作永不阻塞：TreeBuilder 不在线 → MySysInfo 终端打印求助，行为与现状（无信道）完全一致。

---

## 9. 降级与异常

| 异常 | 行为 |
|---|---|
| 14B 调用失败/坏 JSON | 重试 1 → 降级：该节点 needs_human，不阻塞其余节点 |
| ollama 无 14B（未拉取） | 启动即报错退出+求助管理员（T2），**不静默降级到 3B**——3B 起草已被裁决否决 |
| S1 命令缺失/被拒 | 入失效报告与求助清单，对应节点 needs_human |
| 工作区已有未提交改动 | 拒绝启动（防草稿与人工改动混杂），提示管理员先处理 |

---

## 10. 验收标准

| # | 验收项 | 通过线 |
|---|---|---|
| V1 | 当前环境跑 `check` | 0 条误报失效（失效判定规则全部可机械复核） |
| V2 | 注入式：故意改坏一条命令 exit、一个快照数值、一个不存在的路径进草稿 | 三关分别拦截，拒绝理由含证据行 |
| V3 | 当前环境跑 `draft` | 工作区 diff 100% 过三关；每 hunk 有 rationale 对应 |
| V4 | 容器内 Gentoo stage3 跑 `rebuild`（一级骨架冻结） | 人审修正量 < 等价人工重写的 30%；数值零幻觉（W2 全过） |
| V5 | 回归：MySysInfo eval（eval_understanding/eval_planner）在改树前后不劣化 | agent 答题质量不受草稿树污染（R1 效果验证） |
| V6 | 注入式两例：① 构造现有树无对应主题的实测输出 → `draft` 应新建合规节点（N1~N6 + 三关全过，含父节点清单同步）；② 构造超配额场景 → 超限部分正确降级为建议清单 needs_human | D-T1 免人裁决路径的有效性验证 |

---

## 11. 开发计划（T0~T7）

**排序原则**：校验层（T4）先于起草层（T5）——安全骨架优先，无 LLM 依赖可离线注入式测试，不烧 token；每阶段验收即对应 V1~V6 的分批落点。

| 步骤 | 内容 | 交付与验收 | 依赖 |
|---|---|---|---|
| T0 前置就绪 | 管理员 `sudo ollama pull qwen3:14b`；llm.py 模型名注入+关 thinking 冒烟（一次结构化输出成功）；确认"工作区有未提交改动拒启动"的判定条件 | ollama list 含 14B；冒烟脚本通过 | 无（可与 T1 并行） |
| T1 契约与骨架 | contract.py 全量落码（**补 §3 缺失的 GateResult 类定义**）；cli.py 三模式骨架（--stale-days/--new-node-quota/--model）；测试命名沿用 tests/ 平铺惯例、加 tb 前缀避让既有 test_contract.py（test_tb_contract.py 等） | 单测过；`treebuilder --help` 可跑 | T0 无关，并行 |
| T2 S1 采集 | collect.py：README 命令提取（复用 treeindex._fence_spans 定位代码块 + planner README 导入器 shlex 思路：再验证命令行 + 正文命令块）；executor.run 执行；probes 存档 | 全量 141 叶采集跑通，存档落盘；单测（真实叶子 fixture） | T1 |
| T3 S2 比对 | compare.py：五类失效机械判定（90 天固定，D-T3）；失效报告 | **`treebuilder check` 端到端可用（只读）→ 验收 V1**（0 误报） | T2 |
| T4 S4 校验 | verify.py：W1/W2/W3 三关 + N1~N6 护栏；注入式单测：坏命令/坏数值/坏路径/散文漂移/非法新节点/超配额 | **验收 V2**（三关分别拦截，理由含证据行） | T1、T2（W1/W2 需 ProbeResult 与存档） |
| T5 S3 起草 | draft.py：14B 调用（逐字引用/禁推断/S1 命令集封闭/先归现节点后新建的提示词）；打回重试 ≤1 轮（draft↔verify 回路） | 草稿抽样评审（数值溯源全过 W2）；坏 JSON 重试与 needs_human 降级路径过单测 | T0、T4 |
| T6 S5 交付 | patch.py：工作区写入白名单 + 报告生成（失效统计/通过率/needs_human/求助清单/建议 commit message） | **`treebuilder draft` 端到端 → 验收 V3**（diff 100% 过三关，hunk 均有 rationale） | T5 |
| T7 rebuild 与总验收 | rebuild 模式（全量 check + 起草 + 新建节点路径含配额）；容器 Gentoo stage3 实测；MySysInfo eval 回归 | **验收 V4/V5/V6**；文档回写（as-built 差异） | T6 |

**T0 完成记录（2026-12-10）**：
- qwen3:14b 已导入 ollama（9.0GB GGUF Q4_K_M，经 modelscope 下载 + `ollama create`）；AWQ 格式实测不可用（`Error: unsupported architecture "Qwen3ForCausalLM"`——ollama 直连 safetensors 不支持 Qwen3 架构，AWQ 量化亦不在支持列表，弃用）；
- `chat_structured(Smoke, ..., model="qwen3:14b")` 冒烟通过：pydantic 契约一次解析成功（首次 35.3s 含模型加载）；
- **关键发现**：qwen3 结构化调用**默认仍开 thinking**（format=schema 不抑制思维链，~34s/次白烧 token）；`think=False` 稳定生效（~1s）且经实测对 qwen2.5-3B 向后兼容（服务端优雅忽略）→ **T1 增补任务：`chat_structured` 增加 `think: bool | None = None` 参数（None 不传保持运行态行为，TreeBuilder 侧传 False）**；
- 项目运行 venv 确认为 `~/.venv`（ollama 0.6.3.dev + pydantic 2.13.4）。

**T2 完成记录（2026-12-10）**：
- 交付：`treebuilder/collect.py`（extract_commands/collect + manifest.json + 逐节点 NN.out 逐字节存档）；
- 验收实测：145 叶（设计记 141，树有新增）、33 叶含可探命令、75 条探测全部执行、耗时 11.6s、skipped=28（静态黑名单拦下 write/sudo/emerge 族，符合预期）；
- as-built 偏差四项：
  1. **提取规则加严**——分段头 bin 存在性过滤（shutil.which）：首轮实测 29 个 missing 全是围栏内输出行/散文误判（wlo1、PID、b.、A/B…）制造的求助误报；真缺工具检测移交 S2"TOOL头声明 vs which 比对"通道（§4.2 tool_missing 信号源修订，T3 落地）；
  2. **提示符剥离**——围栏行 `$ `/`# ` 前缀剥离后入探（net 系叶子大量"样例输出式实测命令"得以复检）；
  3. **交互命令过滤**——INTERACTIVE_BINS 平移自 contract（§1.3 边界禁 import，直接跳过；P 流水线靠 needs_adapt 处理同款问题）；
  4. **同日重跑清空节点目录**——防陈旧 .out 残骸污染 W2 溯源（实测 106→75 文件一致性修复）。

**T3 完成记录（2026-12-10）**：
- 交付：`treebuilder/compare.py`（五类失效机械判定）+ `cli.py` check 模式接线（S1+S2+报告落 `reports/<日期>-check.md`，退出码 0/1=无/有失效）；**验收 V1 通过**：全量 check 13s，失效 65 条（file_gone 9 / output_drift 40 / cmd_failed 16 / tool_missing 0 / snapshot_stale 0），逐类人工复核 0 误报；
- 误报三源与修复（首轮 92 条 → 复核剔除 27 条噪声）：
  1. **shell 内建误报 tool_missing**（umask/command）→ SHELL_BUILTINS 白名单；
  2. **权限盲区误报 file_gone**（/efi/loader/loader.conf 等：stat 因父目录不可穿越而误判不存在）→ PermissionError 视为存在不可知、不作失效——"文件读取安全边界完全交由 Linux 文件权限"哲学的落地；
  3. **output_drift 噪声**（同值重复×3、年份 2026/2025 独立成值）→ 去重 + 四位年份排除；
- as-built 偏差两项：
  1. **`**` 递归 glob 模式不作 file_gone 判定**（`DIR:/sys/**/driver` 实测遍历 sysfs 致分钟级挂起）——视为不可校验，返回存在；
  2. **通配符 glob 改 iglob 早退**（首个命中即返回）；
- 顺带产出（S3 素材）：cmd_failed 16 条中含真实树数据缺陷——占位符命令（`equery list '*XXX*'`、`eix -I [-S 描述词]`）、`/` 分隔误写（`ip -br addr / ip route`）、非法参数（`kscreen-doctor -o：`）；file_gone 含 `pkg-软件信息/大小与归属` 的 `/var/db/pkg/*/CONTENTS` 模式深度错配。

**T4 完成记录（2026-12-10）**：
- 交付：`treebuilder/verify.py`（W1/W2/W3 三关 + N1~N6 护栏，零 LLM）+ 24 项注入式单测；**验收 V2 通过**：坏命令（编造/已探测失败）、坏数值（Claim 不溯源/快照未声明数值）、坏路径（N1 挂载越界/父缺失）、散文漂移（未点名段落/非白名单区插入）分别被对应关拦截，拒绝理由均含证据行；
- as-built 修正与偏差五项：
  1. **W1 范围修正**：字面"每条命令 exit==0"会误杀合法保留黑名单拦截命令的草稿（28 条 skipped 实证）→ 实施为"**新增/变更命令**须溯源"；且探测提取的 which 过滤会掩盖编造命令 → `extract_commands` 增 `require_bins` 参数（探测用 True，W1 审查用 False + `_bins_exist` 判真实命令才须溯源，散文行放行防误杀）；
  2. **W2 加强**：Claim 逐字溯源之外，增加快照区未声明数值全域溯源（防 S3 漏报 claims 夹带私货）；
  3. **W3⑤ 行级实现**：白名单区 = 快照节/验证行/S2 点名锚串行（cmd_failed 命令、tool_missing 工具名、file_gone 路径）/父节点子节点节（含新子时）；插入内容须落白名邻域；`验证：…（复核）` 变体格式校验只查**变更**行；
  4. **N2 keys 必填字段实测校准**：intent/alias/keys/scope/not 五字段全库 145 份齐备（即"五字段"），route 139 份（不强制）；
  5. **N5 自包含缺陷修复**：父草稿索引曾把子节点自身草稿计入（子 README 含自身路径名→自检通过），改为按**精确路径**分组。

**T5 完成记录（2026-12-10）**：
- 交付：`treebuilder/draft.py`（qwen3:14b + think=False + 逐条失效处置指引 + 打回回路）+ `llm.py` 预算参数扩展（num_predict/num_ctx 可选注入）；抽样验收通过：`pkg-软件信息/已装清单`（追加 world 129 行+Claim、删 2 条占位符坏命令）与 `net-网络/基础配置` 子树 **4/4 节点**（基础配置/ssh服务/无线/有线）草稿全过三关，数值零幻觉、旧行零改写；432 项单测全绿；
- **LLM 预算实测校准**（RTX3060 12GB + ollama Vulkan 后端）：16K ctx 下 KV 2.5GB 溢出致速率崩塌（>600s 无产出）；4K ctx 热态 31.5 tok/s；定稿 NUM_CTX=8192/NUM_PREDICT=3072/PROBE_OUT_CAP=800/DRAFT_TIMEOUT_S=300，单节点单轮 35~78s；
- **打回轮次 1→2**（as-built 偏差：14B 实测需 2 轮反馈才收敛）；
- **W2 三轮演进**（实证缺陷驱动）：
  1. 子串匹配放行臆造值"30"（混入包名 `info-manual-30.2`——模型以截断输出可见行数为计数）→ 改**完整值边界正则** `(?<![\d.])值(?![\d.])`（中文标点可过、版本点号不可过）；
  2. Claims 强制→**三通道放行**（原文完整值/有效 Claim/本叶输出完整值）：14B 写对值（ethtool 1000/6628/2500 真实在输出）但三轮不发 claims——安全目标"禁编造"由输出在场同等达成，Claims 降为推荐路径；
  3. 新增**多余 Claim 拒绝**（值不在草稿文本即拒）与 source_cmd 容错（剥模型照抄的 `$ ` 前缀）；
- **W3 两项加固**：快照旧行 append-only 纪律机械化（`|`/`- ` 行须逐字存活——拦下原地改写 122→129 的草稿）；行比较 rstrip 化+空白行插入豁免（原文尾随空格不可逐字节复刻）；
- **数值提取器对齐**（compare._snapshot_numbers 同边界正则）：IP 片段（192.168.1.4→192）与版本号不再成为"快照值"——消除假漂移与假拒绝；
- **提示词工程**（14B 行为实测）：逐条失效附处置指引（比抽象系统规则有效）；范式示例改占位符（防整段照抄进 README）；声明 claims 是 JSON 字段非文本行；禁建第二个快照节；
- 遗留观察：计数类数值（已装包数）因探测输出无逐字计数值而**不可更新**（只能保留旧行）——需 S1 提取 backtick 内 `| wc -l` 型管道命令方可闭环（记入 T7 待办）。

**T6 完成记录（2026-12-10）**：
- 交付：`treebuilder/patch.py`（check_clean_worktree 守护/apply_drafts 白名单写入含路径越界拒绝/write_draft_report）+ CLI draft 模式接线（退出码 0=已写/1=needs_human/2=拒绝或求助）+ REPORTS_ROOT 单源化；
- **V3 验收通过**（临时仓端到端——真仓未提交被守护正确拒绝，亦验证 §9 守护本身）：`treebuilder draft pkg-软件信息/已装清单` exit=0，工作区 diff 语义正确（验证/快照日期更新、旧行 append-only+追加 world 129 行、删 2 条占位符命令、散文零漂移；尾随空格规范化差异为 rstrip 语义所容），报告 rationale↔hunk 逐项对应，R2 守恒（建议 commit message 仅提示不执行）；444 项单测全绿；
- 开发记录两则：①测试助手 `_outcome` 撞 unittest 内部属性名（TestCase.__init__ 置 None）——改名 `_mk_outcome`；②run_draft 惰性导入曾局部遮蔽可打补丁的模块全局 REPORTS_ROOT——惰性导入列表移除该名。

**T7 完成记录（2026-12-10/11）**：
- 交付：CLI rebuild 模式接线（全量 draft + 报告 `<日期>-rebuild.md`）；
- **派生计数探测（S1 增补，T5 遗留待办闭环）**：成功的无管道多行探测（≥3 行）自动追加 `<cmd> | wc -l` 派生探测（代码构造、非 LLM 发明）——计数类数值由此逐字可得且可 Claim；动机：stage3 新环境下模型 3 轮顽固臆造计数（13=可见行数），派生探测后同场景一次通过（`.desktop 12 个` 逐字源自 `ls | wc -l`）；
- **V4（缩减式通过）**：bwrap + TUNA 镜像 stage3-desktop-systemd（872MB）无特权沙箱；新环境 check 如实报出 103 条失效（equery/eix/aide tool_missing、/var/db/repos/gentoo 与 emerge.log file_gone、1587/122/214 drift——T2 信号源在新环境正确工作）；沙箱内 LLM 迷你 rebuild 通过（含宿主 git/ollama/venv 跨根绑定四件套）；**数值零幻觉达成**（所有被接受数值均逐字可溯）；"人审修正量 <30%" 全量未测（需 33 节点完整重建轮）——缩减为单节点验证，草稿仅余"来源行清理未做"一类小修；
- **V5（通过）**：改树前后 eval_understanding 全量（27 样本，路径 100%/域 100%/leaf 95%）与 eval_planner 定向（已装清单 100% 覆盖）**完全一致不劣化**；实验后 tree/ 已回滚；
- **V6（确定性层通过）**：draft_all 级注入式两例（新节点批 3 草稿全过 N1~N6+三关含父清单同步；quota=0 超限降级 needs_human）；真实 LLM 新建节点场景本机无"无家可归"内容可构造——保留为实际部署期观察项；
- 遗留 backlog（带警示）：反引号命令提取**不做**——散文中提及新命令会被 W1 误杀、相对 glob 有 cwd 敏感性；计数需求由派生探测路径覆盖；
- 终态：469 项单测全绿（含真实 LLM 回归锚点）。

**T7 后缺陷修复（2026-12-12，用户实测反馈）**：
- **check/rebuild 未传 path_filter 给 compare**（draft 传了——三模式不对称）：过滤器只作用于采集、失效分析跑全树，产出"零探测+跨树结果"的迷惑输出；已补传（rebuild 同时不再静默忽略 path 参数）；
- **过滤器规范化**：剥文件系统式前缀（`tree/`、`/`），未命中 0 叶时打印格式提示（tree 路径形如 `net-网络/基础配置`）——用户以 `tree/net-网络/基础配置` 调用触发本缺陷；
- 顺带观察：用户上轮 draft 后 file_gone 从 9 → 5（4 个死路径声明已被草稿删除——失效闭环生效的实证）。

**处置核对与自述降权（2026-12-12 二轮，用户审阅 rebuild 报告发现）**：
- **实证缺陷**：4 份通过三关的草稿中 3 份 rationale 谎报"已删除死路径声明"，实际 diff 仅改日期行——三关校验 new_text（内容安全），rationale 是无校验自由叙述（"说做了"≠"做了"）；W3⑤ 语义="允许改"≠"必须改"，未处置不违规（下轮 check 原样再报，自愈闭环），但自述污染人工审计；
- **修复一（机械后验）**：compare 新增 `header_findings`（头部类失效提取独立函数），patch 新增 `disposal_audit`——对有头部类失效的节点逐草稿重算 tool_missing/file_gone 存留，报告新增"处置核对"节（应处置 N/已处置 M/未处置 K，未处置附声明原文）——不依赖模型自述；对工作区现存 4 份草稿实测：3 份未处置（/proc/sched、/run/modules-load.d、/etc/ld.so.preload）与人工发现完全一致；
- **修复二（自述降权）**：报告草稿节标题改为"以 git diff -w 为准；自述未经校验，仅供索引"，条目前缀加"自述："；
- 测试隔离教训：单测依赖真树 fixture 被用户工作区草稿（`equery | wc -l` 入 fence）击穿——派生探测相关测试改合成夹具。

**风险预置**（开发中重点观测）：

| 风险 | 观测点 | 预案 |
|---|---|---|
| 14B JSON 契约遵循率 | T5 坏 JSON 频率 | llm.py 重试已有；再差则收紧提示词 schema 描述/降 needs_human（宁缺毋滥） |
| W2 逐字比对的格式噪声 | T4：尾部空白/对齐符导致的假阳性 | 溯源比对前做输出规范化（strip 每行）；假阳性率纳入 V2 统计 |
| README 命令提取覆盖度 | T2：提取数 vs 人工抽查 10 叶 | 覆盖不足则回补提取规则（如"再验证命令："行的变体格式） |
| 新建节点质量（D-T1 免人裁决路径） | T7/V6 + 人审实际修正率 | 若 V6 不过或人审否定率高，回退为"建议清单+人裁决"（原 D-T1 a 案）——需管理员明示 |

---
**计划增补（2026-12-12，S10 详设-MySysInfo §15）**：

| 步骤 | 内容 | 交付与验收 | 依赖 |
|---|---|---|---|
| T8 快照节机械加固 | W3 增规则：草稿中出现**非既有节名**的 `## 快照`/`## 历史实测` 新节头直接拒（rebuild needs_human 主导模式"第二快照节"占 10/15 的机械根治） | 注入式单测（新节头拒/既有节名过）；rebuild 通过率 21%→≥60% | 无 |
| T9 gaps 模式 | `treebuilder gaps`：man 目录枚举差集 + NAME 行描述提取 + 分域草表（LLM 辅助）+ 建议收录清单（提案归详设-MySysInfo §17/§12 指向；本模式为其中机械差集工具） | 建议清单含工具名/描述/建议域归属，供人审勾选 | T8 无依赖，可并行 |

**S10.1/10.2 完成记录（2026-12-13）**：
- S10.1：tree/README.md 已删（用户执行）；rebuild 报告标题 mode 参数化；报告文件名加时间戳（同日多次运行不再互相覆盖——巡诊实测暴露）；
- S10.2（T8）三件套交付，目标"第二快照节"模式机械根治：
  1. **T8 硬拒规则**（W3 附则 `_check_snap_section_headers`）：草稿快照类节头必须逐字来自原文——新名节头直接拒，同名续写块放行；
  2. **提示词字面禁令**（draft.py 规则 4）：明令"输出中禁止出现 ## 快照/历史实测/当前环境实测 开头的新节头行（逐字复制原节头除外）——机械校验直接硬拒"+ 两种追加范式（表格行/条目行）；
  3. **S10.2b 机械规范化层**（`normalize_snap_sections`，LLM 输出后验前）：新建快照节 → 原文节头 + 注入快照日期 + 移位至原文快照节后；数据行逐字节保留仍全过三关——**形式代码修、内容三关管**（W3⑤ rstrip 宽容的同族延伸）；动机：14B 三轮打回不改行为，但新节内容通常合规；
- 验证（4 受害节点真机）：显示设置/优盘转绿（优盘规范化产物：节头复原+日期注入+复测行归位、值可溯）；定时任务/磁盘空间残留败因均**内容级**（编造数字 0077/466——输出零存在、散文命令误改——W1 拦），属门正确履职应留 needs_human；495 项测试全绿。

**S10.3 完成记录（2026-12-13，tb-s10 临时仓全量 rebuild）**：
- **通过率 4/19（21%）→ 11/19（58%）**，needs_human 15→8——距 ≥60% 目标差 1 节点；
- 结构类"第二快照节"从 10 例 → **0 例**（S10.2 三件套完全根治该类）；定时任务在本轮亦转绿（含规范化贡献）；
- 残余 8 节点全为**内容级**败因：多余 claims×5（值未入草稿文本——模型"声明了没写"）、散文/命令误改×2、插位×2——门正确履职的"宁缺毋滥"落点，14B 内容纪律的实际水位线；
- 11 份草稿全部有真实语义改动（`git diff -w`：39+/16-，每份 2~10 行外科手术式）；处置核对节在报告中正常履职（如实标注 3 处"未处置"死路径声明——自述谎报继续被机械后验压制）；
- 33 次 LLM 调用 / 约 32 分钟（含探测 104 条）；
- 结论：结构问题已由代码根治，余下通过率天花板由模型内容纪律决定——继续提升需换更强起草模型（32B 级不可行〔显存〕，或远程模型〔违反本地化定位〕），或接受 58% + needs_human 人工小修的稳态分工。

**T9 完成记录（2026-12-13）**：
- 交付：`treebuilder/gaps.py` + CLI `gaps` 模式：man 目录直读（bz2/gz/裸、版本残页双规则滤网〔`\d{4,}`+尾数字无点——perl5201x 滤除而 mkfs.ext4/sha256sum 存活〕）→ NAME 行描述 → 与树 TOOL 声明/正文提及求差 → 8 域机械粗分草表 → 报告（每域前 20 项、man8 加★、已提及加注）+ 完整 JSON；不写树，纯建议清单；
- 真机首跑：man 3504｜声明命中 77｜提及未声明 246｜无涉 3181；单测 6 项全绿（含 mkfs.ext4 存活/版本残页滤除断言）；
- 待人工：S10.6 按报告勾选收录（TOOL 头档）、S10.8 新叶 3~6 策展。

## 12. man 资源分流提案（指向）

提案正文归《详细设计-MySysInfo.md §17 知识库演进规划（man 资源分流）》——该事项属 MySysInfo 知识库演进（S1 候选完整性/U 路由/树策展策略）；TreeBuilder 仅承担其中**机械差集工具**角色（`treebuilder gaps` 模式——man 目录枚举差集 + 分域草表 + 建议清单，"建议清单+人裁决"路径天然合规）。若排期实施，按本文档 §11 开发计划增补 T8 交付项。
