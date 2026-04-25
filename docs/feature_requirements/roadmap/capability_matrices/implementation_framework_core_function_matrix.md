# 实现框架核心功能矩阵

本矩阵用于从实现框架角度说明当前三层优先级、能力域现状与缺口。

## 当前解释边界

- `P1` 已完成并已正式收口，不应再把 skill 平台化对象体系误读为 `P1` 未完成项。
- `P2` 已完成 `P2-1` 到 `P2-10`，后续正确顺序是：
  1. `P2-6A`：自然语言主交互路由 + 本地二级 Skill 检索 + 未命中回退 P2-5
  2. `P2-6B`：参数补全、确认、执行体验
  3. `P2-6C`：执行后保存 / 不满意后调整二级 Skill
  4. `P2-7`：二级 Skill 触发执行
  5. `P2-8`：复杂多一级 Skill 主链路 closeout
  6. `P2-9`：主链路可靠性收尾
  7. `P2-10`：远程 Skill 安装与依赖执行收尾
  8. `P2-11`：LLM-agent dialog 与 tool argument policy
  9. `P2-12`：二级 Skill 数据流联动执行
  10. `P2-13`：正式 first-level renderer skill
- `P3` 才进入 memory baseline、memory routing、recommendation、learning 和更广 checkpoint/recovery lifecycle。
- `P4` 才进入用户登录、身份、权限、Market 发布/安装/治理和远程分发。

## 能力矩阵

