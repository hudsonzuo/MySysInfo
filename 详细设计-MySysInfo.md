# MySysInfo 详细设计

| 项 | 内容 |
|---|---|
| 文档版本 | v1.2 |
| 编制日期 | 2026-10-29 |
| 编制依据 | AGENTS.md（2026-10-29 版）、多agent信道.md（v1.1 精简版，仅存总体设计）、本轮裁决记录（见 §0） |
| 适用范围 | MySysInfo 单机命令行智能体的完整实现设计 |
| 运行环境 | Python 3.14、ollama 0.32.1（模型 qwen2.5-3B）、Gentoo/Linux |
| 编制 | opencode 辅助 |
| 审核 | ______ |

**修订记录**

| 版本 | 日期 | 修订内容 |
|---|---|---|
| v1.0 | 2026-10-29 | 初版：架构/三段LLM管线/工具黑名单防线/符合度/会话REPL/多agent协作协议重建 |
| v1.1 | 2026-11-06 | §3.1 分层重构（目标/总体/接口/详细/异常/演进/实测 七级递进）并增补"意图机制"设计（D4'/D5：召回-精排两段式、意图数据化、_normalize 否决、树数据补课）、U 选路流程图（as-built + D4' 目标流程）与 keys.md v2 词表（D6：词类分字段、route 结构化、截断修复）；§2/§3.1 统计勘误（141 叶子 / 141 份 keys.md / keys 1212 词 / alias 459 词 / not 改道 283 处）；§11 金标补运行态类验收项；§12 增 S8；§13 决策点 D4'/D5/D6 待审核 |
| v1.2 | 2026-11-07 | D4'/D5/D6 审核通过，翻转为已确认；S8 转入实施 |
| v2.3 | 2026-11-19 | §5.4 S2 从批量模式（≤4条/批）改为**一命令一调用**——每条命令独立发起 S2 LLM 调用，独享全部材料预算（1.5K），验证链与降级独立；实测裸 ip 批量下 S2 '不作为' → 逐条下成功补参 exit=0；Token 预算与职责边界表同步更新 |
| v2.2 | 2026-11-19 | §5.4/D7 增补 S2 材料三裁决：①材料提取由提问驱动（不由 S1 args 驱动——裸命令与带参命令获同等材料）；②英文 man 页 LC_ALL=C 强制（中文页节标题"概述"致材料提取为零）；③S1 裸命令是正确输出（职责仅选对工具名，TOOL 头裸名候选不是数据缺陷）；材料提取升级为五路（SYNOPSIS+EXAMPLES+提问关键词+S1参数+doc）；SYSTEM_S2 增 $变量处理与 few-shot |
| v2.1 | 2026-11-19 | §5.4/§1.2/D7/阶段包装四处联动更新：S2 从条件触发（needs_adapt 判定/跳过规则）改为**无条件全量执行**——S1 产出的每条命令都过 S2 参数审查；适配动作新增"空参数补全"；删除跳过规则描述；依据 manual_1119 逐题审查发现 8/48 问因裸命令绕过 S2 导致执行失败 |
| v2.0 | 2026-11-15 | P/E 设计评审定稿：修正 I1（回路触发口径三处统一为 {blocked,missing}，timeout/exit≠0 仅入上下文）、I2~I5（阶段包装 needs_adapt/source、README 导入器、discard="" 语义）；§15 增 S9 细化开发计划 T0~T7（依赖链/交付验收/评测贯穿） |
| v1.9 | 2026-11-15 | §5.4 S2 预算实测校准两处：材料帽增"大命令下钻旗标级"规则与实测锚点（list-units ≈650~800/free 整页 244/README.gentoo ≈60）；调用帽收紧 6K→5K、单发 8K→7K（初版仅余 192 tokens 系贴地飞行）；总帽算术修正自洽（≈27~30K） |
| v1.8 | 2026-11-15 | §5.4 补 S2 Token 三层预算（材料帽〔man 条目化 ≤1.5K/命令、doc ≤1K/文件〕、调用帽〔≤4 条/批、材料 6K、单发 ≤8K〕、每问总帽〔≤5 次/30K/~35s + 超帽降级序〕及配套巡检制度）；S9 增预算巡检实施项 |
| v1.7 | 2026-11-15 | §6.2 已知缺陷增"定位更新"（缺陷①②的 planner 路径由段列表契约结构性消灭、③随字段统计消亡；static_check 自身仍修防 legacy 通道）；S9 增 executor 契约迁移两阶段（字段级检查中期、argv 直执行末期） |
| v1.6 | 2026-11-15 | §5 P阶段整体重构（5.1~5.7 七节）：目标契约定为**段列表模型**（CmdSeg/Tool{segs,env,discard}，管道即段链；`&&`/替换/临时脚本出契约——脚本方案否决留档）；D7/D8 细化到字段级并更新 S9/决策点引用 |
| v1.5 | 2026-11-15 | §3 llm模块设计充实（3.1~3.6：接口契约、生成参数勘误〔num_ctx 实为显式 8192〕、四次调用全景、上下文预算治理〔11-15 事故沉淀与权威计数方法论〕、embedding 侧归属说明） |
| v1.4 | 2026-11-15 | 重构补遗：executor 章补回为 §6（E阶段/executor模块设计，含 S1 网络只读白名单 as-built 与命令名判定已知缺陷注记），后续章节顺延至 §7~§16；全文小节与交叉引用随新结构重编（修订记录按历史冻结） |
| v1.3 | 2026-11-15 | §3.2.1 增补 P 阶段设计演进（D7 两阶段规划：S1 主体/S2 适配、知识源层级、结构化契约、修饰白名单；D8 编排层 P↔E 回路：失败信号回流、二次规划防震荡纪律）；§1.2 数据流图同步；§12 增 S9；§13 增 D7/D8（已确认） |

---

## 0. 裁决记录（已确认，本文档遵循）

| # | 事项 | 裁决 |
|---|---|---|
| A | 多agent信道.md 由 224 行精简至 84 行（仅存 §1 总体设计） | 有意精简；原 §2~§9 协议细节在本文档 §12 重建，并沿用 C1 裁决（/run/agent 不可写则降级 /run/user/\<uid\>/agent） |
| B | "写权限仅限于保存会话"的技术保障 | 采用 **b) 执行前静态黑名单拦截 + 提示词纪律** 双保险（executor static_check，见 §6.2） |
| C | 原 C2 裁决（仅域外委托）已从信道文档删除 | 触发策略由本文档重新设计，见 §13：域外必试委托 + `/collab` 手动强制委托 |
| 1 | 会话命令 `/hitory` | 更正为 `/history` |
| 2 | `/ttl 60` 单位 | 天（默认 30） |
| D1 | 写入白域含 input_history/config.json | 已确认（2026-10-29） |
| D2 | 非叶子/无工具回答符合度 = (路径+自评)÷2 | 已确认（2026-10-29） |
| D-C | 协作触发 = 域外必试 + /collab 手动强制 | 已确认（2026-10-29） |

---

## 1. 总体架构

### 1.1 目录与模块划分

```
MySysInfo.agent/
├── MySysInfo.py              # 入口：CLI/REPL 主循环
├── mysysinfo/
│   ├── __init__.py
│   ├── config.py             # 常量集中（路径/模型/超时/黑名单）
│   ├── llm.py                # ollama 客户端封装：结构化输出+重试（参考 ollama-python/examples/structured-outputs.py）
│   ├── treeindex.py          # 信息树索引：加载 tree/，节点/叶子/路径校验
│   ├── understanding.py      # LLM调用①：提问→tree路径(+路径符合度)+域判定+叶/非叶
│   ├── planner.py            # LLM调用②：叶子README+环境→工具命令与参数
│   ├── executor.py           # 命令执行：黑名单拦截、超时、输出截断、能力拓展记录
│   ├── composer.py           # LLM调用③：工具结果→四段式回复+工具效果分+自评分
│   ├── session.py            # 会话存储/编号/TTL/查询/加载
│   ├── repl.py               # readline 交互、斜杠命令解析
│   └── collab.py             # 多agent协作（Registry/Channel/Client/Server，见 §12）
├── tree/                     # 知识库（只读，不修改）
├── AGENTS.md / 多agent信道.md / 详细设计-MySysInfo.md
```

### 1.2 一次问答数据流

```
用户提问
  │
  ▼
U: understanding（LLM①）
  ├─ 域外(unknown) ──► 触发协作委托（§13）──成功：并入结果 / 失败：降级拒答或自答
  ├─ 非叶子路径（粗粒度）──► 跳过 P/E，composer 直接 LLM 作答（无工具调用）
  └─ 叶子路径（1~n条，各带路径符合度%）
        │
        ▼
P: planner（LLM②，D7 两阶段）：S1 命令主体规划（知识源=叶子 README）
   └─ S2 参数/环境适配（知识源=man、/usr/share/doc、运行态值；**无条件全量执行**——
      S1 产出的每条命令都过 S2 参数审查，无跳过规则）
         │
         ▼
E: executor：which预检（缺失→求助+能力拓展陈述）→ 黑名单拦截 → subprocess执行
   └─ 失败信号回流 ──► D8 编排层回路：触发 = {blocked, missing}（timeout/exit≠0 不触发——
      grep exit=1 属正常返回，仅当回路因前两者触发时并入失败上下文）；
      agent.chat 持失败清单二次规划（≤1 轮，跨轮总帽≤5，增量执行新命令），
      失败信息由"仅向用户陈述"升级为"同时向 planner 回流"（详见 §5.5）
         │
         ▼
C: composer（LLM③）：四段式回复 + 工具效果分 + LLM自评分
        │
        ▼
符合度 = (路径符合度 + 工具实现程度 + LLM自评) ÷ 3   （非叶/无工具时见 §8.2）
        │
        ▼
终端输出 + 记录写入当前会话（内存），/save 时落盘
```

