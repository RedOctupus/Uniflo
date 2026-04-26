# 跨模块核心功能需求索引

本文档用于给出当前优先级、跨模块能力域、P1 已完成边界，以及 post-P1 的实现顺序索引。

它不再充当唯一开发入口。具体开发应分别进入：

- [前端任务入口](../frontend/README.md)
- [后端任务入口](../backend/README.md)
- [共享契约入口](../shared_contracts/README.md)
- [测试入口](../testing/README.md)

## 当前优先级

- `P1`：run-owned 主链已经完成并在 [P1 Closeout And Acceptance](../../architecture/p1_closeout_and_acceptance.md) 中正式收口。
- `P2`：已完成自然语言主交互路由、本地二级 skill 检索复用、未命中回退 P2-5，LLM/检索辅助分类、候选确认、参数补全、参数确认和执行闭环，执行后保存/调整闭环，P2-6D 自然语言真实可用性收尾，P2-7 已保存二级 skill 最小定时触发执行闭环，P2-8 复杂多一级 skill 主链路 closeout，P2-9 主链路可靠性收尾，P2-10 远程 skill 安装与依赖执行收尾，以及 P2-11 LLM-agent dialog 与 tool argument policy。P2 后续仍需按 `P2-12` 二级数据流联动、`P2-13` 正式 first-level renderer skill、P2 final acceptance / closeout 顺序收口。
- `P3`：在核心二级 skill 闭环稳定后，进入 memory、recommendation、learning、更广 checkpoint/recovery 等智能化与长期运行能力。
- `P4`：在用户登录、身份、权限具备后，再做 Market 发布、安装、治理和远程分发。

## P1 已完成边界

`007` 完成后，P1 的 accepted mainline 是：

`create -> plan -> auto skill select/bind -> approve -> execute -> checkpoint query -> recover`

P1 已保证：

- 统一以 `Run` 作为执行主对象
- 真实 planner 可生成 plan
- approve 后可进入真实 execution bridge
- 单 skill 自动选择与绑定可工作
- capability-driven routing baseline 已建立
- event / audit / artifact / relation 可查询
- 最小 checkpoint / recover 已接入主链

P1 不包含：

- Chat / Session / Run 的完全统一
- 一级 / 二级 skill 的完整平台化对象体系
- 二级 skill 自动编排创建保存
- 定时或条件触发执行
- memory / feedback / recommendation / learning
- 用户登录、Market 发布与治理

## 已完成的 P2 基础

| 切片 | 状态 | 当前事实 |
| --- | --- | --- |
| `P2-1` Skill Creation Framework | `complete` | `008` 已提供 controlled creation framework、最小创建样例、注册、eligibility 和最小执行验证。 |
| `P2-2` First-level Skill Acquisition | `complete` | `009` 已提供本地检索、远程检索/确认安装、创建 fallback、解释链路。`014` 已加固真实远程 skill usability verification，避免 false `remote_install`。 |
| `P2-3` Second-level Minimum Assembly / Execution | `complete` | `010` 已提供正式二级 skill definition、显式一级 refs 组装、本地持久化、执行、artifact/audit 关联。 |
| `P2-4A` Skill Lifecycle Boundary | `complete` | `012` 已将 skill lifecycle 从 `data_ingest` 拆到 `modules/skill_lifecycle`。 |
| `P2-4` Personal Space Minimum Assetization | `complete` | `013` 已提供 `modules/personal_space`，可保存、list/detail/update/disable/delete/execute 二级 skill 个人资产。 |
| `P2-5` Second-level Automatic Composition And Save | `complete` | `015` 已提供从自然语言需求自动生成、执行验证并保存二级 skill 的最小闭环。 |

## 当前能力域拆分

