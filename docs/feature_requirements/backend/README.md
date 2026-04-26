# 后端需求入口

本目录用于承接后端侧的功能需求和改造任务，目标是让运行内核、API、业务逻辑、skill lifecycle、个人空间、自然语言主交互路由、触发执行、记忆和审计等模块可以并行拆分推进。

## 当前入口

- [后端任务清单](./task_list.md)

## 与其他目录的关系

- 后端对象和 API 输出应优先对齐 [共享契约](../shared_contracts/README.md)。
- 前端消费方式在 [frontend](../frontend/README.md) 中继续拆分。
- 测试覆盖和验收入口在 [testing](../testing/README.md)。
- 能力目标和缺口来源参考 [roadmap](../roadmap/README.md)。

## 当前边界

本轮只迁移后端任务入口，不展开完整模块文档。后续可按 run kernel、chat/run API、planning、skill lifecycle、personal space、main interaction routing、local second-level retrieval、trigger execution、memory、audit 等模块继续拆分；Market 相关模块后置到 P4。
