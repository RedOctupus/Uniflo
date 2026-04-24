# 路线图与能力地图

本目录保存功能需求的路线图输入、能力地图和跨模块需求索引。

## 当前入口

- [用户交互核心功能矩阵](./capability_matrices/user_interaction_core_function_matrix.md)
- [实现框架核心功能矩阵](./capability_matrices/implementation_framework_core_function_matrix.md)
- [跨模块核心功能需求索引](./core_function_requirements.md)
- [P1 Closeout And Acceptance](../../architecture/p1_closeout_and_acceptance.md)

## 文档角色

- capability matrix 用于说明产品目标、能力域、完成情况和主要缺口。
- `core_function_requirements.md` 用于连接能力需求和具体开发位置，但不再是唯一开发入口。
- `P1 Closeout And Acceptance` 用于说明 `001`-`006` 的已交付主链、P1 当前保证和已接受的 residual follow-up。
- 实际开发入口分别在 [frontend](../frontend/README.md)、[backend](../backend/README.md)、[shared_contracts](../shared_contracts/README.md) 和 [testing](../testing/README.md)。

## 当前解释边界

`007` 完成后，本目录中的优先级应按当前事实解释为：

- `P1`：run-owned 主链已完成并已收口。
- `P2`：先做通用 skill creation framework 与最小样例，再做一级 skill 检索与获取、二级 skill 最小组装/执行；完整二级 skill 检索必须等待本地资产池和 Market 能力具备后再做，因此后续顺序为最小资产化、Market / Scheduler 最小扩展、完整二级 skill 检索与获取闭环。
- `P3`：再进入二级 skill 自动编排、长期恢复策略、memory / feedback / recommendation / learning。

## 历史参考

旧的 phase-based implementation plan 已归档到 [archive/implementation_plan_legacy](../archive/implementation_plan_legacy/README.md)。其中内容可作为 milestone 和模块拆分输入，但不再作为当前主结构。