| 能力域 | 当前事实边界 | 说明 |
| --- | --- | --- |
| Run Mainline | `P1` 已完成 | 以 run 为主对象的 create/plan/approve/execute/checkpoint/recover 主链已经成立。 |
| Skill Supply | `P2` 已完成基础 | 一级 skill creation / acquisition / remote verification 已形成可复用供给链。 |
| Second-level Skill Object | `P2` 已完成基础 | 二级 skill 已是可持久化、可加载、可执行的对象，不是一次 run 结果。 |
| Personal Space | `P2` 已完成基础 | 本地用户个人空间可保存和复用二级 skill asset。 |
| Core Interaction | `P2` 已完成 P2-6A/B/C/D 主交互路由、执行、保存/调整与真实可用性收尾 | 自然语言主交互路由、本地二级 skill 检索复用、未命中回退创建、自然语言参数抽取、状态化 dialog intent、真实 provider/mock policy、候选展示、结果渲染、执行后保存和不满意调整已具备。P2-7 已补最小触发执行入口。 |
| Complex Mainline Closeout | `P2` 已完成复杂多一级 skill 主链路收口 | P2-8 已补复杂需求 coverage check、候选拒绝 continuation、多一级显式 sequential auto-compose、本地优先一级能力匹配、远程确认 continuation、语义 usability gate、provider/mock 归因、数据源城市参数化和 P2-7 回归边界。P2-8 后的真实验证暴露问题已经由 P2-9/P2-10/P2-11 逐步收口；剩余 P2 能力继续进入 P2-12/P2-13 和 final acceptance，不直接跳到 P3。 |
| Mainline Reliability | `P2` 已完成可靠性收尾 | P2-9 已修复真实主链路中 mock/provider 策略、澄清续接、trigger 错误传播、参数继承和非旅游复杂任务失败恢复，保证已完成能力不会假成功。 |
| Remote Skill Install And Dependency Execution | `P2` 已完成远程安装依赖收尾 | 远程一级 skill 真实安装、身份匹配、依赖确认/安装、安装后执行验证已在 P2-10 收口；Market 发布治理仍后置。 |
| LLM-agent Dialog / Tool Argument Policy | `P2` 已完成 | 用户意图、确认/拒绝/修改、参数抽取、工具参数生成、skill input mapping 和 provider config mapping 已以统一 policy 为主路径；规则只保留为安全护栏、schema 校验、降级 fallback、测试可控性和审计。 |
| Second-level Dataflow Execution | `P2` 后续 | 二级 skill 中上游一级 skill 输出作为下游一级 skill 输入的显式数据流联动，仍属于 P2 核心执行能力，不属于 P3 自动编排或 learning。 |
| Renderer | `P2` 后续 | 正式 first-level renderer skill 已从原 P2-10 后移为 P2-13。 |
| P2 Final Acceptance / Closeout | `P2` 后续 | 在 P2-12/P2-13 完成后，用 clean-env、真实 LLM、真实 provider、远程 SkillsMP、复杂二级链路、触发执行和回归测试统一验收 P2，不新增功能主题。 |
| Triggering | `P2` 已完成最小定时触发执行 | 已保存 personal-space 二级 skill 可创建 one-shot/daily/weekly trigger，并通过 deterministic tick/manual fire 复用 personal-space/P2-3 执行路径。 |
| Intelligence | `P3` | memory、recommendation、learning、feedback、更广 recovery。 |
| Identity / Market | `P4` | 登录、权限、发布、安装、治理、远程分发；没有身份系统前不做 Market 主线。 |

## P2 当前正确顺序

### 1. `P2-5` 二级 Skill 自动编排创建保存 - 已完成

目标：让 Uniflo 能从自然语言需求自动生成可复用二级 skill，并保存为可复用对象。

`015` 已完成：

- 根据用户自然语言需求自动拆解任务。
- 自动选择或获取所需一级 skill。
- 自动生成二级 skill definition。
- 自动建立显式 step、输入输出映射、失败策略和最小执行验证。
- 执行成功后保存到个人空间，或给出明确保存决策。
- 支持通过生成的二级 skill 和个人空间资产立即执行验证。

边界：

- 不做 Market。
- 不做用户登录。
- 不做 recommendation / learning。
- 不把自动编排扩成自学习系统。

### 2. `P2-6A` 自然语言主交互路由 + 本地二级 Skill 检索 + 未命中回退 P2-5 - 已完成

目标：用户只需要描述需求，系统自动判断是否需要 skill；如果需要二级 skill，先查本地二级 skill / personal space，命中则让用户确认，未命中则回退 `P2-5` 自动编排创建。用户不需要说“创建 skill”“二级 skill”“自动编排”等专业术语。

`016` 已完成：