### 1.3 运行环境与依赖

- 依赖：`ollama`（已装，httpx+pydantic）、Python 标准库（readline/json/subprocess/pathlib）。**零新增安装**（纪律3）。
- 模型：`qwen2.5-3B`（常量 `MODEL`），`OLLAMA_HOST` 默认 localhost:11434。
- 写入路径白域（对"写权限仅限保存会话"的落地，决策点 D1）：仅 `~/.local/share/mysysinfo/` 之下
  - `sessions/*.json`（会话存档）
  - `input_history`（readline 跨进程输入历史，服务于"上下箭头复用输入"；agent 自生成文件）
  - `config.json`（仅存 `ttl_days` 一项）
  - `/run/agent/` 或 `/run/user/<uid>/agent/`（协作注册与信道，tmpfs，见 §12）

---

## 2. 信息树索引（treeindex.py）

| 项 | 设计 |
|---|---|
| 加载 | 启动时扫描 `tree/` 一次，构建 `{路径串 → 节点}` 索引；`路径串` 如 `net-网络/通达检查` |
| 叶子判定 | 目录含 `README.md` 即叶子；**中间节点也可作答目标**（非叶子问题，AGENTS 设计要求） |
| 规模 | 现网 8 个一级节点、141 叶子（v1.1 勘误，原记 127；一级节点含 README 亦为叶子）、实际最大深度 4；代码按最大深度 8 设计，不做硬编码 |
| 校验 | U 产出的路径必须与索引精确匹配；不匹配时做一次"最长公共前缀"纠偏（如 LLM 漏写二级），纠偏失败该路径作废 |
| LLM 输入 | 全量叶子路径编号清单 + 全部一级/二级节点名（约 200 行，3B 模型 32k 上下文可容纳） |

---


## 3 llm模块设计（llm.py）

### 3.1 设计目标与约束

- **单一收口**：全项目对 ollama 的 chat 交互只经本模块（`chat_structured`），调用方不直接触碰 client/options/retry 细节——生成参数、重试、异常语义在一处治理；
- **结构化契约**：一切输出走 pydantic schema（`format=<Model>.model_json_schema()`，语法约束解码保证 JSON 合法）+ `model_validate_json` 二次校验——LLM 返回值对调用方是类型安全的；
- **纪律约束**：模型必须本地运行（纪律3 禁装软件 → `OLLAMA_HOST=localhost:11434`，`MODEL=qwen2.5-3B`），能力上限视为常数设计（详见 §4 对冲架构）。

### 3.2 接口设计

| 接口 | 签名 | 说明 |
|---|---|---|
| `make_client` | `(timeout_s=None) → ollama.Client` | 客户端工厂；默认 `LLM_TIMEOUT_S=60s`；embedding 调用复用同一工厂（§3.6） |
| `check_ollama` | `(client=None) → bool` | 服务探活（`client.list()`），REPL 启动检查用 |
| `chat_structured` | `(schema, system, user, *, client=None, model=None, retries=None) → T` | 结构化调用唯一入口；任何失败（HTTP/超时/空内容/校验失败）统一抛 `LLMError` |
| `LLMError` | 异常类型 | 携带最后一次底层异常的字符串；**调用方只认它做降级判定，不感知底层差异**（连接拒绝/超时/400/格式坏在降级语义上等价） |

### 3.3 详细设计

**生成参数**（常量集中 `config.py`）：

| 参数 | 值 | 依据 |
|---|---|---|
| `temperature` | 0.2 | 事实类问答求稳；非 0 保留极小多样性避免逐字死循环 |
| `num_predict` | 2048 | 结构化输出上限（含 C 的 answer 正文）；退化输出防线见 §7 |
| `num_ctx` | **8192（显式）** | 见 §3.5 预算治理 |
| `timeout` | 60s/次 | 单次 HTTP 超时；**最坏重试链 = (retries+1)×60s**（默认 3×60s=180s，ollama 挂起时的已知成本，降级场景用 `retries=0` 缓解，见 §4.5） |

**重试与失败语义**：`attempts = retries+1`（默认 3）；每次尝试内三类失败等价重试——①底层异常（连接/超时/HTTP 错误，含 ollama 400）②空内容 ③`model_validate_json` 校验失败；attempts 耗尽 → `LLMError(str(last_exc))`。**确定性失败会确定性重试 3 次后失败**（如 §3.5 的 400 超限，1s 内三连败）——重试不区分可恢复/不可恢复，是简化取舍。

**messages 装配**：固定 `[{system}, {user}]` 两轮，无 few-shot 注入机制（few-shot 内嵌于各 SYSTEM_* 提示词常量，属调用方资产）。

### 3.4 调用方全景（管线四次调用）

| # | 调用方 | schema | 提示词 | 备注 |
|---|---|---|---|---|
| ①a | U 直选（§4） | `UOut` | `SYSTEM_U` | 200 行清单开放题，延迟大头（3~8s） |
| ①b | U 精排（§4） | `ROut` | `SYSTEM_R` | 8 选 1~3 选择题；**降级链复用本 schema（`retries=0` 单次，§4.5）** |
| ② | P 规划（§5） | `POut` | `SYSTEM_P` | 逐路径调用；D7 落地后拆两阶段各一次 |
| ③ | C 组织（§7） | `COut` | `SYSTEM_C` | 输入最大（README+执行记录） |

### 3.5 上下文预算治理（2026-11-15 事故沉淀）

- **事故**：`有哪些服务启动失败` 等含高 df 词（"哪些"，78 节点 intent 认领）的提问，listing 命中附加（◇scope/✗not）使提示词达 8202 tokens > num_ctx 8192 → ollama 返回 400 `exceed_context_size`（确定性、瞬时、非超时）→ 三次重试同败 → 直选必挂（降级链可兜底）。含"哪些"三问全灭、不含者全活的完美相关度实证了机理；
- **修复**：数据侧删"哪些"（78 份 keys.md + INTENT_VOCAB 收口，见 §15 S9 前的 2026-11-15 数据修复）；**遗留**：实义高 df 词组合（原理+状态，附件 80 行）仍可越限——附件预算方案（listing 附加上限 N 行）已设计待批；
- **度量方法论**（重要工程教训）：`prompt_eval_count` 受 ollama 提示词缓存污染（只报非缓存增量），不可作预算依据；**权威计数 = `num_ctx=1` 强制 400 读服务端 `n_prompt_tokens`**——该法已沉淀为 eval2 的 C 层预算巡检（`scripts/eval2_understanding.py`）；
- **架构含义**：提示词装配方（如 treeindex `listing_for_llm`）必须感知预算存在——"清单装什么"从此是预算敏感决策，新增任何按问扩展逻辑都要过 token 预算。

### 3.6 embedding 侧（bge-m3，归属 U 召回）

- 命令名/向量生成与 chat 无关但**复用同一客户端工厂与常量治理**：`EMBED_MODEL=bge-m3`（1024 维）、`EMBED_TOPK=5`，调用 `client.embed(model, input)`（批量接口，141 叶子建库一次约 3s）；
- 模型由管理员安装（纪律3，`ollama pull bge-m3`，2026-11-15 就位）；缺失/宕机 → embedding 召回族整体跳过（单族失效不致命，§4）；
- 向量缓存建于 /tmp（按树规模+keys.mtime 签名失效，不新增持久写点，D1 白域外零落盘）；建库/查询失败仅 debug 输出不打扰终端——完整设计见 §4 召回与 `mysysinfo/embedding.py`。

## 4 U阶段/understading模块设计（understanding.py）

### 4.1 设计目标与约束

- **职责**：将一句自然语言提问翻译为结构化选路结果——域判定（domain：in/out）、1~3 条树路径（各带路径符合度与 leaf 实测标记）、问题重述 restated（供四段式第 1 段）、域外 expected_kids（供协作预筛）；
- **地位**：U 的输出决定整轮走向（域外→协作 §13；非叶→纯 LLM 答，D2 公式；叶→P/E 工具链 §5），是管线中**误差放大系数最大的一环**——选错路径后 P 忠实执行错误叶子的 README 工具、C 照常组织答案，错误不可被后级纠正且符合度虚高（2026-10-31、2026-11-06 两起事故证实，见 4.6）；
- **约束**：① 模型 qwen2.5-3B，路径选择与二值判断均不稳定（同一问题两次运行可翻转）；② 树 141 叶子，listing 含词元后缀后 prompt ~4.2K tokens；③ LLM 调用可失败（超时/坏 JSON），必须存在无 LLM 的兜底路径。

### 4.2 总体设计：LLM 出候选、代码做裁决

子管线三段式（清单构造 → LLM① → 机械后处理），职责分离原则：**LLM 负责语义**（同义改述、模糊匹配、few-shot 泛化），**代码负责确定性**（校验、计分、纠偏、兜底）——3B 的不稳定性全部由确定性后置层吸收：

```
用户提问
  │
  ▼
listing_for_llm(提问)          ← keys 词命中置顶；命中行附 ◇scope/✗not 后缀（c33412c）
  │
  ▼
LLM①（SYSTEM_U：清单逐字选路 + "意图定分支"纪律〔D4' 拟降格为召回信号〕 + few-shot）
  ├─ LLMError ────────────────────────────────┐
  ├─ domain=in 且 paths=∅ → 附纠正指令重试 1 次 │
  └─ 成功 → _normalize：                       │
        ① 路径纠偏（前缀匹配）+去重 + 截 3 条    │
        ② leaf 后置启发（STATE/CONCEPT 词覆盖    │
           LLM 判定，两者皆无/皆有保留）          │
        ③ 按关键词证据重排（意图词 ×2）          │
        ④ 交叉校验：全零证据且关键词强命中(≥4)    │
           → 换关键词路径                        │
        ⑤ 未覆盖 maximal 词 → 关键词路径补位置顶  │
        ⑥ 兜底：in 无路径→关键词路径(60分)；      │
           out 且证据≥3 → 改判 in                │
        │                                      │
        ▼                                      ▼
   UOut{restated, domain, paths≤3}      keyword_fallback 兜底（60 分）
  │
  ├─ domain=out ──► 协作委托/拒答（§13）
  ├─ 有非叶路径 ──► 跳过 P/E，C 纯 LLM 作答（D2 公式）
  └─ 叶路径 ──► P 规划（§5）
```

