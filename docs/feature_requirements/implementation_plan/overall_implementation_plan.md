# 整体实施规划

## 目标

本规划将 Uniflo 后续功能实现拆为 6 个阶段，优先补齐用户主链中影响最大、依赖最重的能力：

1. 让所有执行入口统一收口到 `Run`
2. 让用户在执行前能看到并确认 `Plan`
3. 让系统优先复用已有二级 Skill，并解释命中原因
4. 在没有合适 Skill 时，通过多智能体协作动态创建二级 Skill
5. 将成功执行沉淀为可管理、可发布、可定时运行的个人资产
6. 最后建立反馈、记忆、推荐和自学习闭环

## 阶段总览

| 阶段 | 主题 | 对应优先级 | 用户体验目标 | 阶段文档 |
| --- | --- | --- | --- | --- |
| 阶段 1 | Run 主线与 Plan 可控闭环 | P0-P1 | 从黑盒执行变成可确认、可追踪的执行 | [阶段 1](./phase_1_run_and_plan_control.md) |
| 阶段 2 | Skill 复用、动态创建与多智能体协作 | P2-P3 | 优先复用已有能力，缺失时透明创建能力 | [阶段 2](./phase_2_skill_reuse_creation_multi_agent.md) |
| 阶段 3 | 结果沉淀、资产保存与个人空间 | P4-P5 | 把一次成功执行变成可复用个人资产 | [阶段 3](./phase_3_asset_persistence_personal_space.md) |
| 阶段 4 | 市场流通、发布治理与可信信息 | P6 | 支持 Skill 浏览、安装、发布和可信判断 | [阶段 4](./phase_4_market_governance_distribution.md) |
| 阶段 5 | 定时任务、运行历史与失败恢复 | P7 | 把 Skill 变成可观察、可恢复的常驻任务 | [阶段 5](./phase_5_scheduler_recovery_observability.md) |
| 阶段 6 | 反馈、记忆、推荐与自学习闭环 | P8 | 让系统根据历史效果和用户反馈持续优化 | [阶段 6](./phase_6_memory_feedback_learning.md) |

完整需求点覆盖关系见 [需求覆盖矩阵](./requirements_coverage_matrix.md)。每个阶段文档中的任务均通过相对路径链接回 [实现框架核心功能需求](../implementation_framework_core_function_requirements.md) 的具体功能点。

## 依赖关系

```mermaid
flowchart TD
    P1["阶段 1: Run + Plan"] --> P2["阶段 2: Skill 复用 + 动态创建 + 多智能体"]
    P2 --> P3["阶段 3: 资产保存 + 个人空间"]
    P3 --> P4["阶段 4: 市场流通 + 治理"]
    P1 --> P5["阶段 5: 定时任务 + 恢复"]
    P3 --> P5
    P3 --> P6["阶段 6: 反馈 + 记忆 + 推荐"]
    P4 --> P6
    P5 --> P6
```

## 多智能体系统实施位置

多智能体系统不是第一阶段的完整交付目标，但需要从第一阶段开始预留协议字段。

- 阶段 1：在 `RunEvent`、`Plan`、`Checkpoint` 中预留 `agent_role`、`agent_id`、`subtask_id`、`depends_on` 等字段
- 阶段 2：正式实现 `Coordinator` / `SubAgentTask`，首个场景服务于动态创建二级 Skill
- 阶段 3：将多智能体输出接入资产保存、总结、校验和复用建议
- 阶段 5：将多智能体扩展到定时任务失败诊断、局部重试和恢复
- 阶段 6：将多智能体扩展到反馈归因、Skill 优化和记忆写回

## 全局模块分工

| 模块 | 总体职责 |
| --- | --- |
| `shared/schemas/*` | 定义跨前后端一致的 `Run`、`Plan`、`RunEvent`、`Skill`、`Asset`、`Market`、`Memory`、`Feedback` 契约 |
| `modules/orchestration/run/*` | 承载统一执行主线、状态机、事件、checkpoint、coordinator 和 scheduler 接入 |
| `modules/orchestration/api/*` | 暴露 chat、run、asset、market、scheduler、feedback 等 API |
| `modules/business_logic/services/*` | 承载需求解析、计划生成、Skill 检索、命中解释、总结和推荐策略 |
| `modules/data_ingest/skill_registry/*` | 承载一级 Skill 注册、远程安装、本地创建、质量校验和生命周期治理 |
| `modules/audit_trace/*` | 承载 run 审计、事件查询、能力关系、artifact、history、feedback 和 memory 写回 |
| `modules/frontend_client/web/src/*` | 承载聊天、计划确认、运行时间线、个人空间、市场、定时任务和反馈体验 |
| `tests/*` | 为每阶段提供单元、服务、集成和端到端验证 |

## 统一交付规则

每个阶段都按以下顺序实施：

1. 共享契约先行
2. 后端核心能力落地
3. API 暴露与状态转换打通
4. 前端接入并形成用户闭环
5. 测试覆盖主路径和失败路径

每个阶段结束时必须满足：

- 至少一个用户可见闭环可运行
- 新增对象有 schema、存储、查询、前端消费和测试
- 关键事件能回放
- 失败时有可读错误和恢复路径，不能只返回内部异常