- 对自然语言输入返回 `chat_only` / `first_level_route` / `second_level_route` / `clarification_required` 结构化判断。
- 纯聊天和简单一级 skill 输入不会进入二级 skill 创建。
- 二级 skill 需求先查 personal space 资产，再查本地 `skills/second_level` definition。
- 候选返回匹配分数、匹配理由、输入要求、能力摘要、输入输出摘要和 pending confirmation gate。
- 本地未命中跳过 Market 和远程二级检索，回退调用 P2-5 `auto_compose_second_level_skill`。
- 新增 public API、runtime tool、主 agent tool collection 注册、prompt guidance 和 `POST /api/interaction/route` 主交互验证入口。

必须包含：

- 对用户自然语言输入做任务类型判断：纯聊天、只需一级 skill、需要二级 skill、需要澄清。
- 纯聊天不进入 skill。
- 一级 skill 足够时走 `P2-2` / 已有一级 skill 执行路径，不强行创建二级 skill。
- 复杂或可复用任务先检索个人空间二级 skill asset。
- 检索本地二级 skill definition 的 `name / description / user_goal / intent / tags / capability summary`。
- 输出候选匹配解释、能力说明和需要的输入参数。
- 命中时让用户确认是否使用该二级 skill。
- 未命中时跳过 Market，并回退 `P2-5` 自动编排创建。
- `P2-5` 创建后展示计划、步骤、输入要求、风险和预期输出，等待用户确认。

边界：

- 不做 Market 检索；Market 等 `P4`。
- 不引入 memory 作为检索前置；参数预填等 `P3`。
- 不做推荐排序或学习。
- 不做定时或条件触发。
- 不要求用户理解 skill 专业术语。

### 3. `P2-6B` 二级 Skill 命中后的参数补全、确认、执行体验 - 已完成

目标：当本地二级 skill 命中或 `P2-5` 创建出新二级 skill 后，系统能用自然语言/少量确认动作完成参数收集、确认和执行；同时把 P2-6A 的关键词分类升级为可降级的 LLM/检索辅助分类。

必须包含：

- 根据二级 skill input contract 抽取用户已提供参数。
- 对缺失参数进行自然语言追问。
- 展示待执行参数，让用户确认、修改或取消。
- 用户确认后通过 `P2-3` execution path 执行二级 skill。
- 执行结果可解释地返回给用户。
- LLM/检索辅助分类输入包含用户原始输入、一级 skill 摘要、二级 skill definition 摘要、个人空间 asset 摘要和 pending session 摘要。
- LLM 分类输出经过 schema 校验；无配置、调用失败、低置信度或不可信输出时降级到 deterministic classifier。
- `first_level_route` 接入 `P2-2` acquisition，并保留远程安装/依赖安装 pending confirmation。

边界：

- 不做 memory 参数预填；`P3-2` 再接入 memory routing。
- 不做复杂表单系统。
- 不做自动触发任务。

### 4. `P2-6C` 执行后保存 / 不满意后调整二级 Skill

目标：执行完成后，系统能让用户通过自然语言决定是否保存、是否调整当前二级 skill。

`018` 已完成：

- 对未保存的成功二级 skill，询问用户是否保存到 personal space。
- 用户确认后复用 `P2-4` 保存能力。
- 用户不满意时，支持自然语言提出调整要求。
- 调整后重新验证、执行，并再次进入保存决策。
- 保留调整原因、版本/来源说明和执行验证结果。

边界：

- 不做 Market 发布。
- 不做自动学习权重调整。
- 不做 memory 写回；`P3` 再处理历史沉淀。

### 5. `P2-7` 二级 Skill 触发执行 - 已完成

目标：让已保存的二级 skill 能被定时触发执行。该能力服务于已有二级 skill 的自动运行，不是用户即时自然语言任务主链路的前置。

`020` 已完成：

- 为个人空间中的二级 skill 创建最小触发任务。
- 支持 one-shot、daily、weekly 定时触发。
- 支持 active、paused、disabled、delete 生命周期控制。
- 触发后进入 personal-space/P2-3 execution path。
- 记录最小运行结果、失败原因、run id 和 artifact refs。
- 提供 API、runtime tool 和最小 chat 确认接入。

必须包含：

- 为个人空间中的二级 skill 创建最小触发任务。
- 支持定时触发；条件触发仅保留 schema 边界，复杂条件引擎后置。
- 支持启用、暂停、删除触发任务。
- 触发后进入现有二级 skill execution path。
- 记录最小运行历史、失败原因和关联 run / artifact。

