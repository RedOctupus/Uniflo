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

## 本模块关注的大功能

相关文档：

- [模块分工](../../docs/architecture/module_ownership.md)
- [详细功能拆解](../../docs/architecture/feature_breakdown_by_module.md)
- [对外接口清单](../../docs/architecture/module_public_interfaces.md)

### 主责大功能

- 业务结果生成

### 配合大功能

- 跨平台信息采集与整理
- 自动工作流编排
- 真实场景验收

### 本模块重点功能点

- 结果标准化、聚合与构建
  - 负责把多源结果整理成业务可用结果。
- 原始输入保障配合
  - 假设输入是合法 `DataResult`，但需要兼容缺字段和弱结构化情况。
- 结果模板输出
  - 负责输出适合前端展示的 `NormalizedResult / FinalResult`。

### 本模块常见工作项

- 增加新的中间结果结构
  - 例如场景专用的标准化结果对象。
- 增加去重和聚合规则
  - 例如酒店、商品、地点的实体合并逻辑。
- 增加排序和筛选规则
  - 例如价格优先、距离优先、评分优先。
- 增加推荐理由和风险提示
  - 让结果不仅有结论，还有解释。
- 为新场景提供结果模板
  - 例如天气建议、出差方案、比价结果等。

## 对外接口

详细说明见：

- [模块对外接口总览](../../docs/architecture/module_public_interfaces.md)
- [本模块接口清单文件](./public_api.py)

接口逐条说明优先参考总文档中的 `modules/business_logic` 小节；这里保留摘要，方便负责人快速查看。

### 本模块推荐被其他模块使用的入口

- `modules.business_logic.tools.normalize`
  - 当前最接近公开入口的位置。
- `shared.schemas.normalized_result`
  - 当前统一中间结果契约。
- `shared.schemas.final_result`
  - 当前最终结果契约。

### 典型输入 / 输出对象

- 输入
  - `list[DataResult]`
  - 请求上下文
- 输出
  - `NormalizedResult`
  - `FinalResult`

### 当前推荐使用的公开能力

- `DataNormalizeTool`
  - 用于把多个 `DataResult` 归一化成业务中间结果。
- `NormalizedResult`
  - 用于模块间传递业务处理中间结果。
- `FinalResult`
  - 用于对外传递最终业务结果。

### 不要直接依赖的内部实现

- 去重、聚合、排序规则的内部函数
  - 这些规则会持续变化，不建议跨模块直接引用。
- 场景化结果拼装细节
  - 应通过统一结果对象对外，而不是依赖内部拼装逻辑。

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
