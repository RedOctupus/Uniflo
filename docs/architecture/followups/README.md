# Architecture Follow-ups

该目录用于记录当前已知、已确认但暂不在本轮切片内继续处理的遗留问题、后续架构改进项，以及公平性、可扩展性、治理性相关问题。

`007-p1-closeout-and-acceptance-hardening` 已将这些问题正式归类为 post-P1 follow-up：

- 它们是真实问题，但不阻断当前 `create -> plan -> auto bind -> approve -> execute -> checkpoint query -> recover` 主链被宣告为 P1 complete
- 它们不应在 P1 closeout 切片中顺手扩 scope 处理
- 新增更大范围问题时，应继续通过本目录落档，而不是混入 P1 已完成范围

## Follow-up Index

| Topic | Problem Summary | Current Status | Follow-up Doc |
| --- | --- | --- | --- |
| Skill Selection Router Fairness | `004` 当前的 skill selection 仍依赖平台加分和平台能力映射，尚未达到完全公平、纯能力驱动的选择形态。 | Functional fix landed, architecture follow-up required | [skill_selection_router_fairness_followup.md](./skill_selection_router_fairness_followup.md) |
| Legacy Skill Capability Manifest Migration | `005` 已引入正式 capability schema，但仓库中仍有旧 manifest 使用列表型 `capabilities`，当前靠兼容层转结构化模型。 | Compatibility preserved, repository-wide manifest migration still pending | [legacy_skill_capability_manifest_migration_followup.md](./legacy_skill_capability_manifest_migration_followup.md) |
| Skill Routing Residual Hardcoding | `005` 已移除主路径平台偏置，但兼容层推断、source rank、执行模式常量、分值与阈值仍存在代码级硬编码。 | Main-path fairness improved, further de-hardcoding still recommended | [skill_routing_residual_hardcoding_followup.md](./skill_routing_residual_hardcoding_followup.md) |
| Checkpoint Recovery Lifecycle Expansion | `006` 已建立最小 checkpoint / recover 边界，但 approval checkpoint 的终态 supersession、failure checkpoint 与 recover target 的关系、以及 legacy helper 的最终去留仍需进一步收敛。 | Minimal recovery shipped, broader lifecycle policy still deferred | [checkpoint_recovery_lifecycle_expansion_followup.md](./checkpoint_recovery_lifecycle_expansion_followup.md) |
| Playwright MCP Browser Data Acquisition | 小红书/抖音等平台缺少稳定公开 API，后续需要受控浏览器操作、用户授权会话、风险状态和结构化数据抽取能力。 | Documented follow-up, not part of P2-2 implementation | [playwright_mcp_browser_data_acquisition_followup.md](./playwright_mcp_browser_data_acquisition_followup.md) |
| Chat Facade And Runs Lifecycle Integration | 长期产品形态可以只暴露 chat facade，但所有可执行任务仍必须落到 P1 runs lifecycle，P2-2 skill acquisition confirmation 也需要 run-owned action/audit/recovery 承载。 | Deferred until after P2 completion | [chat_facade_runs_lifecycle_integration_followup.md](./chat_facade_runs_lifecycle_integration_followup.md) |
| Second-level Skill Result Renderer | `P2-3` 已证明二级 skill 可执行、可审计，但还缺少一个预设 summarizer/renderer 一级 skill，在每个需要面向用户交付的二级 skill 结束后生成规范结论。 | Deferred after P2-3 | [second_level_skill_result_renderer_followup.md](./second_level_skill_result_renderer_followup.md) |
| P2-6B Main Interaction Remaining Risks | `P2-6B` 已完成 `/api/chat` 主交互执行闭环和显式远程/依赖确认修复，但确认解析、参数抽取、远程候选质量、执行后保存/调整仍是后续风险。 | P2-6B accepted, follow-up risks documented | [p2_6b_main_interaction_remaining_risks.md](./p2_6b_main_interaction_remaining_risks.md) |
| Dialog Intent Policy Hardening | `P2-11` 已引入统一 LLM-agent dialog/tool argument policy、allowed-action gate、policy evidence 和 safety blocks；closeout 已移除 weather 一级主链路特殊分支，并将一级 Skill 收敛到 acquisition/execution/policy evidence 路径；memory-aware dialog 后续进入 P3。 | Closed for P2-11 closeout; future memory-aware dialog remains deferred | [dialog_intent_policy_followup.md](./dialog_intent_policy_followup.md) |
| Remote Skill Provider Governance | 真实 provider/package 质量、Market 发布、身份权限和版本治理仍不属于 P2-6D；Open-Meteo 当前是 local factory real provider，不是 mock，也不是 Market-governed skill。 | Deferred to P4 governance track; does not block P2-7 | [remote_skill_provider_governance.md](./remote_skill_provider_governance.md) |
| P2-9 Mainline Reliability Closeout | P2-8 真实验证暴露 provider/mock、clarification continuation、trigger result propagation、触发输入继承和非旅游复杂失败恢复缺口。 | Completed in P2-9; no mock success or pending loss accepted | [../p2_9_mainline_reliability_closeout.md](../p2_9_mainline_reliability_closeout.md) |
| P2-11 Dialog/Tool Policy Closeout | P2-11 收敛 dialog intent、参数抽取、tool args、skill input mapping 和 provider config mapping；规则降级为 guardrail/fallback；closeout 后复杂二级缺一级能力会进入可恢复 pending，而不是笼统失败终止。 | Completed in P2-11 closeout | [dialog_intent_policy_followup.md](./dialog_intent_policy_followup.md) |
| P2-13 Formal First-level Renderer Skill | P2-9 继续使用现有候选/结果摘要和 provider evidence，不把 renderer 升级成正式一级 skill。 | Deferred to P2-13; P2-9 only preserves metadata and evidence | [second_level_skill_result_renderer_followup.md](./second_level_skill_result_renderer_followup.md) |
| OpenManus Legacy Naming | 继承沿用 OpenManus 的代码中仍可能残留 OpenManus 命名，容易混淆当前 Uniflo 模块归属、用户可见术语和后续维护边界。 | Documented cleanup follow-up; do not rename opportunistically inside unrelated P2 slices | [openmanus_legacy_naming_followup.md](./openmanus_legacy_naming_followup.md) |
