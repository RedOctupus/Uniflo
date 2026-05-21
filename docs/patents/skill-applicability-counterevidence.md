# Skill/Application 适用性反证机制

## 摘要

Skill/Application 适用性反证机制是一种面向能力路由的负向约束机制。它不只记录某个 Skill 或 Application 适合什么任务，还记录它在什么条件下不适合使用。

当 Agent 为当前任务选择 Skill/Application 时，系统同时计算正向匹配证据和反向不适用证据。如果反证强于正向匹配，系统可以降低排序、禁止调用、要求模型解释原因，或转入更通用的工作流规划。失败的历史 run 还可以被总结为新的 `not_applicable_when` 条件，反向改进后续路由。

## 背景问题

Agent 平台通常依赖名称、描述、关键词、embedding 或示例来选择工具、Skill 或 workflow Application。这个过程容易出现“看起来相关就硬用”的问题：

- Skill 名称相似，但任务约束不同。
- Application 曾经适用于某类任务，但当前输入缺少必要材料。
- 用户请求包含否定条件，例如“不要生成报告，只提取原文”，但路由仍选中了报告生成 Skill。
- 一个 Skill 在常规场景可用，但在特定语言、文件类型、权限范围或输出格式下不适用。
- 历史失败没有沉淀成路由规则，下次遇到相同边界条件仍然重复失败。

正向描述通常只能说明“什么时候可以用”，不能有效表达“什么时候不要用”。随着 Uniflo 的 Skill 和 Application 增多，仅靠正向匹配会增加误调用、重试和用户纠正成本。

## 跨领域相似机制

该机制与以下已有机制存在相似性：

- Feature flag targeting/exclusion：通过排除条件避免功能在特定用户或环境启用。
- 搜索 negative boost：对包含特定负向特征的结果降权。
- 推荐系统负反馈：用户 dislike 后降低相似内容推荐。
- 规则引擎：通过条件规则决定动作是否可执行。
- 类型系统或接口契约：通过前置条件约束函数调用。

Uniflo 的差异化改进在于：反证条件服务于 Agent 能力路由，并且可以从失败 trace 自动沉淀。它不是单纯的搜索降权或用户反馈，而是把“失败边界”变成 Skill/Application 的可执行适用性契约。

## 核心机制

### 1. 扩展能力元数据

每个 Skill/Application 除了正向描述，还维护反向不适用条件。

示例：

```yaml
name: weekly-reading-brief
description: Turn reading notes and interview notes into a one-page Chinese action brief.
applicable_when:
  - user wants a synthesized brief
  - inputs include reading notes or interview notes
not_applicable_when:
  - user only wants verbatim extraction
  - user asks not to summarize
  - input material is missing or inaccessible
  - output language must be non-Chinese
required_inputs:
  - reading_notes
  - interview_notes
expected_outputs:
  - one_page_action_brief
```

`not_applicable_when` 不应只是自然语言注释，后续应逐步结构化为条件项，例如输入类型、输出形态、语言、权限、缺失材料、用户否定约束和历史失败原因。

### 2. 路由时同时计算正证和反证

系统对候选 Skill/Application 计算两个分数：

```text
positive_score = match(task, description, applicable_when, examples)
negative_score = match(task, not_applicable_when, missing_inputs, failure_patterns)
final_score = positive_score - counterevidence_weight * negative_score
```

如果 `negative_score` 超过阈值，即使正向匹配很高，也不能直接调用。

| 判断结果 | 条件 | 动作 |
| --- | --- | --- |
| allow | 正向匹配强，反证弱 | 正常推荐或调用 |
| downrank | 正向匹配中等，存在轻微反证 | 降低排序，优先考虑其他能力 |
| ask | 正向匹配和反证都强 | 向用户或模型要求澄清 |
| block | 反证强且命中硬性条件 | 禁止调用，记录原因 |

### 3. 反证解释

路由结果需要给出可读解释，避免变成黑盒排序。

示例：

```json
{
  "candidate": "weekly-reading-brief",
  "decision": "block",
  "positive_evidence": [
    "任务提到了阅读材料",
    "用户希望生成中文输出"
  ],
  "counterevidence": [
    "用户明确要求只提取原文，不要总结",
    "该 Application 的输出是行动简报"
  ],
  "next_action": "use file extraction workflow instead"
}
```