边界：

- 不做完整 Scheduler 平台。
- 不做 Market。
- 不做长期自动恢复策略。
- 不做 recommendation / learning 驱动的主动触发。

### 6. `P2-8` 复杂多一级 Skill 主链路收口 - 已完成

目标：让真实复杂可复用自然语言任务在 P2 主链路内诚实闭环。

`022` 已完成：

- 对复杂需求计算 required / covered / missing capability areas。
- 防止 weather-only 等单一能力候选冒充完整复杂方案。
- 用户拒绝 coverage-insufficient 候选并要求继续时，进入 P2-5 auto-compose fallback。
- `/api/chat` 对复杂任务允许最多 3 个显式 sequential first-level refs。
- 一级需求归一化覆盖酒店、住宿、餐饮、吃饭、景点、门票、本地生活、旅行推荐、路线和行程。
- 本地一级 skill 按 manifest capabilities、platform/category、description/source metadata 排序，不硬编码默认本地生活/旅行 skill。
- auto-compose 中远程/依赖确认可暂停并恢复剩余 acquisition、assembly、validation、候选确认和执行。
- 远程 usability gate 拒绝与用户输入语义不匹配、placeholder、help/demo 或 mock 输出。
- command 型远程 skill provider/source 不再默认归因为 mock。
- Meituan-style 数据源按用户 query/input/constraints 提取城市，弱默认 city 不覆盖用户城市。
- P2-7 trigger clarification/confirmation/manual fire 回归保持可用。

边界：

- 不做 P3 memory、recommendation、learning 或动态编排。
- 不做 Market、identity、权限、远程二级 skill 市场检索。
- 不做主链路可靠性总收口；该项进入 P2-9。
- 不做远程 skill 安装与依赖执行收口；该项进入 P2-10。
- 不做 LLM-agent dialog/tool argument policy；该项进入 P2-11。
- 不做二级数据流联动执行；该项进入 P2-12。
- 不做正式 first-level renderer skill；该项进入 P2-13。

### 7. `P2-9` 主链路可靠性收尾 - 已完成

目标：把 P2-8 真实复杂主链路验证中暴露出的可靠性问题收口，确保系统不假成功、不丢 pending、不把 provider 错误包装成成功。

必须包含：

- 真实场景验证中，一级 weather/provider 路径不能在未显式开发调试时使用 mock 作为成功结果。
- 模糊需求应进入 clarification pending，并能在用户补充后继续，不应直接 `FIRST_LEVEL_ACQUISITION_FAILED` 或掉回普通聊天。
- trigger fire 对下游一级 skill/provider 的错误、空结果、超时和 partial failure 必须诚实传播到 trigger result。
- trigger 复用已确认参数时，不应把用户后续触发语误拼接成业务 query，也不应丢失 city/date/travelers 等已确认输入。
- 非旅游复杂任务在能力缺失时应保持结构化失败或可恢复 pending，不应进入无上下文的普通聊天。
- 回归覆盖 chat_only、first_level_route、clarification_required、second_level_route、本地命中、P2-5 fallback、保存、trigger create/manual fire。

边界：

- 不做远程 skill 安装与依赖执行；该项进入 P2-10。
- 不做 LLM-agent dialog/tool argument policy；该项进入 P2-11。
- 不做二级 step 间数据流联动；该项进入 P2-12。
- 不做正式 first-level renderer skill；该项进入 P2-13。
- 不做 memory、recommendation、learning 或 Market。

### 8. `P2-10` 远程 Skill 安装与依赖执行收尾

目标：让 P2-2/P2-5/P2-8 中的远程一级 skill 获取路径可以在真实网络与真实 provider 环境中安装、依赖确认、执行验证，并在失败时给出结构化原因。

必须包含：

- SkillsMP 搜索命中后，确认安装的 skill identity / package / command 与候选语义一致。
- `installed_skill_mismatch`、`skills_add_failed`、command missing、help/demo/placeholder output 等均不得返回成功。
- 远程 skill 需要依赖安装时，进入 `dependency_confirmation_required`，用户确认后安装依赖并继续执行验证。
- 安装成功后必须进入真实可执行验证，不能只以“已下载/已注册”作为可用结论。
- 主链路 fallback 使用远程 skill 时，pending continuation 能恢复剩余 acquisition、assembly、validation、candidate confirmation 和 execution。