### 4.3 接口设计

- 输入：用户提问 + 树索引清单（§2）；
- 输出（pydantic，字段全部必填——避免语法约束下模型输出最小 JSON）：

```python
class PathScore(BaseModel):
    path: str
    conformity: int          # 0~100
    leaf: bool               # 该路径上是否需要实测

class UOut(BaseModel):
    restated: str
    domain: Literal["in", "out"]
    paths: list[PathScore]   # 1~3 条
    expected_kids: list[str] # 域外时供协作预筛
```

### 4.4 详细设计（词元数据 → LLM 视图 → LLM 调用 → 机械裁决）

**（1）词元数据层：keys.md 检索锚点**

- 141 份（人工提炼：keys 1212 词/alias 459 词/not 改道 283 处，全部源自 README 正文；v1.1 勘误，原记 127/1110/418/257 为旧态；v2 词表重构见 4.6-D6）；
- 词元 = 节点路径段名（含"去 latin 前缀"变体：pkg-软件信息→软件信息）+ keys + alias，服务两个消费方：**listing 后缀**（LLM 选路可见）与**关键词证据**（与节点名同权按词长计分）；
- **全局最长匹配**：问题命中的词中被更长词包含者全局淘汰（"输入"⊂"输入法"），杜绝 keys 与节点名的子串重复计分——幸存集合即 maximal terms（问题的有效词元），是 ③④⑤ 步的共同判据。

**（2）清单构造（listing_for_llm）：LLM 视图**

- 全量叶子路径编号清单 + 全部一级/二级节点名（约 200 行）；每叶附词元后缀【词1/词2/词3/词4】（terms[:4]）；
- **词命中置顶**（c33412c）：问题命中的词元提至后缀首位，防 terms[:4] 截杀意图词；
- **scope/not 门控显示**：仅词命中行附 ◇scope[:40]/✗not[:30] 后缀——零命中时纠偏信息整体不可见，系 3.1.6 事故诱因之一（D5：精排段候选带全文，取代门控）。

**（3）LLM① 调用**

- SYSTEM_U 设计要点：清单逐字选路（防编造）、宁缺毋滥、少样本示例（含 leaf 判定正反例）；现行另含"意图定分支"纪律〔D4' 落地后降格为召回信号，见 4.6〕；
- **空结果反馈重试**：domain=in 且 paths=[] 时，附加纠正指令重试 1 次；
- 上下文预算：listing 含 keys 后缀后 prompt ~4.2K tokens，**必须显式 num_ctx=8192**（模型默认 4096 会静默 400 失败、全量降级关键词兜底——已踩坑并修复）。

**（4）机械裁决层（_normalize，六步）**

| 步 | 机制 | 设计依据 |
|---|---|---|
| ① | 路径纠偏（前缀匹配）+ 去重 + 截 3 条 | LLM 漏写二级/编造路径的确定性修复（§2 校验规则） |
| ② | leaf 后置启发：状态词（多少/哪些/什么型号/还剩/占用/现在…）命中且无概念词→true；概念词（什么是/指什么/原理/思路/区别…）命中且无状态词→false；皆无/皆有→保留 LLM 判定 | 3B 二值判断不稳定（两次运行翻转），词表判定更可靠 |
| ③ | 按关键词证据重排（命中 STATE_PAT 的意图词 ×2 加权） | 证据强者先占 P 配额；意图加权系 c33412c 补丁（见 4.6） |
| ④ | 交叉校验：LLM 全部路径零证据、而关键词强命中（≥4字）另一路径 → 换关键词路径 | 防 LLM 高置信错路；实测救回"XDG自启动"被误定"已装清单"错案 |
| ⑤ | 补位：问题 maximal 词未被已选路径覆盖 → 关键词路径补入并置顶 | 意图词无人认领时的补救入口（c33412c） |
| ⑥ | 兜底：in 无路径→关键词路径（60 分）；out 且证据≥3→改判 in | 宁可低分入域不轻易拒答；keys 属人工策展词，阈值低于 ④ 的 4 |

### 4.5 降级链（异常设计）

LLMError / 重试耗尽 → **关键词匹配节点名**（段名含"去 latin 前缀"变体，匹配去空格化——"XDG 自启动"可命中节点"XDG自启动"；命中分 60）→ 再失败 → domain=out（走协作/拒答，§13）。

### 4.6 设计演进：意图机制（决策点 D4'/D5/D6，已确认 2026-11-07）

- **沿革**：v1.0 无路径选择层面的意图概念（状态词/概念词仅用于 leaf 判定）。2026-10-31 事故"安装的内核有多大"（主语"内核"锚定 → 误选 OS-基础信息/内核/内核配置，正确落点 pkg-软件信息/大小与归属）催生"意图三件套"补丁（commit c33412c，**未回写本文档**——设计债来源）：① SYSTEM_U 选路纪律"意图词决定分支，主语词只是定语"+内核大小示例；② 命中状态词表的 maximal 词证据 ×2（`_term_weight`）；③ 未覆盖 maximal 词从关键词回退补位置顶（`_normalize`）；同批 treeindex 修正：keys 词命中置顶（防 terms[:4] 截杀意图词）、scope/not 在词命中时进清单后缀；
- **事故复发**（2026-11-06，"现在跑了哪些服务"）：意图"哪些"→清单 → 误选 pkg-软件信息/已装清单（LLM 自评 95%），主语"服务"被纪律降级为定语；树词表无裸词"服务/运行态" → 全树零词命中 → listing 无任何 scope/not 提示、交叉校验与补位全部短路（maximal=∅），错误路径原样透传；P 被已装清单 README 带偏（eix/grep .desktop），C 以"已装应用"冒充"运行中服务"，符合度虚高至 97%；
- **教训**：意图是**域内细分器**而非**域选择器**——域选择由主语（提问语义中心）+节点 scope 决定；优先级规则未经设计评审直接入提示词，必然打地鼠式回归（一案修好、一族案翻车）；
- **重构（D4'，召回-精排两段式；v1.1 评审中由"两步法"升级）**：原拟两步法（主语定域→意图选叶）自诊三弱点——**职责倒置**（最难的语义定域交给最弱的词表层，违背 3.1.2 职责分离原则）、**串行单点**（主语错则域错全错，与"意图定分支"同型缺陷）、**主语机械提取无解**（subject 词表外同义词零命中重演）。改为**代码召回、LLM 精排、route 护栏**，目标流程（待实施）：

```
用户提问
  │
  ▼
〔代码·召回〕三路并集 → 候选池 top-8（去重、按路内分排序）
   路1 关键词证据（词类加权：subject×3 / intent×2 / 普通×1，初值待 eval 调参）
   路2 subject/intent 词表直命中域（含一级节点）
   路3 LLM① 直选（现行调用原样保留，降格为召回信号之一）
  │
  ▼
〔LLM·精排〕新增一次调用：8 个候选各带完整 scope/not（无截断）+ 原问题
   → 选 1~3 条 + conformity + leaf（few-shot 双侧示例：
     "安装的内核有多大"→pkg/大小与归属、"哪些服务在跑"→init系统/基础服务）
  │
  ▼
〔代码·护栏〕_normalize：纠偏 + leaf 启发 + 〔新增〕route 否决
   （祖先 route 排除词命中提问主语词 → 按箭头改选）
  │
  ▼
降级：精排失败 → 召回分序直接出结果（降级链保持）
```

  设计收益：① 三路冗余，单路失效不致命（零命中问题消解——"哪些服务在跑"关键词路为 0，subject 路/直选路仍供候选）；② LLM 决策从 200 行开放题变为 8 行选择题+全文 scope，3B 更稳；③ 域过大不致命（subject"内核"召回 13 节点只是候选池较满，由精排裁决）；④ 成本 +1 次 LLM 调用（本地 3B 约 +2~4s），精排 prompt ≈ 8×100 字 ≈ 1K tokens，反小于现行 4.2K 清单；