### 4. 从失败 trace 沉淀反证

当某个 Skill/Application 被调用后失败，系统可以从 trace 中提取失败原因，并生成候选反证条件。

失败 trace 可能包含：

- 用户中途纠正：“我不是要总结，我要原文。”
- 工具失败：缺少必要输入文件。
- 输出被拒：格式不符合任务要求。
- 权限失败：Application 需要访问当前任务未授权的目录。
- 验证失败：最终答案缺少必须字段。

候选反证可以先进入人工确认或低置信规则池。

示例：

```json
{
  "source_run_id": "run_123",
  "skill": "weekly-reading-brief",
  "proposed_not_applicable_when": "user asks for verbatim extraction only",
  "evidence": "user correction: 不要总结，只要原文引用",
  "confidence": 0.88,
  "status": "candidate"
}
```

### 5. 任务域与全局域分层

反证条件不一定都应全局生效。建议分为：

- Global：对所有用户和任务都成立，例如缺少必要输入。
- Workspace：只在当前项目或资料域成立，例如某个 Application 不适合某类内部模板。
- User：某个用户偏好不使用特定输出风格。
- Task-local：当前任务里用户临时排除某类能力。

这样可以避免一次失败导致全局误伤。

## Uniflo 中的落点

建议落点：

1. 扩展 Skill/Application asset metadata，支持 `applicable_when`、`not_applicable_when`、`required_inputs`、`expected_outputs`。
2. 在 `AssetService.search` 或后续能力路由层中加入反证评分。
3. 将路由决策写入 trace，包括正证、反证、最终决策和阈值。
4. 在 run 失败、用户纠正或 Application 被拒绝保存时，生成候选反证。
5. 前端或 CLI 提供确认入口，将候选反证提升为稳定规则。

## 与普通 negative boost 的区别

| 维度 | 普通 negative boost | Skill/Application 适用性反证 |
| --- | --- | --- |
| 作用对象 | 搜索结果或推荐内容 | Agent 能力、Skill、workflow Application |
| 负向来源 | 查询词、用户反馈、人工规则 | 用户约束、缺失输入、权限、失败 trace、验证失败 |
| 处理结果 | 降权为主 | 降权、阻止调用、要求澄清、改走规划 |
| 解释性 | 通常较弱 | 需要输出正证与反证理由 |
| 生命周期 | 排序策略 | 能力契约的一部分，可随历史失败演进 |

## 可量化指标

原型验证时建议记录：

- 错误 Skill/Application 调用率下降比例。
- 因误调用导致的重试次数下降比例。
- 反证命中率。
- 反证命中后的任务成功率。
- 失败 trace 转化为候选反证的数量。
- 候选反证被人工确认的比例。
- 误拦截率，即本应调用但被反证错误阻止的比例。
- 用户纠正“不是这个意思”的次数下降比例。

## 可作为权利要求的技术特征

可考虑围绕以下组合特征撰写：

1. 为 Agent Skill/Application 同时维护正向适用条件和反向不适用条件。
2. 在能力路由阶段同时计算正向匹配分数和反证分数。
3. 基于反证分数执行降权、阻止调用、要求澄清或转入工作流规划。
4. 将正向证据、反向证据和路由决策写入执行 trace。
5. 从失败 run、用户纠正、权限失败或输出验证失败中提取候选反证条件。
6. 将候选反证按全局、工作区、用户和任务域分层生效，避免全局误伤。

## 风险与边界

- 反证规则过强会误拦截本来可用的 Skill/Application。
- 反证规则过细会导致维护成本过高。
- 用户临时偏好不应直接升级为全局不适用条件。
- 自动生成反证必须保留证据和置信度，避免根据单次失败形成错误规则。
- 对高价值 Application，应允许用户显式覆盖反证阻止。

## 下一步原型

1. 先在 Application asset metadata 中支持人工填写 `not_applicable_when`。
2. 在资产搜索结果中返回 `counterevidence` 字段，但暂不自动阻止调用。
3. 用历史或手工构造任务回放，统计反证是否能降低错误 Application 选择。
4. 增加 trace 事件记录路由正证、反证和决策。
5. 再实现从失败 run 自动提出候选反证。
