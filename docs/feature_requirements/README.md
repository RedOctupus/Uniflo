# 功能需求文档入口

本目录用于管理 Uniflo 的功能需求、开发任务入口、跨模块契约、测试要求、治理规则和路线图输入。

第一轮目录重构后，本文档不再以 `implementation_plan/phase_*` 作为主导航。日常开发应优先从前端、后端、共享契约和测试四条并行工作流进入。

## 当前开发入口

- [前端需求与任务](./frontend/README.md)
- [后端需求与任务](./backend/README.md)
- [共享契约需求与任务](./shared_contracts/README.md)
- [测试需求与任务](./testing/README.md)

## 支撑文档

- [路线图与能力地图](./roadmap/README.md)：保存 capability map、跨模块需求索引和后续路线图输入。
- [治理要求](./governance/README.md)：保存文档治理、依赖治理、市场治理等规则入口。
- [历史归档](./archive/README.md)：保存旧的 phase-based 实施计划，作为 legacy reference。

## 使用原则

- 前后端并行开发时，分别以 `frontend/task_list.md` 和 `backend/task_list.md` 为主入口。
- 共享 schema、API 契约和跨端对象以 `shared_contracts/task_list.md` 为主入口。
- 验收、回归和端到端覆盖以 `testing/task_list.md` 为主入口。
- roadmap 下的 matrix 文档用于理解能力目标、缺口和优先级，不再作为主任务入口。
- archive 下的 implementation plan 是历史参考，不再作为当前主开发结构。

当前三层优先级的事实边界应理解为：

- `P1` 已完成并已在 `docs/architecture/p1_closeout_and_acceptance.md` 中正式收口。
- `P2` 已完成基础 skill 供给、二级 skill 最小组装/执行、个人空间最小资产化、二级 skill 自动编排创建保存、自然语言主交互路由、本地二级 skill 检索复用、未命中回退 P2-5，P2-6B 的 LLM/检索辅助分类、候选确认、参数补全、参数确认和执行闭环，P2-6C 的执行后保存/调整闭环，P2-6D 的自然语言参数抽取、状态化 dialog intent、真实 provider/mock policy、候选展示和结果渲染收尾，P2-7 的已保存二级 skill 最小定时触发执行闭环，P2-8 的复杂多一级 skill 主链路 closeout，P2-9 的主链路可靠性收尾，P2-10 的远程 skill 安装与依赖执行收尾，以及 P2-11 的 LLM-agent dialog 与 tool argument policy。进入 P3 前，P2 仍需按顺序完成：`P2-12` 二级 skill 数据流联动执行、`P2-13` 正式 first-level renderer skill，然后进行 P2 final acceptance / closeout。
- `P3` 再处理 memory baseline、memory routing、recommendation、learning 和更广 checkpoint/recovery lifecycle。
- `P4` 最后处理用户登录、身份、权限、Market 发布/安装/治理和远程分发。
