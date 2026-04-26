# 路线图与能力地图

本目录保存功能需求的路线图输入、能力地图和跨模块需求索引。

## 当前入口

- [用户交互核心功能矩阵](./capability_matrices/user_interaction_core_function_matrix.md)
- [实现框架核心功能矩阵](./capability_matrices/implementation_framework_core_function_matrix.md)
- [跨模块核心功能需求索引](./core_function_requirements.md)
- [P1 Closeout And Acceptance](../../architecture/p1_closeout_and_acceptance.md)
- [P2-8 Complex Mainline Closeout](../../architecture/p2_8_complex_mainline_closeout.md)
- [P2-9 Mainline Reliability Closeout](../../architecture/p2_9_mainline_reliability_closeout.md)

## 文档角色

- capability matrix 用于说明产品目标、能力域、完成情况和主要缺口。
- `core_function_requirements.md` 用于连接能力需求和具体开发位置，但不再是唯一开发入口。
- `P1 Closeout And Acceptance` 用于说明 `001`-`006` 的已交付主链、P1 当前保证和已接受的 residual follow-up。
- 实际开发入口分别在 [frontend](../frontend/README.md)、[backend](../backend/README.md)、[shared_contracts](../shared_contracts/README.md) 和 [testing](../testing/README.md)。

## 当前解释边界

本目录中的优先级应按当前事实解释为：

- `P1`：run-owned 主链已完成并已收口。
- `P2`：已完成 skill creation、一级 skill 获取、二级 skill 最小组装/执行、skill lifecycle 边界调整、个人空间最小资产化、远程 skill usability hardening、二级 skill 自动编排创建保存、`P2-6A` 主交互路由、本地二级 skill 检索、未命中回退 P2-5、`P2-6B` LLM/检索辅助分类与确认、补参、参数确认、执行闭环，`P2-6C` 执行后保存/调整闭环，`P2-6D` 自然语言参数抽取、状态化 dialog intent、真实 provider/mock policy、候选展示和结果渲染收尾，`P2-7` 已保存二级 skill 最小定时触发执行闭环，`P2-8` 复杂多一级 skill 主链路 closeout，`P2-9` 主链路可靠性收尾，`P2-10` 远程 skill 安装与依赖执行收尾，以及 `P2-11` LLM-agent dialog 与 tool argument policy。下一阶段 P2 继续按 `P2-12` 二级数据流联动、`P2-13` 正式 first-level renderer skill、P2 final acceptance / closeout 顺序收口。
- `P3`：再进入 memory baseline、memory routing、recommendation、learning 和更广 checkpoint/recovery lifecycle。
- `P4`：最后进入用户登录、身份、权限、Market 发布/安装/治理和远程分发；没有身份与权限基础前不把 Market 放入 P2 主线。

## 历史参考

旧的 phase-based implementation plan 已归档到 [archive/implementation_plan_legacy](../archive/implementation_plan_legacy/README.md)。其中内容可作为 milestone 和模块拆分输入，但不再作为当前主结构。