- **意图数据化（D5）**：keys.md 新增 `intent:` 字段（节点属主意图词，如 大小/版本/清单/运行态，v2 词表成员见 D6），意图词表由树数据生成而非提示词散文；scope/not 的展示职责移交精排段**候选带全文**（自然取代 listing 词命中门控与"常显"之争，K1 截断问题随之消解——listing 仅服务直选段，维持现行词元后缀）；STATE_PAT 拆分为 LEAF_PAT（leaf 判定）与 INTENT_PAT（证据加权）各司其职；
- **keys.md v2 词表（D6，v1.1 keys 设计审计增补）**：审计发现 4 项缺陷——**K1** `scope[:40]/not[:30]` 硬截断（138/141、140/141 超限，实测产生"（fcitx"残句与路径拦腰截断），D4' 后 scope/not 由精排段**全文展示**自然消解（listing 若保留则改按完整句/完整箭头截断）；**K2** not 为散文，283 处箭头 117 处机械不可解析（绝对路径 164/同目录相对 104/纯段名 2/并列 1 四形态混杂），否决机制需结构化 `route:` 字段承载；**K3** 101/141 的 keys[0]==节点段名纯冗余（路径行已显示），工具词（equery size 等）挤占 terms[:4]——6 节点前 4 词全为工具/路径风格词（c33412c A1 同型）；**K4** 裸主语词缺失：服务/进程/会话/端口/用户/磁盘/日志/软件包 均 0 节点拥有独立词元（keys 惯用复合词），系"哪些服务在跑"零命中的直接原因，召回路 2 缺数据支撑。v2 按词类分字段：`subject:`（主语词——进证据×主语权重，供召回路 2 与精排展示）、`intent:`（意图词——×意图权重，供召回加权与精排展示）、`alias:`（口语别名——进 listing 与精排展示）、`keys:`（工具/来源词——仅进证据、不进 listing，首位不再放段名）、`route:`（排除词→路径，结构化改道，供否决机制机械解析）、scope/not 散文保留（精排段全文可见）；listing（服务直选段）词序统一为 命中词→subject→intent→alias（工具词退出）；迁移策略：现 keys/alias 按词性归类平移，README 正文不动；
- **否决机制（_normalize 扩展）**：既有补位"只加不删"；新增——已选路径祖先的 route/not 排除词命中提问主语词时，按 route 箭头改选目标节点（本案：pkg-软件信息 ✗服务运行态→bootup-系统启动）；
- **树数据补课（随 D4'/D5/D6）**："运行中的服务"由 OS-基础信息/init系统/基础服务 认领（subject 补 服务/守护进程，alias：正在运行/在跑/哪些服务；TOOL 补 `systemctl list-units --type=service --state=running` 与 `--user` 变体）；三处矛盾 not 指向统一并以 `route:` 结构化落盘（pkg→bootup、服务接口→05-init、05-init README→health）；裸主语词首批补齐：服务/进程/会话/端口/用户/磁盘/日志/软件包；
- **实施状态**：**已完成（2026-11-07，S8 五阶段提交）**——阶段1 keys.md v2 迁移与树数据补课、阶段2 treeindex v2（route 解析/候选卡片/词序）、阶段3 understanding 召回-精排（三路召回 top-8 + LLM 精排 + route 否决 + LEAF_PAT/INTENT_PAT 拆分）、阶段4 金标 27 问评测（新类 9/9、原 18 题 94% 持平、域判定 100%）、阶段5 端到端冒烟（"哪些服务在跑"→基础服务→systemctl 实测，事故场景闭环）。实测补充：精排候选卡片需"路径独占首行"（3B 会整行照抄混入词元，已以路径行+前缀对齐纠偏防御）。

### 4.7 质量实测与验收

- 实测（qwen2.5-3B，18 金标问题，scripts/eval_understanding.py）：路径命中 94%、域判定 100%、leaf 判定 100%；
- **已知盲面**：金标不含运行态实体类提问，"现在跑了哪些服务"实测仍误选（D4' 验收项见 §14）。

## 5 P阶段/planner模块设计（planner.py）

### 5.1 设计目标与约束

- **核心任务**：把"提问 + 选定路径"翻译成将被逐字执行的工具调用（命令 + 参数 + 环境）；
- **三重约束**（全部来自 2026-11 会话实证）：①**忠实于策展知识源**——README 命令是本机验证过的资产，私加管道/参数/例值均构成事故（实证 3 起）；②**可机械校验**——纯 prompt 纪律等效于建议（逐字优先/占位符/相关性条文全部有实证违反），关键纪律必须有代码对价；③**为 D8 回路供归因**——每条命令的状态必须可独立陈述，重规划才有抓手；
- 知识源分层假设：**选工具**是领域知识（tree README，策展）；**怎么调用**是技术参考（man//usr/share/doc，机器本地权威）；**占位符取值**是运行态（先前结果/环境探测）——三者认识论不同源，是两阶段拆分（D7）的依据。

### 5.2 现状（as-built，S3 交付形态）与缺陷实证

- 逐叶子调用：对每条 leaf=true 的路径读取 README 全文，独立发起一次 LLM 调用（每份 README ≤4 条）；
- 输入：用户提问 + 叶子 README + 运行环境提示（只读、工具可能缺失、有预检）；
- 输出（字段全必填）：

```python
class Tool(BaseModel):
    cmd: str        # 完整命令行（字符串即全部接口——目标契约将取代，见 §5.3）
    purpose: str    # 一句话用途

class POut(BaseModel):
    commands: list[Tool]
```

- 合并策略：跨路径按 cmd 去重，总量截断 MAX_COMMANDS_PER_TURN=5；同一工具最多 2 条（`cmd.split()[0]` 提取——env 前缀下统计失真，§5.3 段列表后消亡）；
- 后处理：剥离 `sudo/doas` 前缀后再过静态检查（去特权方向安全）；
- 校验：每条 `cmd` 过 executor 静态检查（§6.2），被拦截的记入 `PlanResult.blocked`（cmd+原因）——**仅向用户陈述，不回流重规划**（D8 修复项）；
- 降级：单路径 LLM 失败跳过该路径；全部失败 → commands=[] → composer 纯 LLM 答（注明未实测）；
- 实测（qwen2.5-3B，20 样本）：命令可执行率 91%、exit=0 率 58%、拦截率 9%、真实缺失求助（traceroute/nc 未装时触发）。

**缺陷实证（驱动 §5.3~5.5）**：①忠实度——`iw …link` 被私加 `grep 'Signal level='` 致信号读数丢失（11-07）、README 示例值 `192.168.1.4` 被照抄进 grep（运行态值源缺失）、`aide --check /` 无中生有参数；②回路缺失——`systemctl --failed` 被 static_check 旗标误拦后静默丢弃，无人重规划；missing 信息只在 executor 侧计算，prompt"等价只读命令替代"纪律苦等的信息从不回流；③跨路径噪声——planner 逐路径盲视调用，陪跑路径命令全量入池。

### 5.3 目标契约：Tool 段列表模型（决策点 D7 载体，2026-11-15 确认）

```python
from typing import Literal
from pydantic import BaseModel, field_validator

class CmdSeg(BaseModel):
    name: str                  # 裸 bin 名（禁含 "/" 与空白——路径变体/./x 类结构上不存在）
    args: list[str] = []       # argv 风格（转义责任移交序列化方，生成期引号 bug 消亡）

class Tool(BaseModel):
    segs: list[CmdSeg]         # 管道链：segs[i].stdout → segs[i+1].stdin，1~4 段
    env: dict[str, str] = {}   # 环境前缀（LC_ALL=C 等）
    discard: Literal["", "2>/dev/null", ">/dev/null", "2>&1"] = ""   # 丢弃式重定向白名单即类型
    purpose: str

    @property
    def cmd(self) -> str: ...  # 兼容序列化（canonical form），executor 零改动渐进迁移
```

**序列化规范**（唯一权威拼装）：`env K=V … seg0.name shlex.join(args) | seg1 … discard`。

**契约配套（2026-11-15 评审补充）**：

- **阶段包装**：两阶段共用 Tool 契约——S1 产出骨架 Tool（segs + README 默认 args + `source: "readme"|"self"`）；S2 无条件全量审查每条命令（2026-11-19 砍掉 needs_adapt 条件触发/跳过规则），产出修改后的完整 Tool；
- **README 导入器**：README 命令行字符串 → Tool 段列表的解析机构（复用既有 shlex 解析链作**导入工具**——审查端退役、导入端上岗的良性复用；远期可演进为 keys.md 工具段结构化数据）；S1"逐字平移"的执行依赖；
- **`discard=""` 执行语义**：与 `"2>&1"` 等同（stderr 合并进 stdout，现 executor 行为）——迁移期零行为漂移。

**语义边界（刻意最小封闭集）**：

| 语法 | 契约内 | 归宿 |
|---|---|---|
| 管道 `\|`（≤4 段） | ✓ | segs 列表 |
| 环境前缀 / 丢弃式重定向（3 枚举） | ✓ | env / discard 字段 |
| `&&` `;` `\|\|` | ✗ | **拆为多条 Tool**——每条独立配额/归因/回路信号，语义反升 |
| 命令替换 `$(…)` | ✗ | 拆多 Tool + D8 回路串联（前步结果入后步上下文）；过渡期可留 legacy 串通道（实施期裁决） |
| 文件重定向 / 后台 / heredoc | ✗ | 契约无法表达 = 生成即非法（早于拦截的防线） |
| 临时脚本方案 | ✗ | 否决（2026-11-15 裁决）：脚本体对 static_check 不透明（解释器内联缺陷合法化）、新增落盘点破 D1 白域、回路失去归因、远期 argv 直执行红利陪葬 |

**消费方机械化收益**：配额/missing/DENY 直接查 `segs[*].name`（二次解析消亡）；`_fidelity_check` 从字符串 diff 退化为 **args 逐元素比对 + env 键集 + discard 枚举**；D8 回路获 Tool/段级归因；远期 executor 可按段 argv 直执行（Python `Popen` 接管管道），**bash 从执行路径退场**，双解析器绕过面（§6.2 已知缺陷①）结构性消灭。

### 5.4 两阶段规划（决策点 D7）

#### 5.4.1 总体流程图

