# Business Logic Module

## 目标

负责把接入的原始结构化数据处理成用户可用的结果对象。

该模块对应团队中的“业务逻辑模块”负责人，重点是标准化、聚合、筛选、结果构建，而不是抓数据。

## 负责范围

- 数据清洗
- 去重和标准化
- 聚合和分组
- 排序、筛选、结果构建
- 从 `DataResult` 到 `NormalizedResult / FinalResult` 的转换

## 不负责

- 不负责平台抓取和 connector
- 不负责 API 服务启动
- 不负责 trace 存储
- 不负责前端页面

## 输入 / 输出

### 输入

- `list[DataResult]`
- 请求上下文
- 编排模块传入的处理阶段输入

### 输出

- `NormalizedResult`
- `FinalResult`

公共契约见：

- [data_result.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/contracts/data_result.md)
- [normalized_result.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/contracts/normalized_result.md)
- [final_result.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/contracts/final_result.md)

## 当前目录说明

- `tools/`
  当前最小可用的数据归一化实现
- 后续可继续补：
  - `models/`
  - `aggregate/`
  - `ranking/`
  - `result_builder/`
  - `tests/`

## 当前实现状态

当前这个模块已经有最小可用实现，支持把接入结果归一化并生成 workflow 可消费的结果结构。

它还不是完整业务引擎，但已经承担：

- workflow 末端的归一化步骤
- 聚合后的摘要构建

## 迁移规则

如果成员之前的代码在旧结构里，按下面规则迁：

- 旧 `backend/app/tool/data_processing_tool.py`
  迁到 `modules/business_logic/tools/normalize.py`
- 旧写在 workflow/agent 里的规则代码
  优先抽离到本模块

一条简单判断规则：

- 如果代码的作用是“让数据更有业务意义”
  放本模块
- 如果代码的作用是“让任务流程继续跑”
  放 `modules/orchestration`

## 开发约定

- 不直接依赖 `integrations/` 或 `legacy/`
- 不直接请求外部平台
- 不把业务规则硬编码在 API 层和 workflow runner 层
- 输出结构要稳定，避免前端依赖临时字段

## 自测方式

推荐至少执行：

```bash
.venv/bin/python -m pytest tests/service/test_workflow_runner.py
```

如果补了本模块自有测试，再补对应 `tests/business_logic/*`