| 层级 | 子域 | 能力 | 优先级 | 目标 | 当前状态 | 当前事实 | 主要缺口 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Run Mainline | Run Kernel | Run 主链、plan、approve/execute、checkpoint/recover | `P1-Core Platform` | 让系统围绕 run 主对象稳定运行 | `已完成` | `001`-`007` 已正式收口 P1 主链 | post-P1 不再以这里为主战场 |
| Routing Baseline | Selector / Router | 单 skill 自动选择、绑定、capability-driven routing baseline | `P1-Core Platform` | 让 run 主链可安全命中单一 executable skill | `已完成` | `004`/`005` 已完成并真实验证 | 更深 fairness / migration 属于 follow-up |
| Skill Creation Framework | Creation Infra | skill schema、manifest、目录生成、注册、最小校验、最小执行验证、最小创建样例 | `P2-Platform Expansion` | 为一级/二级 skill 生产提供统一底座 | `已完成` | `008` 已提供 controlled creation framework 和最小样例 | 后续只作为 P2-2 fallback 复用 |
| First-level Skill Supply | Local Retrieval | 本地一级 skill 检索 | `P2-Platform Expansion` | 优先复用本地已有一级 skill | `已完成` | `009` 已提供 local-first acquisition service 和 `local_hit/local_miss` explanation | 本地二级检索仍属 P2-6A |
| First-level Skill Supply | Remote Retrieval And Install | 远程一级 skill 检索与安装 | `P2-Platform Expansion` | 本地未命中时补齐远程已有能力 | `已完成` | `009` 已接入 remote search/install，`014` 已用真实 SkillsMP 场景加固 usability verification | Live remote 仍依赖环境凭据和 provider 可用性 |
| First-level Skill Supply | Local First-level Skill Creation | 远程也没有时创建一级 skill | `P2-Platform Expansion` | 把“找不到能力”转成“补齐能力” | `已完成` | `009` 已复用 `008` creation framework 作为 controlled fallback | 不扩展为开放式自动生成 |
| First-level Skill Supply | Retrieval / Acquisition Explanation | 命中 / 未命中 / 下载 / 创建原因解释 | `P2-Platform Expansion` | 让 retrieval/acquisition 成为正式产品能力 | `已完成` | `009` 已新增 structured explanation contract | 二级 retrieval explanation 留给 P2-6A |
| Second-level Skill | Minimum Assembly | 基于显式一级 skill refs 组装二级 skill | `P2-Platform Expansion` | 让二级 skill 成为真正可执行对象 | `已完成` | `010` 已提供正式二级 skill definition、单 ref 兼容、显式三 ref 顺序组装和本地持久化 | 自动编排创建保存留给 P2-5 |
| Second-level Skill | Minimum Execution Contract | 二级 skill 的最小执行契约与 source run / artifact / audit 关联 | `P2-Platform Expansion` | 让二级 skill 可引用、可运行、可解释 | `已完成` | `010` 已提供执行入口、artifact refs 与 audit relation refs，并按声明顺序调用显式 refs | 自动编排创建保存留给 P2-5 |
| Skill Lifecycle Boundary | Module Ownership | skill registry/local library/parser/factory、creation、acquisition、second-level assembly 归入 `modules/skill_lifecycle` | `P2-Platform Expansion` | 避免 skill 生命周期能力混入 data source 模块 | `已完成` | `012` 已完成模块边界调整并保留 compatibility forwarders | 后续新 skill lifecycle 能力应默认进入 `modules/skill_lifecycle` |
| Asset Lifecycle | Personal Space Minimum | 保存、列表、详情、update、disable/delete、execute | `P2-Platform Expansion` | 只保存已有明确复用语义的二级 skill 对象 | `已完成` | `013` 已提供 `modules/personal_space` 和 runtime/API adapter | 完整历史视图和依赖展示留给后续 |
| Orchestration | Second-level Automatic Composition And Save | 从自然语言需求自动拆解、选择/获取一级 skill、生成二级 skill definition、验证并保存 | `P2-Core Automation` | 让 Uniflo 核心能力从“手动显式 refs”升级为“自动创建可复用二级 skill” | `已完成` | `015` 已提供 auto-composition contract、LLM planner bridge、P2-2 acquisition reuse、P2-3 validation、P2-4 save decision/result 和解释链 | 后续不在此切片扩展触发、本地二级检索、memory 或 Market |
| Main Interaction | Natural-language Routing And Local Retrieval | 判断纯聊天/一级 skill/二级 skill/澄清；本地二级 skill / personal asset 检索；未命中回退 P2-5 | `P2-Core Interaction` | 用户只描述需求，不需要理解 skill 专业术语 | `已完成` | `016` 已提供 main interaction router、metadata search、候选解释、confirmation gate 和 miss-to-P2-5 choreography | 参数补全、确认执行和执行后保存/调整已由 P2-6B/C 补齐 |
| Main Interaction | Parameter Confirmation And Execution | LLM/检索辅助分类；根据 input contract 抽取/追问参数，用户确认后执行二级 skill | `P2-Core Interaction` | 把命中或新建的二级 skill 变成自然语言可执行体验 | `已完成` | `017` 已提供 schema-validated assisted classifier、deterministic fallback、pending state、候选确认、补参、参数确认、P2-3 执行和 P2-2 first-level acquisition 接线 | 执行后保存/调整已由 P2-6C 补齐 |
| Main Interaction | Save Or Adjust After Execution | 执行后询问保存；不满意时自然语言调整二级 skill 并重新验证 | `P2-Core Interaction` | 让可复用二级 skill 在用户满意后沉淀 | `已完成` | `018` 已提供 post-execution review pending state、personal-space save、no-save/end、P2-5 adjustment candidate 和 streaming parity | 复杂版本管理、diff UI、自动学习不在 P2-6C |
| Main Interaction | Natural Provider And Renderer Closeout | 自然语言参数抽取、状态化 dialog intent、真实 provider/mock policy、候选展示、执行结果渲染 | `P2-Core Interaction` | 让 P2-6 主链路从功能闭环提升到自然语言真实可用 | `已完成` | `019` 已提供不依赖 `query:` 的参数抽取、确认语过滤、状态化 intent fallback、weather/open_meteo 默认、mock/demo 标注降权和用户可读 renderer；closeout 已确认剩余 renderer/dialog/provider governance 风险后置且不阻塞 P2-7 | 正式 first-level renderer skill、LLM-agent dialog/tool policy、memory 和 Market/治理仍留给后续 |
| Triggering | Second-level Trigger Execution | 对已保存二级 skill 建立最小定时触发任务 | `P2-Core Automation` | 让可复用二级 skill 能在用户指定时间运行 | `已完成` | `020` 已提供 trigger contract、SQLite store、API/runtime tools、deterministic tick/manual fire、pause/resume/disable/delete、personal-space/P2-3 执行复用和结构化失败记录 | 复杂条件引擎、分布式 scheduler、P3 recommendation/memory 仍后置 |
| Main Interaction | Complex Multi-Skill Mainline Closeout | 复杂需求 coverage、候选拒绝 continuation、多一级 explicit sequential auto-compose、远程确认恢复、语义 usability、provider/mock 归因和数据源参数化 | `P2-Core Interaction` | 让真实复杂可复用任务在 P2 主链路内诚实闭环 | `已完成` | `022` 已防止单一能力候选冒充完整方案，支持本地优先一级能力匹配、远程/依赖 pending continuation、语义不匹配失败、弱默认城市不覆盖用户城市，并保持 P2-7 回归 | P2-8 后真实验证暴露的可靠性、远程安装依赖、二级数据流联动继续留在 P2 收口 |
| Main Interaction | Mainline Reliability Closeout | 真实 provider/mock 策略、clarification continuation、trigger 错误传播、已确认参数继承、非旅游复杂任务恢复 | `P2-Core Interaction` | 保证 P2 主链路不假成功、不丢 pending、不把 provider 错误包装成成功 | `已完成` | `023` 已阻止 mock/demo/空 provider 冒充成功，持久化澄清续接，传播 trigger 下游失败/partial，继承保存 asset 的确认输入，并对非旅游复杂任务返回结构化失败 | 远程安装依赖、数据流、完整 dialog policy 和 renderer 仍后置 |
| First-level Skill Supply | Remote Install And Dependency Execution | 远程 skill identity 匹配、安装、依赖确认/安装、安装后执行验证 | `P2-Platform Expansion` | 让远程一级 skill 获取能在真实网络中成为主链路可用能力 | `已完成` | `024` 已补 remote install evidence、installed identity matching、dependency confirmation/install/resume、execution verification 和 chat/auto-compose continuation 回归 | Market/identity/provider governance 仍后置 |
| Main Interaction | LLM-agent Dialog And Tool Argument Policy | 用户意图、pending-state 限定、参数抽取、tool args 生成、skill input mapping、provider config mapping | `P2-Core Interaction` | 让 LLM-agent 成为需求理解和参数生成主路径，规则仅保留为安全护栏、schema 校验、降级 fallback 和审计 | `已完成` | `025` 已新增统一 policy schema/service，迁移 pending dialog、参数抽取、data_ingest_fetch、acquisition verification、auto-compose validation、trigger input 和 remote command placeholder 路径，并记录 policy evidence / safety blocks | 后续仍可继续收缩 legacy fallback，但 P2-11 主目标已完成 |
| Second-level Skill | Dataflow Execution | 上游一级 skill 输出到下游一级 skill 输入的显式映射和 intermediate artifact | `P2-Core Automation` | 让复杂二级 skill 支持真实步骤联动，而不是并列执行同一原始输入 | `待实现` | 当前 explicit sequential refs 更偏顺序并列执行，缺 typed intermediate binding | 需要 P2-12 收口，不扩成 P3 自动编排 |
| Result Rendering | First-level Renderer Skill | 正式 renderer skill、输入输出契约、artifact/audit 归因 | `P2-Core Interaction` | 把 orchestration helper 收敛成可复用一级能力 | `待实现` | 当前 renderer 是 orchestration 层最小实现 | P2-13 |
| Intelligence | Memory Baseline / Routing | conversation memory、global cross-conversation memory、抽取、检索、注入、路由 | `P3-Intelligence` | 让系统跨对话复用历史需求、参数、事实和成功经验 | `未开始` | 当前仅有文档目标 | 缺 memory schema、store、治理、注入边界 |
| Intelligence | Recommendation / Learning | 推荐、反馈、排序调整、质量趋势 | `P3-Intelligence` | 长期智能化与经验积累 | `未开始` | 当前仅有文档目标 | 缺评估、反馈治理和行为边界 |
| Reliability | Broader Checkpoint / Recovery | 自动编排、二级 step、触发任务、remote replacement 的恢复 | `P3-Reliability` | 扩展 P1 最小 recovery 到长期运行场景 | `未开始` | P1 checkpoint/recover baseline 已完成 | 缺 step-level checkpoint 和 trigger recovery policy |
| Identity / Market | Login / Permission / Market | 用户登录、身份隔离、权限、发布、安装、治理、远程分发 | `P4-Distribution` | 在身份和权限稳定后再做市场流通 | `未开始` | 仅有历史原型和文档目标 | 没有 identity/permission 前不进入 Market 主线 |

