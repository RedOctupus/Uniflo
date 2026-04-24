# 实现框架核心功能矩阵

本矩阵用于从实现框架角度说明当前三层优先级、能力域现状与缺口。

## 当前解释边界

- `P1` 已完成并已正式收口，不应再把 skill 平台化对象体系误读为 `P1` 未完成项。
- `P2` 已完成 `P2-1` 到 `P2-5`，后续正确顺序是：
  1. `P2-6`：二级 Skill 触发执行
  2. `P2-7`：本地二级 Skill 检索与复用
- `P3` 才进入 memory baseline、memory routing、recommendation、learning 和更广 checkpoint/recovery lifecycle。
- `P4` 才进入用户登录、身份、权限、Market 发布/安装/治理和远程分发。

## 能力矩阵

| 层级 | 子域 | 能力 | 优先级 | 目标 | 当前状态 | 当前事实 | 主要缺口 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Run Mainline | Run Kernel | Run 主链、plan、approve/execute、checkpoint/recover | `P1-Core Platform` | 让系统围绕 run 主对象稳定运行 | `已完成` | `001`-`007` 已正式收口 P1 主链 | post-P1 不再以这里为主战场 |
| Routing Baseline | Selector / Router | 单 skill 自动选择、绑定、capability-driven routing baseline | `P1-Core Platform` | 让 run 主链可安全命中单一 executable skill | `已完成` | `004`/`005` 已完成并真实验证 | 更深 fairness / migration 属于 follow-up |
| Skill Creation Framework | Creation Infra | skill schema、manifest、目录生成、注册、最小校验、最小执行验证、最小创建样例 | `P2-Platform Expansion` | 为一级/二级 skill 生产提供统一底座 | `已完成` | `008` 已提供 controlled creation framework 和最小样例 | 后续只作为 P2-2 fallback 复用 |
| First-level Skill Supply | Local Retrieval | 本地一级 skill 检索 | `P2-Platform Expansion` | 优先复用本地已有一级 skill | `已完成` | `009` 已提供 local-first acquisition service 和 `local_hit/local_miss` explanation | 本地二级检索仍属 P2-7 |
| First-level Skill Supply | Remote Retrieval And Install | 远程一级 skill 检索与安装 | `P2-Platform Expansion` | 本地未命中时补齐远程已有能力 | `已完成` | `009` 已接入 remote search/install，`014` 已用真实 SkillsMP 场景加固 usability verification | Live remote 仍依赖环境凭据和 provider 可用性 |
| First-level Skill Supply | Local First-level Skill Creation | 远程也没有时创建一级 skill | `P2-Platform Expansion` | 把“找不到能力”转成“补齐能力” | `已完成` | `009` 已复用 `008` creation framework 作为 controlled fallback | 不扩展为开放式自动生成 |
| First-level Skill Supply | Retrieval / Acquisition Explanation | 命中 / 未命中 / 下载 / 创建原因解释 | `P2-Platform Expansion` | 让 retrieval/acquisition 成为正式产品能力 | `已完成` | `009` 已新增 structured explanation contract | 二级 retrieval explanation 留给 P2-7 |
| Second-level Skill | Minimum Assembly | 基于显式一级 skill refs 组装二级 skill | `P2-Platform Expansion` | 让二级 skill 成为真正可执行对象 | `已完成` | `010` 已提供正式二级 skill definition、单 ref 兼容、显式三 ref 顺序组装和本地持久化 | 自动编排创建保存留给 P2-5 |
| Second-level Skill | Minimum Execution Contract | 二级 skill 的最小执行契约与 source run / artifact / audit 关联 | `P2-Platform Expansion` | 让二级 skill 可引用、可运行、可解释 | `已完成` | `010` 已提供执行入口、artifact refs 与 audit relation refs，并按声明顺序调用显式 refs | 自动编排创建保存留给 P2-5 |
| Skill Lifecycle Boundary | Module Ownership | skill registry/local library/parser/factory、creation、acquisition、second-level assembly 归入 `modules/skill_lifecycle` | `P2-Platform Expansion` | 避免 skill 生命周期能力混入 data source 模块 | `已完成` | `012` 已完成模块边界调整并保留 compatibility forwarders | 后续新 skill lifecycle 能力应默认进入 `modules/skill_lifecycle` |
| Asset Lifecycle | Personal Space Minimum | 保存、列表、详情、update、disable/delete、execute | `P2-Platform Expansion` | 只保存已有明确复用语义的二级 skill 对象 | `已完成` | `013` 已提供 `modules/personal_space` 和 runtime/API adapter | 完整历史视图和依赖展示留给后续 |
| Orchestration | Second-level Automatic Composition And Save | 从自然语言需求自动拆解、选择/获取一级 skill、生成二级 skill definition、验证并保存 | `P2-Core Automation` | 让 Uniflo 核心能力从“手动显式 refs”升级为“自动创建可复用二级 skill” | `已完成` | `015` 已提供 auto-composition contract、LLM planner bridge、P2-2 acquisition reuse、P2-3 validation、P2-4 save decision/result 和解释链 | 后续不在此切片扩展触发、本地二级检索、memory 或 Market |
| Triggering | Second-level Trigger Execution | 对已保存二级 skill 建立最小定时或条件触发任务 | `P2-Core Automation` | 让可复用二级 skill 能在用户指定时间或条件下运行 | `未开始` | P2-3 execution 和 P2-4 personal space 可作为执行目标 | 缺 trigger contract、最小运行历史、失败状态和控制面 |
| Second-level Skill | Local Retrieval And Reuse | 基于本地二级 skill definition 和个人空间 asset metadata 命中需求，命中则执行，未命中则创建 | `P2-Core Automation` | 用户主交互先复用本地二级 skill，避免重复创建 | `未开始` | 具备本地二级 skill 对象和个人空间资产池 | 缺 retrieval contract、metadata index、解释链和 miss-to-create choreography |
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
6. 下一步 `P2-6` 做二级 skill 触发执行，复用 P2-4/P2-5 中保存的二级 skill 对象。
7. `P2-7` 再做本地二级 skill 检索与复用；本地检索先基于二级 skill 自身 metadata，不以 memory 为前置。
8. `P3` 才进入 memory、recommendation、learning 和更广 recovery。
9. `P4` 最后进入 identity 和 Market，避免在登录、权限、发布治理未完成前提前建设市场主线。
