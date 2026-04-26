# 用户交互核心功能矩阵

本矩阵从用户交互顺序解释当前三层优先级。

## 当前解释边界

- `P1` 已完成，用户已可走通：
  `create -> plan -> auto skill select/bind -> approve -> execute -> checkpoint query -> recover`
- `P2` 已完成从 skill 供给到个人空间和自动创建保存的基础链路，后续核心是完善 Uniflo 的二级 skill 主交互：
  - 先有 creation framework
  - 再完成一级 skill 检索与获取
  - 再让二级 skill 可组装、可执行
  - 再保存和管理，形成本地资产池
  - 再把自然语言主交互路由、本地二级 skill 检索、候选确认、参数补全、执行、未命中回退创建、保存/调整闭环补到用户交互最前面
  - 再让二级 skill 支持定时或条件触发执行
  - 再收口复杂可复用多能力任务的 coverage、fallback、远程确认、保存和触发回归
  - 再收口远程 skill 安装依赖、LLM-agent dialog/tool argument policy、二级 step 数据流联动、正式 renderer skill 和 P2 final acceptance
- `P3` 才做 memory、recommendation、learning 和更广恢复。
- `P4` 才做用户登录、身份、权限和 Market。

## 用户主交互顺序

`P2-11` 完成后，post-P1 用户即时任务交互链已经具备主体闭环，并已完成远程安装依赖收尾和 LLM-agent dialog/tool argument policy 收敛；进入 P3 前仍需在 P2 内补齐数据流联动、renderer skill 和 P2 final acceptance：

1. 用户提出需求
2. 系统判断这是纯聊天、一级 skill 任务、二级 skill 任务还是需要澄清
3. 纯聊天直接回答；一级 skill 足够时走一级 skill 路径
4. 复杂或可复用任务先检索本地二级 skill / personal space
5. 命中时展示候选、能力说明、需要的输入参数，并让用户确认是否使用
6. 用户确认后抽取已有参数、追问缺失参数、展示参数供用户确认
7. 参数确认后执行二级 skill
8. 未命中时跳过 Market，回退 P2-5 自动编排创建二级 skill
9. 创建后展示计划、步骤、输入要求、风险和预期输出，让用户确认后执行
10. 执行完成后询问是否保存；用户不满意时允许自然语言调整后重新验证/执行
11. 复杂候选若只覆盖部分能力，系统展示 covered/missing areas；用户要求继续时进入多一级 auto-compose fallback
12. 保存后用户可用自然语言创建 daily 08:00 等触发任务，并经 P2-7 confirmation 后执行或记录诚实失败
13. P2-9 保证 provider/mock、澄清、trigger result 和复杂失败恢复不假成功
14. P2-10 保证远程一级 skill 安装、依赖确认和执行验证可真实进入主链
15. P2-11 保证主交互、参数抽取、工具参数生成和 skill input mapping 以 LLM-agent 为主路径，规则只保留为安全护栏、schema 校验、降级和审计
16. P2-12 保证上游一级 skill 输出可作为下游一级 skill 输入
17. P2-13 补正式 renderer skill
18. P2 final acceptance 用 clean-env、真实 LLM/provider/remote、数据流、renderer、保存和触发执行统一验收 P2，不新增 P2 功能主题

## 能力矩阵

