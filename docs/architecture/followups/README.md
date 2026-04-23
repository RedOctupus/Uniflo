# Architecture Follow-ups

该目录用于记录当前已知、已确认但暂不在本轮切片内继续处理的遗留问题、后续架构改进项，以及公平性、可扩展性、治理性相关问题。

## Follow-up Index

| Topic | Problem Summary | Current Status | Follow-up Doc |
| --- | --- | --- | --- |
| Skill Selection Router Fairness | `004` 当前的 skill selection 仍依赖平台加分和平台能力映射，尚未达到完全公平、纯能力驱动的选择形态。 | Functional fix landed, architecture follow-up required | [skill_selection_router_fairness_followup.md](./skill_selection_router_fairness_followup.md) |
| Legacy Skill Capability Manifest Migration | `005` 已引入正式 capability schema，但仓库中仍有旧 manifest 使用列表型 `capabilities`，当前靠兼容层转结构化模型。 | Compatibility preserved, repository-wide manifest migration still pending | [legacy_skill_capability_manifest_migration_followup.md](./legacy_skill_capability_manifest_migration_followup.md) |
| Skill Routing Residual Hardcoding | `005` 已移除主路径平台偏置，但兼容层推断、source rank、执行模式常量、分值与阈值仍存在代码级硬编码。 | Main-path fairness improved, further de-hardcoding still recommended | [skill_routing_residual_hardcoding_followup.md](./skill_routing_residual_hardcoding_followup.md) |
| Checkpoint Recovery Lifecycle Expansion | `006` 已建立最小 checkpoint / recover 边界，但 approval checkpoint 的终态 supersession、failure checkpoint 与 recover target 的关系、以及 legacy helper 的最终去留仍需进一步收敛。 | Minimal recovery shipped, broader lifecycle policy still deferred | [checkpoint_recovery_lifecycle_expansion_followup.md](./checkpoint_recovery_lifecycle_expansion_followup.md) |