```
用户提问
    │
    ▼
┌─────────────────────────────────────────────────────────────┐
│ S1 主体规划（LLM①）— 选对工具名                                │
│                                                               │
│ 输入：提问 + README全文 + 候选命令清单（四形态+上下文标注+预排序）   │
│ 输出：picks[{cmd_line, purpose}]  ≤4条/README                 │
│                                                               │
│ 代码后处理链（确定性，无 LLM）：                                 │
│   ① import_tools 契约导入 → CmdSeg/Tool                       │
│   ② check_tool_fidelity 忠实度护栏                            │
│      readme源→恒过；self源+候选无参→保留S1；self源+候选有参→回落│
│   ③ F1裸→带参机械替换（同bin候选有带参版时代码直接替换）          │
│   ④ check_tool 静态检查                                       │
│   ⑤ 配额（同bin≤2 / 总≤5）与去重                               │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ S2 参数适配（LLM②）— 无条件全量，一命令一调用，保障参数正确       │
│                                                               │
│ 输入：提问 + S1全部命令 + 材料（五路提取）+ 运行态值 + 缺失清单   │
│ 输出：picks[{idx, cmd_line}]  逐条对应                         │
│                                                               │
│ 材料五路（英文man LC_ALL=C，由提问驱动，不依赖S1的args）：        │
│   ① SYNOPSIS（骨架语法）                                      │
│   ② EXAMPLES（具体用法——提问映射黄金来源）                      │
│   ③ 提问关键词匹配man条目                                      │
│   ④ S1已有参数的常规条目                                      │
│   ⑤ /usr/share/doc兜底                                        │
│                                                               │
│ 适配动作封闭集合（七类）：                                      │
│   空参数补全/占位符替换/$变量处理/env键/discard/                │
│   交互批量参数/工具缺失换段                                    │
│                                                               │
│ 代码验证链（确定性，五道关卡）：                                 │
│   ①契约导入 ②段名不变 ③参数非减少 ④env不扩展 ⑤静态检查        │
│   任一不过 → 回退S1默认命令（降级链§5.6）                      │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
                最终命令列表 → executor 执行
```

#### 5.4.2 S1 详细设计

**输入装配**（build_user_p）：

| 组件 | 内容 | 来源 |
|---|---|---|
| 用户提问 | 原文 | 上游 |
| 叶子 README | 全文 | treeindex.read_leaf |
| 候选命令清单 | 四形态提取+上下文标注+预排序 | readme_command_lines |
| 运行环境提示 | 只读、工具可能缺失、有预检 | 常量 |
| 失败上下文 | D8回路时注入已败命令+原因 | 回路参数 |

**候选提取四形态**：

| 形态 | 示例 | 提取逻辑 |
|---|---|---|
| 反引号span | `` `nmcli device wifi list` `` | 正则+上下文标注（同行前文/前行） |
| 围栏块行 | \`\`\`块内命令行\`\`\` | fence正则+行级提取 |
| 缩进块行 | 四空格缩进非列表行 | 缩进检测+前导行上下文 |
| TOOL头字段 | `TOOL:bootctl status` | TOOL/FILE/DIR解析+只读路径组装cat |

**准入过滤**：import_tools契约可解析 + check_tool静态可放行（写命令不入菜单）。

**S1提示词纪律**：
1. cmd_line优先逐字复制候选（含参数）
2. 自补≤1条，须完整命令行（可用管道，禁&&/分号/重定向/后台/$()/\$变量）
3. 只选只读命令；方法论问只选查看现状
4. 占位符与示例值原样保留；路径参数指向文件非目录
5. 每README≤4条，按信息价值排序
6. 不需实测时picks留空

#### 5.4.3 S2 详细设计

**执行模式**：一命令一调用（2026-11-19 裁决，替代批量模式）——每条 S1 产出的命令独立发起一次 S2 LLM 调用，不批量。

**单次调用输入装配**（_adapt_one）：

| 组件 | 内容 | 来源 |
|---|---|---|
| 用户提问 | 原文（材料提取驱动源） | 上游 |
| 待适配命令 | 单条命令（编号 1） | S1 |
| 材料 | 五路提取（该命令独享全部材料预算） | _s2_material |
| 运行态值表 | 接口名/主机名/用户/内核/块设备 | ksources.runtime_values |
| 缺失工具清单 | 该命令的 which 预检结果 | _adapt_one |

**材料五路提取流程**（_s2_material(tool, budget, question)）：

```
输入：Tool + question + budget
  │
  ├─ 路① SYNOPSIS（必提）
  │   man页SYNOPSIS section → 骨架语法 → S2判断必需参数依据
  │
  ├─ 路② EXAMPLES
  │   man页EXAMPLES section → 具体用法
  │   例：man ip EXAMPLES含"ip addr → Shows addresses"
  │       提问"IP地址"时S2从材料直接看到答案
  │
  ├─ 路③ 提问关键词匹配
  │   提取提问2~3字关键词 → man全文搜索含关键词行 → 提取所在条目
  │
  ├─ 路④ S1已有参数条目
  │   从args提取flag/子命令token → 搜man匹配条目
  │
  └─ 路⑤ doc兜底
      材料不足200chars时补充README.gentoo*
```

**S2提示词纪律**：
1. 逐条审查，保障每条命令参数正确、可直接执行
2. 参数已完整正确的保持原样输出
3. 适配动作封闭集合（七类），封闭集合外不得改动
4. 不得使用参考资料与运行态值之外的取值
5. 含裸→带参few-shot示例

**S2后处理验证链**：

```
S2 LLM输出（单条命令）→ 验证链：
  ① import_tools契约导入 → 违约→回退S1
  ② 段名变更仅限缺失工具 → 否则→回退S1
  ③ 参数数量不得减少 → 否则→回退S1
  ④ env键⊆原集∪{LC_ALL} → 否则→回退S1
  ⑤ check_tool静态检查 → 不过→回退S1
  通过 → 替换该条S1命令为S2版本
  验证不过或LLM失败 → 该条保留S1默认（降级链§5.6）
  循环下一条命令（独立调用、独立验证、独立降级）
```

#### 5.4.4 S1/S2 职责边界

| 维度 | S1 | S2 |
|---|---|---|
| 核心职责 | 选对工具名（bin） | 参数正确（可执行） |
| 知识源 | 叶子README（策展） | man EXAMPLES+在线手册（权威） |
| 裸命令 | **是正确输出** | **是待修复输入** |
| 参数完整性 | 不关注 | 全责 |
| 失败模式 | 选错工具/空选 | 补参失败/过度适配 |
| 代码兜底 | 忠实度护栏/F1替换 | 验证链五道关卡 |
| LLM调用 | 1~2次（逐路径） | 1次/命令（逐条，≤5次/问） |
| 降级 | 跳过该路径 | 回退S1默认命令 |

**S2 设计依据（2026-11-19 manual_1119 逐题审查 + 材料诊断）**：

- 条件触发→全量：条件模式下裸命令不触发 S2 → 8/48 问 exit=1/255 → 全量后↓60%；
- 材料 args 驱动→提问驱动：旧方案裸命令 args=[] → tokens=[] → 仅 SYNOPSIS（甚至为空——中文 man 页节标题"概述"致 _SECTION 正则不匹配）；新方案五路提取（SYNOPSIS+EXAMPLES+提问关键词+S1 参数+doc），裸命令与带参命令获同等材料；
- 中文 man→英文 man：LC_ALL=C man -P cat 强制英文页，杜绝节标题解析失败（sysctl 中文页材料=0 → 英文页 SYNOPSIS 正常提取）；
- S1 裸命令是正确输出：S1 职责仅为"选对工具名"（bin），TOOL 头裸名候选不是数据缺陷——S2 承担全部参数责任。

**S2 Token 预算（三层帽，2026-11-15 补设计并经实测校准——S2 是新增提示词装配方，按 §3.5 制度自带预算）**：

- **①材料帽**：man 提取 ≤1.5K tokens/命令，**条目化提取**且大命令（ip/nft 家族）**下钻到旗标级**（synopsis + 相关旗标段落 ≈600~1K；子命令节整取会超帽）——实测锚点：systemctl list-units 条目 ≈650~800、free 整页 ≈244、单旗标段落 50~100 tokens，1.5K 对条目化产物充足；缓存存条目索引，超限截断+标注；/usr/share/doc ≤1K tokens/文件（只读文本类，HTML 一律不喂；实测 README.gentoo ≈60）；运行态值 <100 tokens；不重复携带 README 全文，只带待适配命令骨架+默认 args；
- **②调用帽**：一命令一调用（2026-11-19 裁决，替代批量）——单发 = system(≤0.5K)+提问(≤0.3K)+材料(≤1.5K)+运行态值(≤0.2K) ≈ **≤2.5K**（材料预算独享，无多命令竞争）；命令数 ≤5 → S2 调用 ≤5 次/问；
- **③每问总帽**：S1 ≤2 次（各 ≈4K）+ S2 ≤5 次（各 ≤2.5K）+ 回路 ≤1 次（≈5K）= **≤8 次 LLM/问、token ≈25K、最坏延迟 ~40s**；超帽降级：放弃 S2 后续命令的适配（保留 S1 默认）→ 放弃回路；
- **配套制度**：S2 装配方纳入 eval 预算巡检（§3.5 权威计数法：num_ctx=1 强制 400 读服务端计数）；man 条目缓存大小即预算单位（提取时裁，杜绝"缓存大装配小"两张皮）；验收红线——任何 S2 材料 ≥2K tokens 视为条目化提取器缺陷（未下钻粒度的信号）。

### 5.5 编排层 P↔E 回路（决策点 D8）

回路信号跨 P/E 两模块（blocked 在 plan 内、missing/timeout 在 run 内），唯编排层可见全量；总量预算与轮数控制属流程控制，归编排职责——与 U 阶段降级链住 understand 内部为同一设计原则的两次应用（U 回路信号在 U 作用域内，P↔E 跨模块）。

```
chat():
    plan → run_all
    if 存在 blocked/missing 且跨轮总帽未满:        # 触发条件
        plan(previous_failures=[(tool, 原因/状态)], exclude=已试工具)   # 二次规划（S2 级修复优先）
        新增 Tool 去重 → run_all → 合并 exec_results
    compose(全量结果)