| 交互阶段 | 能力 | 优先级 | 说明 | 当前状态 | 主要缺口 |
| --- | --- | --- | --- | --- | --- |
| P1 Mainline | 创建 run、查看 plan、approve、执行、查 checkpoint、recover | `P1-Core Platform` | P1 已完成主链 | `已完成` | 不再作为 post-P1 首要缺口 |
| P2-1 | 通用 Skill Creation Framework + 最小创建样例 | `P2-Platform Expansion` | 先有统一 skill 生产底座，且能用一个最小样例证明它可用 | `已完成` | 后续作为 P2-2 fallback 复用 |
| P2-2 | 一级 skill 检索与获取 | `P2-Platform Expansion` | 本地一级 skill 检索 -> 远程一级 skill 检索/安装 -> 创建 fallback | `已完成` | 已作为 P2-3 assembly 输入复用 |
| P2-2 | 一级 skill 获取解释 | `P2-Platform Expansion` | 用户能看到为什么命中、为什么没命中、为什么下载或创建 | `已完成` | 二级 retrieval explanation 留给 P2-6A |
| P2-3 | 二级 skill 最小组装 / 执行 | `P2-Platform Expansion` | 让二级 skill 先成为真正可运行对象，而不是运行记录；支持显式三来源 refs 顺序执行 | `已完成` | 自动创建留给 P2-5 |
| P2-4 | 保存为二级 skill / 个人空间管理 | `P2-Platform Expansion` | 只有当 skill 已明确可复用时才保存，并可 list/detail/update/disable/delete/execute | `已完成` | 完整历史视图和依赖展示留给后续 |
| P2-5 | 二级 skill 自动编排创建保存 | `P2-Core Automation` | 用户只给自然语言需求，系统自动拆解、选择/获取一级 skill、生成二级 skill、验证并保存 | `已完成` | 后续不在此切片扩展触发、本地二级检索、memory 或 Market |
| P2-6A | 自然语言主交互路由 + 本地二级 skill 检索 + 未命中回退 P2-5 | `P2-Core Interaction` | 用户只描述需求；系统判断是否需要 skill，先查本地二级 skill，未命中跳过 Market 并回退 P2-5 | `已完成` | 已形成 main interaction router、metadata search、候选解释和 pending confirmation gate；参数补全/确认执行已由 P2-6B 补齐 |
| P2-6B | LLM/检索辅助分类 + 参数补全、确认、执行体验 | `P2-Core Interaction` | 用户通过自然语言/少量确认动作完成分类、候选确认、补参数、确认执行、修改或取消 | `已完成` | 执行后保存和不满意调整已由 P2-6C 补齐 |
| P2-6C | 执行后保存 / 不满意后调整二级 skill | `P2-Core Interaction` | 执行后询问保存；用户不满意时可调整二级 skill 并重新验证 | `已完成` | 复杂版本管理、diff UI、自动学习不在本切片 |
| P2-6D | 自然语言参数抽取 / Dialog Intent / 真实 Provider / 结果渲染收尾 | `P2-Core Interaction` | 用户不需要 `query:`，确认语不污染参数；候选和结果标注真实 provider、mock 风险和可读摘要 | `已完成` | Closeout 当时遗留的 LLM-agent dialog/tool policy 已由 P2-11 完成；正式 first-level renderer skill 仍在 P2-13，Market/provider governance 仍属 P4 |
| P2-7 | 二级 skill 触发执行 | `P2-Core Automation` | 用户可让已保存二级 skill 定时触发执行 | `已完成` | 已提供 trigger contract、运行结果记录、启停删除控制、API/runtime tool 和最小 chat 确认接入；复杂条件引擎和推荐后置 |
| P2-8 | 复杂多一级 skill 主链路 closeout | `P2-Core Interaction` | 用户只描述真实复杂需求，系统判断覆盖缺口、进入多一级显式 sequential 编排、本地优先补能力、远程确认后恢复、执行后保存并保持触发回归 | `已完成` | 已补 coverage metadata、候选拒绝 continuation、`max_first_level_skills >= 2`、本地生活/旅行能力匹配、远程确认 continuation、语义 usability gate、provider/mock 归因和城市参数化；P2-8 后验证暴露的可靠性/远程安装/数据流问题继续留在 P2 |
| P2-9 | 主链路可靠性收尾 | `P2-Core Interaction` | 用户不需要识别系统内部失败；模糊需求能澄清，真实 provider 失败能诚实返回，trigger 不把下游错误包装成成功 | `已完成` | 已修复 mock/provider 策略、clarification continuation、trigger result propagation、参数继承和非旅游复杂失败恢复 |
| P2-10 | 远程 skill 安装与依赖执行收尾 | `P2-Core Interaction` | 远程找到的一级 skill 经用户确认后能真实安装、确认依赖、验证执行，并接回主链路 | `已完成` | `024` 已收口安装 identity mismatch、依赖确认/安装/恢复、执行验证和失败诚实；真实 provider governance 仍属 P4 |
| P2-11 | LLM-agent Dialog + Tool Argument Policy | `P2-Core Interaction` | 用户意图、确认/拒绝/修改、参数抽取、工具参数生成、skill input mapping 和 provider config mapping 都以 LLM-agent 为主路径 | `已完成` | `025` 已收敛统一 policy/evidence/safety-block 路径，规则保留为安全护栏、schema 校验、降级 fallback 和审计 |
| P2-12 | 二级 skill 数据流联动执行 | `P2-Core Automation` | 多个一级 skill 不只是并列执行，而是上游输出可作为下游输入 | `待实现` | 缺 step output binding、intermediate artifact、mapping validation 和失败策略 |
| P2-13 | 正式 first-level renderer skill | `P2-Core Interaction` | 结果渲染成为正式一级 skill，可被二级 skill 显式引用并记录 artifact/audit | `待实现` | 当前 renderer 仍是 orchestration helper |
| P2 Final Acceptance | P2 全链路最终验收 | `P2-Closeout` | 用 clean-env 和真实场景确认 P2-1 到 P2-13 可以组合工作 | `待实现` | 只做验收、文档同步和 blocker 修复，不新增功能主题 |
| P3 | Memory Baseline / Routing | `P3-Intelligence` | 对话内摘要、全局跨对话历史、记忆抽取/检索/注入和路由 | `未开始` | 依赖 P2 本地对象稳定，不作为 P2-6A 检索前置 |
| P3 | Recommendation / Learning | `P3-Intelligence` | 推荐、反馈、排序调整、质量趋势 | `未开始` | 缺评估、治理和用户可控边界 |
| P4 | Identity / Market | `P4-Distribution` | 登录、权限、发布、安装、治理、远程分发 | `未开始` | 没有 identity/permission 前不进入 Market 主线 |

