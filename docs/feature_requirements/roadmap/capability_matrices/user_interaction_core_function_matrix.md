# 用户交互核心功能矩阵

本矩阵从用户交互顺序解释当前三层优先级。

## 当前解释边界

- `P1` 已完成，用户已可走通：
  `create -> plan -> auto skill select/bind -> approve -> execute -> checkpoint query -> recover`
- `P2` 已完成从 skill 供给到个人空间的基础链路，后续核心是完善 Uniflo 的二级 skill 主交互：
  - 先有 creation framework
  - 再完成一级 skill 检索与获取
  - 再让二级 skill 可组装、可执行
  - 再保存和管理，形成本地资产池
  - 再自动编排创建保存二级 skill
  - 再让二级 skill 支持定时或条件触发执行
  - 再把本地二级 skill 检索补到用户交互最前面
- `P3` 才做 memory、recommendation、learning 和更广恢复。
- `P4` 才做用户登录、身份、权限和 Market。

## 用户主交互顺序

`P2-7` 完成后期望形成的 post-P1 用户交互链是：

1. 用户提出需求
2. 先检索本地有没有能直接完成需求的二级 skill 或个人空间资产
3. 命中时执行已有二级 skill
4. 未命中时自动拆解需求并选择/获取所需一级 skill
5. 基于一级 skill 自动创建二级 skill definition
6. 真实执行验证通过后保存或询问保存
7. 用户可以为保存的二级 skill 配置定时或条件触发

## 能力矩阵

| 交互阶段 | 能力 | 优先级 | 说明 | 当前状态 | 主要缺口 |
| --- | --- | --- | --- | --- | --- |
| P1 Mainline | 创建 run、查看 plan、approve、执行、查 checkpoint、recover | `P1-Core Platform` | P1 已完成主链 | `已完成` | 不再作为 post-P1 首要缺口 |
| P2-1 | 通用 Skill Creation Framework + 最小创建样例 | `P2-Platform Expansion` | 先有统一 skill 生产底座，且能用一个最小样例证明它可用 | `已完成` | 后续作为 P2-2 fallback 复用 |
| P2-2 | 一级 skill 检索与获取 | `P2-Platform Expansion` | 本地一级 skill 检索 -> 远程一级 skill 检索/安装 -> 创建 fallback | `已完成` | 已作为 P2-3 assembly 输入复用 |
| P2-2 | 一级 skill 获取解释 | `P2-Platform Expansion` | 用户能看到为什么命中、为什么没命中、为什么下载或创建 | `已完成` | 二级 retrieval explanation 留给 P2-7 |
| P2-3 | 二级 skill 最小组装 / 执行 | `P2-Platform Expansion` | 让二级 skill 先成为真正可运行对象，而不是运行记录；支持显式三来源 refs 顺序执行 | `已完成` | 自动创建留给 P2-5 |
| P2-4 | 保存为二级 skill / 个人空间管理 | `P2-Platform Expansion` | 只有当 skill 已明确可复用时才保存，并可 list/detail/update/disable/delete/execute | `已完成` | 完整历史视图和依赖展示留给后续 |
| P2-5 | 二级 skill 自动编排创建保存 | `P2-Core Automation` | 用户只给自然语言需求，系统自动拆解、选择/获取一级 skill、生成二级 skill、验证并保存 | `未开始` | 缺真实 LLM 驱动的 composition、contract、保存决策和真实场景验收 |
| P2-6 | 二级 skill 触发执行 | `P2-Core Automation` | 用户可让已保存二级 skill 定时或按最小条件触发执行 | `未开始` | 缺 trigger contract、运行历史、启停删除控制 |
| P2-7 | 本地二级 skill 检索与复用 | `P2-Core Automation` | 用户主交互最前面先检索本地二级 skill/个人空间资产，未命中再自动创建 | `未开始` | 缺 metadata index、匹配解释和 miss-to-create choreography |
| P3 | Memory Baseline / Routing | `P3-Intelligence` | 对话内摘要、全局跨对话历史、记忆抽取/检索/注入和路由 | `未开始` | 依赖 P2 本地对象稳定，不作为 P2-7 检索前置 |
| P3 | Recommendation / Learning | `P3-Intelligence` | 推荐、反馈、排序调整、质量趋势 | `未开始` | 缺评估、治理和用户可控边界 |
| P4 | Identity / Market | `P4-Distribution` | 登录、权限、发布、安装、治理、远程分发 | `未开始` | 没有 identity/permission 前不进入 Market 主线 |

## 当前优先级判断

1. `P2-1` 已把 skill 生产底座和最小创建样例立住。
2. `P2-2` 已把一级 skill 的本地检索、远程检索/安装、创建 fallback 串成正式闭环。
3. `P2-3` 已让二级 skill 先成为最小可运行对象，并可执行调用方显式提供的三来源一级 skill refs。
4. `P2-4A` 已完成 skill lifecycle 边界调整，`P2-4` 已完成保存、个人空间与最小复用。
5. 下一步 `P2-5` 做二级 skill 自动编排创建保存，这是核心能力缺口。
6. `P2-6` 做二级 skill 触发执行，让已保存对象可以按时间或条件运行。
7. `P2-7` 把本地二级 skill 检索放到用户主交互最前面；本地检索先查二级 skill 自身 metadata，不依赖 memory。
8. `P3` 才进入 memory、recommendation、learning 和更广恢复。
9. `P4` 最后进入 identity 和 Market。