边界：

- 不做用户登录、权限、发布治理或远程二级 skill Market。
- 不做 provider 质量市场化排序。
- 不做 P3 memory/recommendation/learning。

### 9. `P2-11` LLM-agent Dialog 与 Tool Argument Policy

目标：把当前局部 schema + fallback 的 dialog intent、参数抽取和工具参数归一化升级为统一、可审计、可降级的 LLM-agent policy。主路径由 LLM-agent 理解用户需求、选择允许动作、抽取参数、生成工具参数、映射 skill inputs 和 provider config；规则不再承担需求覆盖，只作为工程护栏。`025` 已完成该目标。

必须包含：

- 多意图识别：确认、拒绝、修改、保存、结束、调整、追问、补参、触发任务创建/控制。
- 根据当前 pending state 限定允许动作，避免“非拒绝即确认”。
- 参数抽取、tool args 生成、skill input mapping、provider config mapping 统一走 LLM-agent policy，覆盖 `/api/chat` first-level route、P2-2 acquisition verification inputs、P2-5 auto-compose generated inputs、P2-7 trigger inherited/default inputs、`data_ingest_fetch` 直接调用和 remote command skill CLI placeholders。
- LLM 输出必须经过 schema 校验、置信度门控、provider/tool contract 校验和 deterministic fallback。
- 用户自然表达不应依赖固定短语，例如“用第一个”“保存”“确认执行”，也不应依赖 `query:` 这类内部格式。
- 规则只保留为安全边界、schema 校验、失败判定、测试可控性、性能优化、兼容旧数据和审计证据，不再用于枚举覆盖业务需求或 skill 类型。
- 保留完整解释：为什么进入当前 intent、抽取了哪些参数、哪些参数来自用户/记忆/默认值、还需要什么输入、下一步会触发什么 mutation。

边界：

- 不做 P3 memory 参数预填或长期学习。
- 不做 recommendation / learning。
- 不把 dialog/tool policy 变成开放式长期代理规划。
- 不重写所有 provider；本切片建立统一机制并迁移 P2 主链路，具体 provider 深度优化后续逐步处理。

### 10. `P2-12` 二级 Skill 数据流联动执行

目标：让二级 skill 的多个一级 skill step 不只是并列执行同一输入，而是可以显式声明上游输出到下游输入的映射关系，支持真实复杂任务中的联动执行。

必须包含：

- 在 second-level definition 中表达 step 输出、intermediate artifact 和下游 input binding。
- 支持上游一级 skill 的结构化输出经过 schema 校验后进入下游一级 skill。
- 执行报告展示每一步输入来源、输出摘要、映射结果和失败边界。
- 若上游失败、输出为空或 schema 不匹配，下游 step 应按声明策略跳过、失败或请求用户补充。
- 自动编排生成二级 skill 时可以生成显式数据流，但必须可解释、可验证。

边界：

- 这是显式数据流执行，不是 P3 的开放式自动编排、self-learning 或 recommendation。
- 不引入 memory 参数预填。
- 不做 Market。

### 11. `P2-13` 正式 First-level Renderer Skill

目标：把当前 orchestration 层 helper 形式的结果展示能力收敛为正式 first-level renderer skill，使结果渲染成为可复用、可替换、可审计的一级能力。

必须包含：

- Renderer 作为正式一级 skill，具备 manifest、input/output contract、provider/source 归因和执行验证。
- 支持至少 weather、local-life/travel、multi-step itinerary 等 P2 主链路结果的用户化摘要。
- 二级 skill 可以显式引用 renderer step，而不是只依赖 orchestration helper。
- 渲染结果应记录 artifact/audit relation。

边界：

- 不做前端富文本编辑器。
- 不做 Market 发布。
- 不做 P3 个性化推荐渲染。

### 12. P2 Final Acceptance / Closeout

目标：在 `P2-12` 和 `P2-13` 完成后，对整个 P2 主链路做最终验收和文档收口，确认进入 P3 前没有属于 P2 的 blocker。

必须包含：