```

回路纪律（防震荡）：重规划 ≤1 轮；总帽跨轮累计；同类失败再现即停；无新增即停；方法论问（leaf=False）不进回路。plan() 仅扩可选参数（失败上下文/排除集），本体保持单次纯调用。**回路是"临时脚本"类动态需求的受控替代**——"执行→看结果→定下一步"在防护与归因之内完成。

**触发口径（2026-11-15 评审统一，§1.2/本节/§16 D8 三处一致）**：触发集 = {blocked, missing}（确定性、可行动）；timeout/exit≠0 不触发（`grep` exit=1 属正常返回，纳入触发会误震荡），但回路因前两者触发时并入失败上下文供重规划参考。

### 5.6 降级链与异常

S2 失败 → 回退 S1 默认命令原样（README 逐字，仍受 static_check）；S1 失败 → 跳过该路径（现状）；回路 LLM 失败 → 回退现状（blocked/missing 转能力拓展陈述，求助保留）；全部规划失败 → commands=[] → composer 纯 LLM 答（注明未实测）。

### 5.7 迁移路径与验收

**迁移顺序**：契约先行（CmdSeg/Tool + 校验器 + 序列化 + 单测）→ planner 输出切新 schema（executor 仍吃 `cmd` 属性串）→ executor 逐步按字段判定（name/配额/missing）→ 远期 argv 直执行。plan() 内部重构不前置——先立契约再迁移两阶段。

**验收要点**：11-07 信号问回归（`iw dev wlo1 link` 原样、无私加管道）；`systemctl --failed` 放行（配合 §6.2 N1 修复）且被拦场景经回路命中替代；示例值字面量零出现（修饰白名单拦截）；missing 二次规划产出等价工具；eval_planner 增忠实度/回路指标（私改率=0、重规划命中率）。

## 6 E阶段/executor模块设计（executor.py）

### 6.1 执行规格

| 项 | 值 |
|---|---|
| 方式 | `subprocess.Popen(cmd, shell=True, stdout+stderr 合并管道, start_new_session=True)` |
| 超时 | 10s/条（常量）；超时记 status=timeout，`killpg` 杀整个进程组 |
| 输出上限 | 8KB/条（合并输出截断，标记 truncated） |
| 每轮上限 | 5 条命令 |
| 状态集 | ok / missing / denied / timeout / blocked / error（运行时 exit 126→denied、127→missing） |
| 读边界 | 完全交由 Linux 文件权限（AGENTS 设计要求），不做额外限制 |

### 6.2 写防护：静态黑名单 + 提示词（裁决 B）

**第一层（硬拦截，代码实现）**——执行前对命令串静态检查，任一命中即拦截（status=blocked）：

1. 禁止换行；**命令替换 `$()`/反引号不裸禁，改为递归校验**：替换体（括号配对扫描，含嵌套，深度≤5）逐条过同一套静态检查，全合规才放行（如 `loginctl show-session $(loginctl list-sessions | awk …)` 放行；`echo $(rm -rf /)` 拦截）；`$((算术))` 视为无害直接放行；未闭合即拦；
2. 重定向按 **token 级策略**（shlex 词法后判定，引号内字符不受影响）：
   - 放行：`2>/dev/null`、`>/dev/null`、`2>&1`（`>&数字` fd 合并）、`< file`（stdin 读）——丢弃/合并输出，不落盘；
   - 拦截：`> file`、`>> file`、`2> err_file` 等一切**重定向到真实文件**；`<<` heredoc；`<>`（目标 /dev/null 除外）；裸 `&` 后台；
3. 按操作符 token（`|`、`;`、`&&`、`||`）切分为子命令（引号不完整即拦），每个子命令剥离 `VAR=VALUE` 环境前缀后，首词（basename）过**二进制黑名单**：
   - 写文件类：`rm rmdir mv cp ln touch mkdir tee truncate shred dd install`
   - 磁盘/系统变更：`mkfs* fdisk sfdisk parted wipefs mount umount swapoff`
   - 权限/所有权：`chmod chown chattr setfacl`
   - 网络/服务配置：`iptables nft tc`；`systemctl`（除 `status/list/show/cat/is-*` 读子命令白放行外全拦）
   - 进程/电源：`kill killall pkill reboot shutdown poweroff halt`
   - 提权/安装：`sudo su doas runuser pkexec apt emerge pacman dnf yum snap pip pip3 npm`（纪律3：禁装软件）
4. **子命令级只读放行**（黑名单二进制的例外，仅限明示只读参数，缺省即拦）：
   - `systemctl`：`status / list-units / list-unit-files / list-dependencies / list-timers / list-sockets / list-jobs / get-default / show / cat / is-* / help`；
   - `SUBCMD_READONLY` 机制：`passwd` 仅 `-S/--status`、`chage` 仅 `-l/--list` 放行（二者不在 DENY_BINS，无只读参数直接拦）；
5. 危险参数补充：`sed`/`awk` 出现在管道中放行（只读用法），但含 `-i`/`--in-place` 拦截；`find` 含 `-delete`/`-exec` 拦截；
6. **网络工具只读子命令白名单**（S1，2026-11-14 实施扩充）：`nmcli/ip/iw/rfkill/ethtool` 默认拒绝写子命令——按 `NET_WRITE_TOKENS` 写动词表拦截（connect/disconnect/up/down/set/add/block/unblock/-s 等），如 `nmcli device wifi connect` 与 `ip link set` 均拦；

**第二层（软约束）**：U/P 的 system prompt 明示"本 agent 只执行只读查询命令，禁止任何写操作、安装、提权"。

黑名单常量集中 `config.py`，可运维增补，**不设白名单**（写类之外皆可尝试，符合"充分利用本机资源"）。

**已知缺陷（2026-11-15 调查实证，修复排期 S9）**：①命令名判定存在"解析器二元性"绕过面——static_check 用 shlex 模拟 bash 文法，二次展开类（变量间接 `$CMD`、花括号 `{rm,-rf}`）、解释器内联类（`sh -c`/`python -c`/`xargs`/`busybox`/`eval`）、`>|` clobber 重定向均可穿透（黑名单只封"名字看得见的写命令"）；②`systemctl --failed` 旗标式调用被子命令提取漏判（首词跳过 `-` 开头 token → 空子命令名误拦）；③planner 侧 `cmd.split()[0]` 与 executor 解析器名称提取不一致。**定位更新（2026-11-15，随 §5.3 段列表契约确认）**：缺陷①②的 **planner 生成路径**将由契约结构性消灭——二次展开/解释器内联/替换体在段列表模型中无法表达（生成即非法），②在字段模型下修复退化为"args 首个非 `-` 元素取子命令"；static_check 自身仍需修复（防 legacy 字符串通道与未来非 planner 来源），且随远期 argv 直执行（bash 退场）二元性根源整体消失；③随 planner 切换 `segs[*].name` 字段统计直接消亡。

### 6.3 求助与能力拓展陈述（terminal 打印，AGENTS 要求）

| 触发 | 行为 |
|---|---|
| which 预检缺失（如 `dig` 未装） | 跳过执行，status=missing；终端打印：`【求助】请管理员考虑安装 xxx，用途：…`；写入 capability_notes |
| 运行时 exit 126 / 127 | 映射 status=denied / missing（预检漏网兜底） |
| 无权限（exit 126 / EACCES / sudo 拒绝） | status=denied；capability_notes 陈述"无权限运行 xxx"；**输出部分可用时保留 ok 状态与已有输出**（如 du 遇不可读子目录 exit=1，仍算成功执行） |
| 黑名单拦截 / 超时 / 截断 | 对应 status，capability_notes 如实陈述 |

capability_notes 即"工具能力拓展描述"，随会话记录（§10）。

---

## 7 C阶段/composer模块设计（composer.py）

- 输入：U 结果 + P/E 结果（每命令 status + 输出摘要≤2KB）+（协作结果，若有）
- 输出：

```python
class COut(BaseModel):
    analysis: str          # 第2段：简述分析与工具调用过程
    answer: str            # 第3段：回答正文（纪律2：结论只引用工具实测，记忆仅参考）
    tool_score: int        # 工具效果分 0~100（LLM 给出）
    self_score: int        # LLM 自评 0~100
