# 测试需求入口

本目录用于管理功能需求对应的测试任务、验收范围和后续端到端验证计划。

## 当前入口

- [测试任务清单](./task_list.md)

## 与其他目录的关系

- 前端可运行体验和交互验收来自 [frontend](../frontend/README.md)。
- 后端服务、API、状态机和存储验收来自 [backend](../backend/README.md)。
- 测试 fixture 和断言对象应对齐 [shared_contracts](../shared_contracts/README.md)。
- 端到端业务目标和能力缺口参考 [roadmap](../roadmap/README.md)。

## 当前边界

本轮只迁移测试任务入口，不展开完整测试分层文档。后续可继续拆分 unit/service、integration、e2e flows 和回归验收标准。