- clean-env 验证：清理验证过程中生成的临时 user skill、second-level skill、personal asset、trigger 和 runtime artifacts，保留预设 skill。
- 真实 LLM / API / provider 验证：覆盖纯聊天、一级 skill、二级 skill、本地二级复用、未命中自动编排、远程一级 skill 获取、依赖确认、数据流联动、renderer skill、保存和触发执行。
- 回归验证：P2-1 到 P2-13 的 targeted 自动化测试和主链路真实场景验证。
- 文档收口：同步 roadmap、capability matrix、testing、backend、frontend、shared contracts 和 architecture closeout 状态。

边界：

- 不新增 P2 功能主题。
- 不把 P3 memory/recommendation/learning 提前塞入 P2 closeout。
- 不把 P4 identity/Market/provider governance 提前塞入 P2 closeout。

## P3 正确顺序

### 1. `P3-1` Memory Baseline

目标：建立对话内和跨对话的基础记忆，但不做学习。

必须包含：

- Conversation memory：单个对话摘要、当前目标、已确认参数、已确认事实、使用过的 skill / 二级 skill、执行结果摘要、用户反馈。
- Global cross-conversation memory：跨对话的历史任务摘要、常用参数、常用二级 skill、重要事实、用户明确要求保留的信息、历史成功/失败记录。
- Memory extraction：从对话、run、执行结果中抽取结构化记忆。
- Memory retrieval：按当前需求召回相关记忆。
- Memory injection：把召回记忆注入 planning / acquisition / second-level skill reuse。
- 用户可显式保存、删除、禁用 memory。

边界：

- 不做推荐。
- 不做学习排序。
- 不自动改写用户偏好。

### 2. `P3-2` Memory Routing

目标：根据当前需求决定是否使用历史对话、历史参数或历史二级 skill。

必须包含：

- 通过 memory 找历史对话和历史参数。
- 通过 memory 辅助补参数。
- 通过 memory 辅助解释为什么复用某个二级 skill。
- 在本地二级 skill 检索、自动创建、询问用户之间做路由。

### 3. `P3-3` Recommendation

目标：基于已有对象和 memory 主动推荐，但不训练模型。

必须包含：

- 推荐已有本地二级 skill。
- 推荐保存当前成功组合。
- 推荐常用参数。
- 推荐触发任务。
- 推荐替换低质量 skill。

### 4. `P3-4` Learning

目标：根据反馈和执行结果调整未来行为。

必须包含：

- 根据用户反馈调整排序。
- 根据失败率降低 skill 权重。
- 根据成功率提升组合优先级。
- 根据用户偏好调整默认行为。
- 记录 provider / skill 质量趋势。

### 5. `P3-5` 更广 Checkpoint / Recovery

目标：把恢复能力从 P1 最小 run boundary 扩展到自动编排、二级 skill step、触发任务和远程 skill 替换。

必须包含：

- 二级 skill step-level checkpoint。
- 自动编排过程恢复。
- 触发任务失败恢复。
- remote skill 替换后恢复。
- 长任务中断恢复。

## P4 正确顺序

### 1. `P4-1` 用户登录 / 身份 / 权限

- 用户账户。
- 登录状态。
- 个人空间隔离。
- 发布权限。
- API 权限边界。

### 2. `P4-2` Market Minimum

- 发布个人二级 skill。
- 市场搜索 / 详情。
- 安装到个人空间。
- 作者、版本、来源、验证状态。
- 最小治理。

### 3. `P4-3` Market Governance

- 审核。
- 举报。
- 下架。
- 版本管理。
- 可信标记。
- provider 质量治理。

## 跨模块映射

