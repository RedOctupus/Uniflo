# 用户交互核心功能矩阵

本矩阵从用户交互顺序解释当前三层优先级。

## 当前解释边界

- `P1` 已完成，用户已可走通：
  `create -> plan -> auto skill select/bind -> approve -> execute -> checkpoint query -> recover`
- `P2` 的核心不是先做资产化，也不是先做自动编排，而是先建立一条完整的 skill 复用链：
  - 先有 creation framework
  - 再完成一级 skill 检索与获取
  - 再让二级 skill 可组装、可执行
  - 再保存和管理，形成本地资产池
  - 再补 Market / Scheduler 最小扩展
  - 最后把完整二级 skill 检索补到用户交互最前面
- `P3` 才做真正的二级 skill 自动编排与长期智能化。

## 用户主交互顺序

`P2-6` 完成后期望形成的 post-P1 用户交互链是：

1. 用户提出需求
2. 先检索有没有能直接完成需求的二级 skill
3. 若无二级 skill，再检索本地已有一级 skill
4. 本地没有，再检索远程一级 skill
5. 远程也没有，再创建一级 skill
6. 基于一级 skill 组装二级 skill 完成任务
7. 执行完成后，询问是否保存为二级 skill

## 能力矩阵

| 交互阶段 | 能力 | 优先级 | 说明 | 当前状态 | 主要缺口 |
| --- | --- | --- | --- | --- | --- |
| P1 Mainline | 创建 run、查看 plan、approve、执行、查 checkpoint、recover | `P1-Core Platform` | P1 已完成主链 | `已完成` | 不再作为 post-P1 首要缺口 |
| P2-1 | 通用 Skill Creation Framework + 最小创建样例 | `P2-Platform Expansion` | 先有统一 skill 生产底座，且能用一个最小样例证明它可用 | `已完成` | 后续作为 P2-2 fallback 复用 |
| P2-2 | 一级 skill 检索与获取 | `P2-Platform Expansion` | 本地一级 skill 检索 -> 远程一级 skill 检索/安装 -> 创建 fallback | `已完成` | 已作为 P2-3 assembly 输入复用 |
| P2-2 | 一级 skill 获取解释 | `P2-Platform Expansion` | 用户能看到为什么命中、为什么没命中、为什么下载或创建 | `已完成` | 完整二级 retrieval explanation 留给 P2-6 |
| P2-3 | 二级 skill 最小组装 / 执行 | `P2-Platform Expansion` | 让二级 skill 先成为真正可运行对象，而不是运行记录；支持显式三来源 refs 顺序执行 | `已完成` | 完整检索留到资产池和 Market 基础之后；不做自动选择、拆任务或依赖图 |
| P2-4 | 保存为二级 skill / 个人空间管理 | `P2-Platform Expansion` | 只有当 skill 已明确可复用时才保存 | `部分完成` | 当前保存能力仍需建立在正式二级 skill 对象之上 |
| P2-5 | Market / Scheduler | `P2-Platform Expansion` | 后段平台扩展 | `部分完成` | 缺完整治理与产品闭环 |
| P2-6 | 完整二级 skill 检索与获取 | `P2-Platform Expansion` | 用户主交互最前面先检索二级 skill，未命中时回退一级 skill 供给链 | `未开始` | 必须基于本地资产池和 Market 能力做完整链路，不能只做本地一半 |
| P3 | 二级 skill 自动编排 | `P3-Long-term Evolution` | 自动拆任务、自动选多个 skill、自动排依赖 | `未开始` | 依赖 P2 skill 对象稳定 |
| P3 | Memory / Feedback / Recommendation / Learning | `P3-Long-term Evolution` | 长期智能化闭环 | `未开始` | 依赖对象、治理与评估体系 |

## 当前优先级判断

1. `P2-1` 已把 skill 生产底座和最小创建样例立住。
2. `P2-2` 已把一级 skill 的本地检索、远程检索/安装、创建 fallback 串成正式闭环。
3. `P2-3` 已让二级 skill 先成为最小可运行对象，并可执行调用方显式提供的三来源一级 skill refs。
4. 下一步 `P2-4` 再做保存、个人空间与最小复用。
5. `P2-5` 推进 Market / Scheduler 最小扩展。
6. `P2-6` 最后把完整“先找二级 skill，再回退一级 skill”链路放到用户主交互最前面。
7. `P3` 才进入自动编排与长期智能化。
