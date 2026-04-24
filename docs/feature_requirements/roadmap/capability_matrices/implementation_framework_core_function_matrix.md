# 实现框架核心功能矩阵

本矩阵用于从实现框架角度说明当前三层优先级、能力域现状与缺口。

## 当前解释边界

- `P1` 已完成并已正式收口，不应再把 skill 平台化对象体系误读为 `P1` 未完成项。
- `P2` 的正确顺序是：
  1. `P2-1`：通用 Skill Creation Framework + 最小创建样例
  2. `P2-2`：一级 Skill 检索与获取闭环
  3. `P2-3`：二级 Skill 最小组装 / 执行闭环
  4. `P2-4`：最小资产化 / 个人空间
  5. `P2-5`：Market / Scheduler 最小扩展
  6. `P2-6`：完整二级 Skill 检索与获取闭环
- `P3` 才进入二级 skill 自动编排、更广恢复策略、memory / feedback / recommendation / learning。

## 能力矩阵

| 层级 | 子域 | 能力 | 优先级 | 目标 | 当前状态 | 当前事实 | 主要缺口 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Run Mainline | Run Kernel | Run 主链、plan、approve/execute、checkpoint/recover | `P1-Core Platform` | 让系统围绕 run 主对象稳定运行 | `已完成` | `001`-`007` 已正式收口 P1 主链 | post-P1 不再以这里为主战场 |
| Routing Baseline | Selector / Router | 单 skill 自动选择、绑定、capability-driven routing baseline | `P1-Core Platform` | 让 run 主链可安全命中单一 executable skill | `已完成` | `004`/`005` 已完成并真实验证 | 更深 fairness / migration 属于 follow-up |
| Skill Creation Framework | Creation Infra | skill schema、manifest、目录生成、注册、最小校验、最小执行验证、最小创建样例 | `P2-Platform Expansion` | 为一级/二级 skill 生产提供统一底座 | `已完成` | `008` 已提供 controlled creation framework 和最小样例 | 后续只作为 P2-2 fallback 复用 |
| First-level Skill Supply | Local Retrieval | 本地一级 skill 检索 | `P2-Platform Expansion` | 优先复用本地已有一级 skill | `已完成` | `009` 已提供 local-first acquisition service 和 `local_hit/local_miss` explanation | 完整二级检索仍属 P2-6 |
| First-level Skill Supply | Remote Retrieval And Install | 远程一级 skill 检索与安装 | `P2-Platform Expansion` | 本地未命中时补齐远程已有能力 | `已完成` | `009` 已接入 remote search/install、local eligibility verification 和 deterministic fake remote 验证 | Live remote 仍依赖环境凭据 |
| First-level Skill Supply | Local First-level Skill Creation | 远程也没有时创建一级 skill | `P2-Platform Expansion` | 把“找不到能力”转成“补齐能力” | `已完成` | `009` 已复用 `008` creation framework 作为 controlled fallback | 不扩展为开放式自动生成 |
| First-level Skill Supply | Retrieval / Acquisition Explanation | 命中 / 未命中 / 下载 / 创建原因解释 | `P2-Platform Expansion` | 让 retrieval/acquisition 成为正式产品能力 | `已完成` | `009` 已新增 structured explanation contract | 完整二级 retrieval explanation 留给 P2-6 |
| Second-level Skill | Minimum Assembly | 基于显式一级 skill refs 组装二级 skill | `P2-Platform Expansion` | 让二级 skill 成为真正可执行对象 | `已完成` | `010` 已提供正式二级 skill definition、单 ref 兼容、显式三 ref 顺序组装和本地持久化 | 完整检索留到 P2-6 |
| Second-level Skill | Minimum Execution Contract | 二级 skill 的最小执行契约与 source run / artifact / audit 关联 | `P2-Platform Expansion` | 让二级 skill 可引用、可运行、可解释 | `已完成` | `010` 已提供执行入口、artifact refs 与 audit relation refs，并按声明顺序调用显式 refs | 自动 pipeline 留到 P3 |
| Second-level Skill | Retrieval And Acquisition | 先命中二级 skill，不命中再回退一级 skill 获取链路 | `P2-Platform Expansion` | 把用户主交互前置到“先找可直接完成需求的二级 skill” | `未开始` | 完整链路需本地资产池和 Market 能力支撑 | 缺 retrieval contract、fallback choreography 与前端消费面 |
| Asset Lifecycle | Personal Space Minimum | 保存、列表、详情、最小复用 | `P2-Platform Expansion` | 只保存已有明确复用语义的 skill 对象 | `部分完成` | 已有资产原型与部分接口 | 应建立在二级 skill 最小组装/执行闭环之后 |
| Platform Expansion | Market Minimum | 浏览、安装、发布、基础治理 | `P2-Platform Expansion` | 最小平台分发能力 | `部分完成` | market 原型与部分 API 已存在 | 缺可信信息、搜索排序、治理收口 |
| Platform Expansion | Scheduler Minimum | 最小调度、历史、控制、恢复基础 | `P2-Platform Expansion` | 最小任务调度扩展 | `部分完成` | scheduler 骨架已存在 | 缺稳定恢复策略与产品闭环 |
| Orchestration | Second-level Automatic Orchestration | 自动拆任务、自动选多个 skill、自动排依赖 | `P3-Long-term Evolution` | 进入真正的二级 skill 自动编排 | `未开始` | 当前只有单 skill 路由和未来 assembly 方向 | 缺 graph / orchestration runtime |
| Intelligence | Memory / Feedback / Recommendation | 记忆、反馈、推荐、学习 | `P3-Long-term Evolution` | 长期智能化与经验积累 | `未开始` | 当前仅有文档目标 | 缺对象、服务、治理、评估 |

## 当前优先级判断

1. `P2-1` 的通用 creation framework 和最小创建样例已经由 `008` 完成。
2. `P2-2` 的一级 skill 检索与获取闭环已经由 `009` 完成。
3. `P2-3` 的二级 skill 最小组装 / 执行闭环已经由 `010` 完成，让二级 skill 先成为真正对象；三来源验证使用显式 refs，不做自动选择或拆任务。
4. 下一步补 `P2-4` 的资产化与个人空间，因为二级 skill 已有明确复用语义。
5. 再补 `P2-5` 的 Market / Scheduler 最小扩展。
6. 最后做 `P2-6` 的完整二级 skill 检索与获取闭环，避免只做本地一半检索。
7. `P3` 最后进入二级 skill 自动编排、长期恢复、memory、recommendation、learning。
