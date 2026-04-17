# 共享契约清单

> 所有任务均通过相对路径链接回需求文档：[`implementation_framework_core_function_requirements.md`](./implementation_framework_core_function_requirements.md)

## 1. `shared/schemas/run.py`

- [ ] 补齐 `Run` 主对象字段：`run_id`、`run_type`、`source`、`target`、`owner`、`stage`、`status`、`environment`、`created_at`；参考 [`统一 Run 对象`](./implementation_framework_core_function_requirements.md#91-统一-run-对象)、[`Run 入口统一收口`](./implementation_framework_core_function_requirements.md#11-run-入口统一收口)
- [ ] 扩展 `RunState` / `RunStage` 枚举，覆盖暂停、恢复、失败、结束、确认中等状态；参考 [`RunState / RunStage 状态机`](./implementation_framework_core_function_requirements.md#92-runstate--runstage-状态机)
- [ ] 增加 `RunCheckpoint` 字段：步骤索引、上下文摘要、恢复点、环境快照引用；参考 [`RunCheckpoint 恢复点`](./implementation_framework_core_function_requirements.md#93-runcheckpoint-恢复点)
- [ ] 增加 `RunEvent` 字段：`event_type`、`run_id`、`session_id`、`delta`、`payload`、`timestamp`、`seq`；参考 [`RunEvent 事件流`](./implementation_framework_core_function_requirements.md#94-runevent-事件流)
- [ ] 增加 `RunEnvironment` 结构：workspace、sandbox、MCP、权限范围、工具集快照；参考 [`RunEnvironment 执行环境绑定`](./implementation_framework_core_function_requirements.md#98-runenvironment-执行环境绑定)、[`Run 级环境复现与隔离`](./implementation_framework_core_function_requirements.md#99-run-级环境复现与隔离)

## 2. `shared/schemas/assets.py`

- [ ] 补齐二级 Skill / 资产统一字段：`asset_id`、`asset_type`、`name`、`description`、`version`、`source`、`status`、`run_id`、`summary_id`；参考 [`二级 Skill 正式对象`](./implementation_framework_core_function_requirements.md#71-二级-skill-正式对象)、[`保存为个人二级 Skill 资产`](./implementation_framework_core_function_requirements.md#131-保存为个人二级-skill-资产)
- [ ] 增加资产历史效果字段：成功率、失败原因、反馈评分、使用场景标签、最近运行时间；参考 [`Asset Memory`](./implementation_framework_core_function_requirements.md#23-asset-memory)
- [ ] 增加资产生命周期字段：启用、禁用、升级、废弃、删除；参考 [`Skill 生命周期管理`](./implementation_framework_core_function_requirements.md#89-skill-生命周期管理)
- [ ] 增加 artifact 统一字段：`artifact_id`、`artifact_type`、`content_ref`、`created_by_run_id`、`linked_skill_id`、`linked_asset_id`；参考 [`Artifact 产物系统`](./implementation_framework_core_function_requirements.md#121-artifact-产物系统)

## 3. `shared/schemas/skill_manifest.py`

- [ ] 统一 manifest 的 skill 名称、版本、描述、步骤、输入输出、依赖、权限与来源字段；参考 [`一级 Skill 依赖解析`](./implementation_framework_core_function_requirements.md#83-一级-skill-依赖解析)、[`二级 Skill 正式对象`](./implementation_framework_core_function_requirements.md#71-二级-skill-正式对象)
- [ ] 增加依赖定义字段支持：直接依赖、可选依赖、冲突约束、版本范围；参考 [`一级 Skill 依赖解析`](./implementation_framework_core_function_requirements.md#83-一级-skill-依赖解析)、[`第三方依赖治理`](./implementation_framework_core_function_requirements.md#171-第三方依赖治理)
- [ ] 增加质量校验所需字段：测试入口、验证说明、风险标记；参考 [`Skill 质量校验`](./implementation_framework_core_function_requirements.md#87-skill-质量校验)

## 4. `shared/schemas/skill_source.py`

- [ ] 补齐 source 类型、远程地址、可信度、版本范围、安装结果、失败原因字段；参考 [`远程检索与安装`](./implementation_framework_core_function_requirements.md#84-远程检索与安装)
- [ ] 增加来源治理字段：审核状态、重复检测结果、回滚建议；参考 [`市场治理`](./implementation_framework_core_function_requirements.md#143-市场治理)、[`第三方依赖治理`](./implementation_framework_core_function_requirements.md#171-第三方依赖治理)

## 5. 其他共享结构

- [ ] 若引入 memory schema，则补齐 `user_memory` / `session_memory` / `asset_memory` / `memory_pack` 字段；参考 [`Session Memory`](./implementation_framework_core_function_requirements.md#21-session-memory)、[`User Memory`](./implementation_framework_core_function_requirements.md#22-user-memory)、[`记忆检索与注入`](./implementation_framework_core_function_requirements.md#26-记忆检索与注入)
- [ ] 若引入 feedback schema，则补齐对象类型、对象 ID、评分、评论、问题类型、场景、关联 run / skill / market 字段；参考 [`结果反馈采集`](./implementation_framework_core_function_requirements.md#161-结果反馈采集)
- [ ] 若引入 planner schema，则补齐需求、步骤、确认点、风险、依赖、版本差异字段；参考 [`执行计划生成`](./implementation_framework_core_function_requirements.md#41-执行计划生成)、[`计划编辑与重规划`](./implementation_framework_core_function_requirements.md#52-计划编辑与重规划)