```

- 四段式由代码拼装（第1段取 `U.restated`，第4段取 §8 计算结果），不依赖 LLM 格式自觉：

```
【问题】……
【分析与工具调用】……
【回答】……
【符合度】87%（路径85 + 工具90 + 自评86 均值）
```

- 输入附**参考知识**（路径 README ≤3KB/条，标注纪律2仅背景）与命令执行记录（输出 ≤2KB/条）；
- **capability_notes 代码生成**（不依赖 LLM）：missing→已求助、denied→无权限、timeout、truncated→截断、exit≠0 且含权限字样→部分无权限、planner.blocked→拦截陈述——即"工具能力拓展描述"；
- **退化输出防线**（语法约束下 3B 偶发"最短字符串"残串，如 answer=`CPU:`）：answer<20字 / analysis<10字 / 工具模式 tool_score=0 判定退化 → 附纠正反馈重试 1 次 → 仍退化走降级拼接；LLM 调用统一 `num_predict=2048`；
- **降级**：C 调用失败 → 拼接 ok 命令原始输出为回答，tool_score=按 ok 占比、self_score=40、标注"未组织"；
- **域外**（`compose_out_of_domain`）：纪律1固定话术，符合度 0，不调 LLM（协作钩子见 §13）；
- 编排（agent.py `Agent.chat`）：U→(域外→固定拒答)→leaf 路径 P/E→（D8 回路：失败信号回流二次规划，§5.5）→C；实测（scripts/eval_composer.py，9 样本）：四段式格式 9/9、工具模式均分 91%、答案全部锚定实测输出；已知偏差：3B 自评分普遍 95~100（自评偏高），由公式另两项拉平。

---

## 8. 符合度计算

### 8.1 公式（AGENTS 定义）

```
回复符合度 = (路径符合度 + 工具调用实现程度 + LLM自评) ÷ 3      （各自 0~100，四舍五入）
```

- 路径符合度：多条路径时取均值（U 产出）；
- 工具调用实现程度：composer 的 `tool_score`（依据：计划命令中 ok 占比、输出质量、missing/denied/timeout 扣减）；
- LLM 自评：composer 的 `self_score`。

### 8.2 无工具场景（决策点 D2）

非叶子问题/纯 LLM 作答时无工具项，套 §8.1 会失真。规定：

- **非叶子粗粒度问题**：`符合度 = (路径符合度 + LLM自评) ÷ 2`；
- **域外拒答**（协作也未达成）：符合度 = 0 并注明"超出功能范围"；
- **协作成功**：沿用应答方 task_result 携带的符合度，本方再与自评均值后呈现（§12.4）。

---

## 9. 会话与 REPL

### 9.1 存储布局

```
~/.local/share/mysysinfo/
├── sessions/
│   ├── 20261029-01.json      # 一会话一文件（仅历史存档）
│   └── ...
├── config.json               # {"ttl_days": 30}
└── input_history             # readline 持久历史
```

### 9.2 编号与生命周期

- 编号 `YYYYMMDD-NN`：保存时按当日现存文件数递增取号（扫描 sessions/，无则 -01）；
- 当前会话驻内存，`/save` 落盘（新建或覆盖更新）；退出时若有未保存轮次提示一次"是否 /save"；
- `/load 20261029-01`：读档为当前会话（延续原编号），后续 /save 覆盖更新——"仅历史会话管理"，单进程同一时刻只有一个活跃对话上下文。

### 9.3 斜杠命令（repl.py 解析，非斜杠输入一律作为提问）

| 命令 | 功能 |
|---|---|
| `/save` | 保存当前会话 |
| `/history [关键词]` | 查询缓存会话：编号、主题、最高/平均符合度（关键词过滤主题） |
| `/ttl 60` | 修改缓存期限（天），立即执行过期清理，写 config.json |
| `/load 20261029-01` | 加载历史会话为当前会话 |
| `/collab <question>` | 手动强制走协作委托（§13） |
| `/help` `/quit` | 辅助命令 |

### 9.4 TTL 清理

启动时与 `/ttl` 时：遍历 sessions/*.json，`updated_at` 距今 > ttl_days → 删除。

### 9.5 输入复用

readline + `read_history_file/write_history_file`（input_history），进程内上下箭头即时可用，跨重启亦可复用。

---

## 10. 会话 JSON Schema（schema_version=1）

```json
{
  "id": "20261029-01",
  "topic": "查询内存与磁盘占用",
  "created_at": "2026-10-29T14:00:00",
  "updated_at": "2026-10-29T14:12:30",
  "schema_version": 1,
  "turns": [
    {
      "question": "现在内存用了多少？",
      "restated": "…",
      "tree_paths": [{"path": "health-系统健康/资源占用", "conformity": 85, "leaf": true}],
      "commands": [
        {"cmd": "free -h", "purpose": "内存占用", "status": "ok",
         "exit_code": 0, "duration_ms": 11, "output_brief": "…≤200字…"}
      ],
      "tool_score": 90, "self_score": 86, "conformity": 87,
      "reply": "四段式全文",
      "capability_notes": ["工具 dig 未安装，已终端求助（bind-tools）"],
      "collaboration": null
    }
  ]
}
```

读取兼容：未知字段忽略，缺字段按默认值（只增不改原则）。

---

## 11. 错误处理全景

| 触发 | 处理 |
|---|---|
| ollama 服务不可达 | 启动自检失败即退出并打印"请先启动 ollama serve"；运行中断连 → 该轮降级提示，不崩溃 |
| LLM 结构化输出重试耗尽 | U→关键词匹配降级；P→无工具纯 LLM 答（注明）；C→拼接原始工具输出为回答（符合度按下限） |
| LLM 路径不在树中 | 前缀纠偏（§2），失败作废该路径；全部作废→按域外处理 |
| 命令全被黑名单拦截 | 该轮转纯 LLM 答 + capability_notes 陈述拦截情况 |
| 会话 JSON 损坏 | 跳过该文件并在 /history 标注"损坏"，不阻塞 |
| sessions 目录不可写 | 终端求助"请检查 ~/.local/share 权限"，会话仅驻内存 |

---

## 12. 多agent协作（协议重建，对齐信道文档 §1 总体设计）

> 依据：多agent信道.md v1.1 精简版（协作形态/目录布局/设计原则/C1 降级裁决），以下补齐其精简掉的协议与实现细节。

### 12.1 消息信封（信道 JSONL 每行，行长上限 4KB）

```json
{"seq": 3, "ts": "2026-10-29T10:24:00", "from": "A-id", "to": "B-id",
 "type": "can_help | can_help_ack | reject | task | progress | task_result | end | error",
 "payload": { }}