## 当前优先级判断

1. `P2-1` 的通用 creation framework 和最小创建样例已经由 `008` 完成。
2. `P2-2` 的一级 skill 检索与获取闭环已经由 `009` 完成。
3. `P2-3` 的二级 skill 最小组装 / 执行闭环已经由 `010` 完成，让二级 skill 先成为真正对象；三来源验证使用显式 refs，不做自动选择或拆任务。
4. `P2-4A` 已完成 skill lifecycle 模块边界调整，`P2-4` 已完成个人空间最小资产化。
5. `P2-5` 已完成二级 skill 自动编排创建保存，让 Uniflo 核心能力从“可手动组装”走向“可自动生成复用对象”。
6. `P2-6A` 已完成自然语言主交互路由、本地二级 skill 检索、命中确认 gate 和未命中回退 P2-5；本地检索先基于二级 skill 自身 metadata，不以 memory 为前置。
7. `P2-6B` 已完成 LLM/检索辅助分类、参数补全、确认执行和 first-level acquisition 接线。
8. `P2-6C` 已完成执行后保存/调整闭环。
9. `P2-6D` 已完成自然语言参数抽取、状态化 dialog intent、真实 provider/mock policy、候选展示和结果渲染收尾。
10. `P2-7` 已完成二级 skill 触发执行，复用 P2-4/P2-3 中保存和确认过的二级 skill 对象。
11. `P2-8` 已完成复杂多一级 skill 主链路 closeout，补齐真实复杂可复用任务的 coverage、fallback、远程确认、语义验证和数据源参数化。
12. `P2-9` 已收口主链路可靠性，修复 mock/provider、澄清续接、trigger 结果传播和非旅游复杂任务恢复。
13. `P2-10` 收口远程一级 skill 安装、依赖确认和安装后执行验证。
14. `P2-11` 已实现 LLM-agent dialog 与 tool argument policy。
15. `P2-12` 收口二级 skill 数据流联动执行。
16. `P2-13` 实现正式 first-level renderer skill。
17. `P3` 才进入 memory、recommendation、learning 和更广 recovery。
18. `P4` 最后进入 identity 和 Market，避免在登录、权限、发布治理未完成前提前建设市场主线。