| 主题 | backend | frontend | shared contracts | testing | 优先级 |
| --- | --- | --- | --- | --- | --- |
| P1 Mainline | `run_kernel` / `chat_and_run_api` / `planning_and_coordination` / `audit_trace_and_artifacts` | `chat_and_run_console` / `plan_control` / `run_timeline_and_audit` | `run_plan_event` | P1 mainline regression | `P1-complete` |
| Skill Creation Framework | `modules/skill_lifecycle` creation service | 最小创建样例入口 | skill creation contracts | framework + sample tests | `P2-1-complete` |
| First-level Skill Retrieval And Acquisition | `modules/skill_lifecycle` acquisition service | 检索/下载/创建解释入口 | retrieval / acquisition contracts | retrieval/acquisition tests | `P2-2-complete` |
| Second-level Skill Minimum Assembly | `modules/skill_lifecycle` second-level service | 组装与执行交互面 | second-level assembly contracts | assembly/execution tests | `P2-3-complete` |
| Personal Space Minimum | `modules/personal_space` save/list/detail/update/disable/delete/execute | 个人空间与最小保存复用面 | personal-space contracts | asset lifecycle tests | `P2-4-complete` |
| Second-level Automatic Composition And Save | `modules/skill_lifecycle` 自动编排创建、验证、保存 service | 自动创建/保存交互面 | auto-composition + save contracts | auto-compose + save tests | `P2-5-complete` |
| Natural-language Main Interaction Routing | chat/API/CLI routing + second-level retrieval + P2-5 fallback + trigger confirmation | 需求判断、候选确认 gate、参数追问、执行、执行后保存/调整与最小触发创建/控制已完成 | main interaction / retrieval / confirmation / post-execution / trigger contracts | real natural-language mainline e2e | `P2-6A/B/C/D/P2-7-complete` |
| Second-level Trigger Execution | `modules/task_triggers` + personal-space execution bridge | 触发任务管理、deterministic tick、manual fire、结果和失败记录 | trigger contracts | trigger execution e2e | `P2-7-complete` |
| Mainline Reliability Closeout | chat/API pending state、provider policy、trigger result propagation | 澄清续接、真实 provider 策略、trigger 错误传播、参数继承 | mainline reliability contracts | real complex route regression | `P2-9-complete` |
| Remote Skill Install And Dependency Execution | `modules/skill_lifecycle` remote acquisition + dependency verifier | 远程安装确认、依赖确认、安装后执行验证 | remote acquisition/dependency contracts | real SkillsMP install/dependency tests | `P2-10` |
| LLM-agent Dialog And Tool Argument Policy | chat/API dialog policy service + skill runtime/tool argument normalizer | 多意图、pending-state 限定、LLM-agent 参数抽取、tool args、skill input mapping、provider config mapping，规则只作护栏 | dialog/tool policy contracts | dialog/tool policy safety and real mainline tests | `P2-11` |
| Second-level Dataflow Execution | `modules/skill_lifecycle` second-level executor | step 输出到下游输入的显式映射、intermediate artifacts | second-level dataflow contracts | multi-step dataflow execution tests | `P2-12` |
| First-level Renderer Skill | renderer first-level skill + execution bridge | 正式 renderer skill、结果 artifact 和 audit relation | renderer skill contracts | renderer skill execution tests | `P2-13` |
| P2 Final Acceptance / Closeout | cross-module validation and docs | clean-env P2 全链路验收、真实 LLM/provider/remote/dataflow/renderer/trigger 回归、文档一致性 | no new product contract unless regressions require it | P2 end-to-end acceptance report | `P2-final` |
| Memory Baseline / Routing | memory extraction/store/retrieval/injection | memory 管理与解释 | memory contracts | memory retrieval/injection tests | `P3-1/2` |
| Recommendation / Learning | recommendation/feedback/quality services | 推荐与反馈交互 | feedback/recommendation contracts | recommendation/learning eval | `P3-3/4` |
| Identity / Market | auth / market services | login / market UI | identity / market contracts | market governance tests | `P4` |

## 当前开发判断

对当前仓库，最重要的事实边界是：

- 不应再把未完成的 skill 平台化目标误算成 `P1` 未完成。
- Market 已后置到 `P4`，因为它依赖用户登录、身份、权限和发布治理。
- `P2` 已补 Uniflo 二级 skill 最小触发执行、复杂多一级主链路 closeout、主链路可靠性收尾、远程安装依赖和 LLM-agent dialog/tool argument policy；进入 P3 前还需完成二级数据流联动、正式 renderer skill 和 P2 final acceptance / closeout。
- `P3` 才进入 memory、recommendation、learning 和更广恢复策略。
- 本地二级 skill 检索应先基于 skill 自身 metadata，不应把 memory 作为前置依赖；Market 检索在 P4 前跳过。

## Follow-up 关系

post-P1 的已知 follow-up 仍应留在 [docs/architecture/followups/README.md](../../architecture/followups/README.md) 管理，包括但不限于：

- routing fairness / residual hardcoding 清理
- legacy capability manifest 迁移
- checkpoint recovery lifecycle 扩展
- remote skill provider governance

这些 follow-up 不应反向改写当前 P1 完成声明，也不应在 P2 切片中顺手扩大成大重构。