```

| type | 方向 | payload |
|---|---|---|
| can_help | A→B | {task, deadline_s=10} |
| can_help_ack | B→A | {accept: bool, reason, est_s} |
| reject | A→B | {task_id, reason} |
| task | A→B | {task_id, question, context} |
| progress | B→A | {task_id, note}（>20s 必发） |
| task_result | B→A | {task_id, reply(四段式全文), conformity(0~100), records_brief} |
| end | 双向 | {}（无需应答；信道文件由发起方清理） |
| error | 双向 | {task_id, code, message} |

seq 为信道内发送方独立单调递增；接收方按 from+seq 去重排序；坏行跳过容错。

### 12.2 发现（发起方）

1. glob `<agent_root>/*.json`（根目录按 C1 裁决解析：`/run/agent/` 可写则用，否则 `/run/user/<uid>/agent/`）；
2. 过滤：损坏文件跳过、自身、`kill(pid,0)` 不存活、心跳 `heartbeat_at` 超 30s；
3. 预筛：`capabilities ∩ 任务期望功能 ≠ ∅`（期望功能由 U 判定输出）；
4. 候选按注册时间排序，逐一询问。

### 12.3 询问、委托与回收（发起方）

```
for 候选 B:
    can_help → 轮询信道(0.5s间隔, ≤deadline_s)
    ├─ accept=true  → 停止询问；发 task{task_id=uuid4短码}
    │                 轮询 task_result（progress 刷新上限；总上限默认 120s，按 est_s 调整）
    │                 收到 → 记录并并入本轮回答；发 end；删信道文件
    ├─ accept=false → 记录原因，continue
    └─ 超时         → 记录 unmet，continue
全部失败 → 降级：自行查证或如实告知（符合度≤50%，注明协作未达成）
```

### 12.4 应答方义务

- 后台线程以 1s 间隔轮询自己参与的全部信道（增量 log-tail 读）；
- can_help 评估 = U 模块域判定（out→拒绝）+ status==idle；应答 accept 后置 collaborating；
- task 执行复用自身 U→P→E→C 管线（黑名单防线对协作任务同样生效）；完成回 task_result 并复位；
- 正与人类交互时不抢占：请求入队，本轮人类交互结束后处理。

### 12.5 协作状态机（发起方）

```
IDLE ─需协作─► DISCOVERING ─有候选─► ASKING ─accept─► COLLABORATING ─result─► CLOSING ─► IDLE
                   │                  │无候选        │超时/掉线
                   └──────── 降级自行查证/如实告知 ◄──┴─────────────────────────┘
```

### 12.6 模块与集成

| 组件 | 接口 | 职责 |
|---|---|---|
| `Registry` | register/heartbeat/discover/unregister | 注册文件生命周期、发现过滤 |
| `Channel` | send(O_APPEND)/poll(增量)/cleanup | 点对点信道；文件名 `<sorted(idA,idB)>__` 拼接 |
| `CollaborationClient` | ask_around(question, expect_kids) → CollabResult \| None | §12.3 全流程+降级 |
| `CollaborationServer` | poll_channels/handle | §12.4 应答义务，内部复用 Agent.chat |

- 集成：`Agent.chat()` 的域外分支触发 Client（§13）；REPL 启动后台 Server 线程；协作期间打印"已委托 X 查证，等待结果…"；
- records：turns[].collaboration = {peer_id, task_id, question, conformity, reply摘要}；未达成记 unmet；
- 文件权限：注册 0600、信道 0644；信道 >1MB 强制 end+清理。

---

## 13. 协作触发策略（决策点 D-C，替代已删除的 C2 裁决）

| 场景 | 行为 |
|---|---|
| U 判定域外（domain=out）且 /run/agent 有其他注册者 | **必试委托**：ask_around → 成功并入回答；全败降级拒答（符合度=0 注明超范围） |
| 域内问题 | 一律自行查证，不做并行加速委托 |
| 用户 `/collab <question>` | 无视域判定，强制走委托流程（调试与演示用） |

---

## 14. 测试设计

- **单元**：treeindex 加载/校验/前缀纠偏；executor 黑名单各拦截类目（重定向/替换/黑名单二进制/systemctl 读例外/-i 参数）、超时、截断；session 编号取号/TTL 清理/损坏容错；
- **LLM 评测**（抽样集，每一级节点 2 问）：U 路径命中率（scripts/eval_understanding.py，实测 94%）、P 命令可执行率（scripts/eval_planner.py，实测 87%）、C 打分合理性（S4 后补），人工核对；v1.1（D4' 验收）：金标集补"运行态实体"类提问（哪些服务/进程/会话/连接在跑）+ 回归"安装的内核有多大"，两侧防倒退；v1.1（D6 验收）：keys 结构校验脚本——route 可解析率 100%、裸主语词（服务/进程/会话…）全部有节点认领、keys[0] 无段名冗余；
- **集成**：e2e 脚本跑通"叶子问题/非叶子问题/域外问题/工具缺失求助"四类；
- **协作**（双进程脚本）：accept/拒绝/超时三路；task→result 全链路；B 崩溃后 A 降级；两进程并发 append 行完整性；单 agent 模式回归（无他者注册时与纯单机行为一致）。

---

## 15. 实施计划

| 步骤 | 内容 | 依赖 |
|---|---|---|
| S1 | config/llm/treeindex 骨架 + 单测 | 无 |
| S2 | understanding（含降级）+ LLM 评测脚本 | S1 |
| S3 | planner + executor（黑名单/求助/能力拓展） | S2 |
| S4 | composer + 符合度 + 四段式拼装 | S3 |
| S5 | session + repl（斜杠命令/readline/TTL） | S1 |
| S6 | collab.py：M1 Registry/Channel → M2 Client → M3 Server+线程集成 → M4 双进程集成测试 | S2 |
| S7 | records.collaboration 落缓存 + /history 展示 + 回归 | S6 |
| S8 | 意图与词表重构（D4'/D5/D6，审核通过后排期）：U 召回-精排改造（召回合成器三路并集 top-8 + 新增精排段 LLM 调用与双侧 few-shot）；keys.md v2 词表迁移（subject/intent/alias/keys/route 分类平移）；treeindex 候选全文提取接口（scope/not 无截断）+ listing 词序重排（工具词退出，服务直选段）；_normalize 否决机制（route 解析）；STATE_PAT 拆分 LEAF_PAT/INTENT_PAT；树数据补课（运行态服务认领、裸主语词补齐、route 指向统一）；金标扩充与双侧回归；keys 结构校验脚本（route 可解析率、subject 覆盖、keys[0] 冗余检查） | S2 |
| S9 | P 阶段重构（D7/D8，审核通过后排期）：两阶段规划（S1 主体/S2 适配，段列表契约 CmdSeg/Tool{segs,env,discard} + 修饰白名单 + _fidelity_check）；知识源工程（man OPTIONS 提取与缓存、/usr/share/doc 索引选读、运行态值源通道）；编排层 P↔E 回路（agent.chat 失败信号回流 + 二次规划，≤1 轮防震荡）；邻接修复 executor static_check 旗标式调用（systemctl --failed 误拦）与 planner 侧 cmd.split()[0] 名称提取统一；**executor 契约迁移**（中期：字段级检查〔name/args/env/discard 直查，解析链与 _strip_env 退役〕；末期：argv 直执行〔segs→Popen 链接管道，shell=True 退场，段级归因，双解析器绕过面根治〕，§5.3/§6.2）；eval_planner 扩忠实度/回路指标 + 事故问回归 + S2 三层 token 预算巡检（§5.4，权威计数法进 eval） | S8 |

**S9 源码开发计划细化（T0~T7，2026-11-15 评审后制定；依赖链 T0→T1→T2→{T3,T4}→T5→T6→T7）**：

| 步骤 | 内容 | 交付与验收 | 依赖 |
|---|---|---|---|
| T0 前置修复 | N1（systemctl 子命令提取容错 + `failed` 入只读白名单）；文档口径修正 I1~I5 | `systemctl --failed` 放行单测；回路口径三处统一 | — |
| T1 契约层 | CmdSeg/Tool + 校验器 + `cmd` 序列化 + README 导入器 + 阶段包装（S1Out/S2Out，含 needs_adapt/source） | 单测：序列化幂等往返、校验器拒绝（路径名/空段/5段/非法 discard）；导入器对 141 份 README 全量解析 | T0 |
| T2 S1 切换 | planner LLM schema 切段列表；S1 提示词重写（骨架+默认平移+needs_adapt）；executor 仍吃 `cmd` 属性 | eval_planner 回归不降（可执行率 ≥91%）；现网问句冒烟 | T1 |
| T3 忠实度护栏 | `_fidelity_check`：args 逐元素 diff + env 键集 + discard 枚举 + **值来源核对**（替换值必须在运行态值清单内）；违规剔除并记 blocked | 三起事故回归：iw 原样 / aide 无参 / 示例值零出现 | T2 |
| T4 S2 知识源工程 | man 条目化提取器（大命令旗标级下钻）+ /tmp 签名缓存；doc 索引选读器（HTML 不喂）；运行态值通道；S2 prompt + 三层预算装配器 | 验收红线：材料 ≥2K 视为提取器缺陷；权威计数巡检进 eval（§5.4） | T2 |
| T5 D8 回路 | plan() 扩参（previous_failures/exclude，保持单次纯调用）；agent.chat 回路（触发 {blocked,missing}、≤1 轮、总帽跨轮、同类停、无新增停）；exec_results 合并 | 单测四纪律各一例；Q4 场景端到端（被拦→重规划命中替代） | T3、T4 |
| T6 字段级检查 | executor 增 Tool 字段入口（name/args 直查，NET/SUBCMD 逻辑迁移）；legacy 串通道保留（run 前终检） | 现有单测全绿 + 字段级新增用例 | T5 |
| T7 argv 直执行（末期，开关灰度） | which(name) 解析 + Popen 链接管道 + discard 映射（`""`=合并）+ 段级退出码归因 + timeout/killpg 整链适配 | 同一 Tool 双路径（shell/argv）输出一致性对比；绕过面 8 探针全拦 | T6 |

评测贯穿：eval_planner2（忠实度/回路/预算三指标）+ 事故回归集固化（11-07 iw、Q4 systemctl、示例值、11-08 写命令、8 绕过探针）。规模估算：T0~T3 约 2~3 个工作单元，T4 最大（知识源工程+缓存），T5~T6 中等，T7 独立可选；每步独立提交可回滚，全程不动 U/C 模块。

> 实施进度（2026-10-31）：**S1~S7 全部完成**。S1~S5 端到端冒烟通过（提问→四段式→/save→/history→/load→/quit），S3 期间新增 eval_planner 三层评估（L1 执行/L2 金标工具/L3 LLM 评审），S4 期间新增 eval_composer。S6/S7 实测：单测 124 例全绿；双进程协作演示（scripts/collab_demo.py + collab_peer.py）四场景全通过（发现/委托成功/能力不匹配降级/无应答超时降级），确认 C1 降级路径生效（实际解析为 /run/user/1000/agent）；Channel 发送方 seq 从文件历史续号（修复跨实例 seq 冲突被去重误丢）；对端 can_help 评估走真实 understanding（首次调用有模型冷启动延迟，对端启动预热）；协作记录落 session（turns[].collaboration），/history 显示"协作N"；SIGTERM 残留注册文件由发现方 pid/心跳校验兜底（已实测验证）。
>
> 实施进度（2026-11-07）：**S8 完成（D4'/D5/D6 落地，五阶段提交）**。①数据层：141 份 keys.md v2 分类平移（段名冗余删除 101、route 结构化 259 条全部可解析）、基础服务认领运行态服务、三处 not 指向统一、裸主语词首批 8 词认领，check_keys.py 验收全绿；②索引层：treeindex v2（词类 API/候选卡片/句界截断）；③理解层：召回-精排两段式上线，"意图定分支"废除；④评测：金标 27 问——运行态新类 9/9、原 18 题 17/18（94% 持平）、域判定 100%、leaf 89%、平均延迟约 5.6s/问（+1 次 LLM 调用）；⑤冒烟："现在跑了哪些服务"→基础服务 98%→systemctl 系统级+用户级实测，两起历史事故场景全部闭环；单测 143 例全绿。

---

## 16. 决策点清单

| # | 决策 | 状态 |
|---|---|---|
| D1 | 写入白域 = `~/.local/share/mysysinfo/`（sessions/config/input_history）+ /run 协作目录；input_history 属"上下箭头复用输入"的必要落盘 | 已确认 |
| D2 | 非叶子/无工具回答符合度 = (路径+自评)÷2，不套三均值公式 | 已确认 |
| D-C | 协作触发：域外必试 + `/collab` 手动强制（§13） | 已确认 |
| D3 | 黑名单清单（§6.2）首次实现后以实测用例回归修订 | 实施期裁决 |
| D4' | U 选路改为**召回-精排两段式**：代码三路召回 top-8（关键词证据词类加权 ∪ subject/intent 直命中 ∪ LLM①直选）→ LLM 精排（候选带完整 scope/not 选 1~3 条）→ route 否决护栏；废除"意图定分支"（§4.6） | 已确认 |
| D5 | 意图数据化：keys.md `intent:` 字段；scope/not 展示移交精排段候选带全文（取代 listing 词命中门控，K1 截断随之消解）；STATE_PAT 拆分 LEAF_PAT/INTENT_PAT；_normalize 增 route 否决机制（§4.6） | 已确认 |
| D6 | keys.md v2 词表：按词类分字段 subject/intent/alias/keys/route；listing 修 scope/not 硬截断、词序重排（工具词退出、keys[0] 去段名冗余）；现 keys/alias 按词性归类平移，README 正文不动（§4.6 意图机制·D6） | 已确认 |
| D7 | P 规划拆**两阶段**：S1 命令主体（知识源=叶子 README；**职责仅选对工具名**——裸命令名是正确输出，TOOL 头裸名候选不是数据缺陷）→ S2 参数/环境**全量审查适配**（**无条件执行、一命令一调用**——2026-11-19 裁决；S2 不依赖 S1 产出的参数；材料提取由**提问**驱动，不由 args 驱动；英文 man 页 LC_ALL=C 强制；五路提取 SYNOPSIS+EXAMPLES+提问关键词+S1参数+doc；适配动作含空参数补全/$变量处理；few-shot 示例；修饰白名单封闭集合可机械校验）；结构化契约取代"字符串即全部接口"：段列表模型 Tool{segs,env,discard}（管道即段链）（§5.3/§5.4） | 已确认（2026-11-15；2026-11-19 S2 无条件全量 + 材料提问驱动 + 英文man） |
| D8 | 编排层 P↔E 回路：agent.chat 以 {blocked,missing} 为触发（timeout/exit≠0 仅入失败上下文、不触发——2026-11-15 评审统一三处口径）持失败清单二次规划（≤1 轮、总帽跨轮累计、同类失败即停、无新增即停）；plan() 仅扩可选失败上下文参数、保持单次纯调用；失败信息由"仅向用户陈述"升级为"同时向 planner 回流"（§5.5） | 已确认（2026-11-15） |
