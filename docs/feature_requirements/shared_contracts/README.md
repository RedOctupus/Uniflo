# 共享契约入口

本目录用于管理前后端共享的数据契约、schema、状态机、事件结构和跨模块对象边界。

## 当前入口

- [共享契约任务清单](./task_list.md)

## 与其他目录的关系

- 前端开发应以本目录定义的对象作为 UI 消费边界。
- 后端开发应以本目录定义的对象作为 API、store 和事件输出边界。
- 测试应使用本目录对象作为断言和 fixture 的基础。
- 跨模块需求索引在 [roadmap/core_function_requirements.md](../roadmap/core_function_requirements.md)。

## 当前边界

本轮只迁移共享契约任务入口，不展开完整 schema 文档。后续可按 run/plan/event、skill lifecycle、personal space、main interaction routing、local second-level retrieval、user confirmation、trigger execution、memory/feedback、audit/artifact/relation 等分组继续拆分；identity/market contracts 后置到 P4。