## 当前优先级判断

1. `P2-1` 已把 skill 生产底座和最小创建样例立住。
2. `P2-2` 已把一级 skill 的本地检索、远程检索/安装、创建 fallback 串成正式闭环。
3. `P2-3` 已让二级 skill 先成为最小可运行对象，并可执行调用方显式提供的三来源一级 skill refs。
4. `P2-4A` 已完成 skill lifecycle 边界调整，`P2-4` 已完成保存、个人空间与最小复用。
5. `P2-5` 已完成二级 skill 自动编排创建保存，补齐从自然语言需求到可复用二级 skill 资产的最小闭环。
6. `P2-6A` 已把自然语言主交互路由放到用户任务入口：先判断是否需要 skill，再检索本地二级 skill，命中形成确认 gate，未命中回退 P2-5；本地检索先查二级 skill 自身 metadata，不依赖 memory。
7. `P2-6B` 已补 LLM/检索辅助分类、参数确认执行和 first-level acquisition 接线。
8. `P2-6C` 已补执行后保存/调整闭环。
9. `P2-6D` 已补自然语言参数抽取、状态化 dialog intent、真实 provider/mock policy、候选展示和结果渲染收尾。
10. `P2-7` 已完成二级 skill 触发执行，让已保存对象可以按最小时间触发运行。
11. `P2-8` 已完成复杂多一级 skill 主链路 closeout，确保真实复杂任务不会被单一能力候选伪装成功，并能进入确认安全的多能力 fallback。
12. `P2-9` 已修复主链路可靠性，避免 P2 已完成路径在真实验证中假成功或丢 pending。
13. `P2-10` 收口远程 skill 安装和依赖执行，使远程获取能真实进入主链。
14. `P2-11` 已收口 LLM-agent dialog 与 tool argument policy，让规则不再承担需求理解和参数覆盖。
15. `P2-12` 收口二级 skill step 间数据流联动。
16. `P2-13` 补正式 first-level renderer skill。
17. P2 final acceptance 做全链路验收和文档收口。
18. `P3` 才进入 memory、recommendation、learning 和更广恢复。
19. `P4` 最后进入 identity 和 Market。
