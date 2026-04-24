# First-level Skill Retrieval And Acquisition

## Purpose

本文档说明 `P2-2` 的一级 skill 检索与获取闭环，以及它和后续 `P2-3` 及之后切片的边界。

## What P2-2 Adds

`P2-2` 把已有的本地 source、远程 source、安装骨架和 `P2-1` creation framework 串成一条正式一级 skill supply 链。补完后的链路支持用户自然语言需求，但只把自然语言理解用于一级 skill 搜索/获取，不做多 skill planning 或自动编排。

正式顺序：

1. 当 `allow_local_search=true` 时，先根据自然语言需求检索本地 runnable 一级 skill。
2. 本地 hit 时直接返回 `local_hit`，不调用远程搜索或创建。
3. 当本地 miss 或 local disabled，且 `allow_remote_search=true` 时，检索远程一级 skill。
4. 远程 hit 时返回 `remote_confirmation_required`，包含候选摘要、来源、安装理由和风险/边界说明；此时不得下载安装。
5. 只有用户确认后，才安装远程 skill。安装后必须通过本地 eligibility/runnable、依赖就绪检查和最小执行验证，成功才返回 `remote_install`。
6. 如果远程 skill 缺少 allowlist 外部依赖，先返回 `dependency_confirmation_required`，用户确认后才安装依赖并继续验证。
7. 远程 miss、用户拒绝、安装失败、依赖拒绝或执行验证失败时，只有 `allow_create_fallback=true` 才调用 `P2-1` controlled creation fallback。
8. 创建成功返回 `local_create_fallback`；所有启用路径都不能产出 runnable skill 时返回 bounded `failed`。

正式入口：

- `modules/data_ingest/skill_registry/acquisition_service.py`
- `modules/data_ingest/public_api.py::acquire_first_level_skill`
- runtime tool: `skill_first_level_acquire`

## Contract Summary

`SkillAcquisitionRequest` 至少包含：

- `query`
- `allow_local_search`
- `allow_remote_search`
- `allow_create_fallback`
- 可选 `platform` / `category`
- 可选 `remote_sources`
- 可选 `remote_source_ref`
- 可选 `remote_confirmation`
- 可选 `confirmed_source_type` / `confirmed_source_ref`
- 可选 `dependency_confirmation`
- 可选 `confirmed_dependency_plan_id` / `confirmed_skill_id`
- 可选 `allow_dependency_install`
- 可选 `verification_inputs`
- 可选 `creation_request`

`SkillAcquisitionResult` 至少包含：

- `status`
- `skill_id`
- `manifest`
- `installed_path`
- `source_type`
- `source_ref`
- `pending_remote_candidate`
- `pending_dependency_plan`
- `usability_verification`
- `explanation`
- `failure`

explanation stage 覆盖：

- `local_hit`
- `local_miss`
- `local_disabled`
- `remote_hit`
- `remote_confirmation_required`
- `remote_install`
- `remote_install_rejected`
- `dependency_confirmation_required`
- `dependency_install`
- `dependency_install_rejected`
- `execution_verification`
- `execution_verification_failed`
- `remote_miss`
- `remote_disabled`
- `local_create_fallback`
- `create_disabled`
- `failure`

Disabled path 必须出现在 explanation 中，且测试用 call count 证明对应路径没有被调用。

## Remote Install Usability Gate

`remote_install` 现在表示“安装后可直接使用”，不再只表示 `SKILL.md` 已导入。本 gate 覆盖所有远程来源：

1. 远程候选必须先经过 `remote_confirmation_required`，确认后才安装。
2. 安装结果必须通过 `LocalSkillSource.check_eligibility()`。
3. 系统从 `SKILL.md` front matter 的 `bins`、`allowed-tools`、JSON step 和 bash 示例中识别外部命令依赖。
4. 缺失 allowlist 依赖时返回 `dependency_confirmation_required`；初始 allowlist 只包含 `agent-browser`，安装计划为 `npm install -g agent-browser` 和 `agent-browser install`。
5. 用户拒绝依赖安装时返回 bounded 结果；若 `allow_create_fallback=true`，进入 P2-1 controlled creation fallback。
6. 依赖就绪后执行最小验证。JSON / skill-exec skill 使用 `SkillEngineExecuteTool`；文档型 bash skill 只选择与当前 query/constraint 最相关且安全的一条最小命令。
7. 最小执行失败时记录 `execution_verification_failed`，不得返回 `remote_install`。

该 gate 不绕过登录、验证码或平台风控，也不把浏览器操作扩展成自动编排；Playwright MCP 浏览器数据获取仍记录在 follow-up 中。

## Remote Source Boundary

默认远程顺序是：

1. `skillsmp`
2. `skillhub`

`github` 不做关键词搜索；只有调用方提供显式 `remote_source_ref` 时才参与。

`SkillsMPSource` 通过 `SKILLSMP_API_BASE` 构造真实请求，并使用 `SKILLSMP_AUTH_SCHEME` / `SKILLSMP_API_KEY` 认证。日志、测试输出和文档不得泄露 `SKILLSMP_API_KEY`。

## Validation Requirements

必跑自动化验证覆盖：

- local-only
- remote-only pending confirmation -> confirmed install
- create-only
- local+remote
- local+create
- remote+create
- all-enabled short-circuit/fallback
- disabled path not called
- bounded failure
- runtime tool result shape
- import/startup checks

真实场景验收必须使用真实 LLM 与自然语言输入，例如“我想查询某个城市未来几天的天气预报”。该验证记录 status、explanation stages、skill_id、runnable 状态和最小执行/验证结果。

真实 SkillsMP 验收必须先尝试实际远程调用。若首次失败属于 sandbox/network/DNS/TLS/连接类问题，必须按当前环境规则提权重试。只有提权后仍失败，或 provider 明确返回认证、权限、协议、候选或安装包问题，才可记录为 provider/environment blocked。

阻塞记录必须包含：

- source type
- base URL 是否读取
- auth scheme 是否读取
- failure stage
- error category
- 是否提权重试
- 为什么不属于 P2-2 实现失败

## Explicit Non-goals

本切片不包含：

- 二级 skill 最小组装 / 执行
- 先检索二级 skill 再回退一级 skill 的主交互链
- 保存为二级 skill / 个人空间
- Market publish / browse 扩展
- Scheduler
- 自动编排、memory、feedback、recommendation、learning

本切片也不重新定义：

- `P2-1` controlled creation framework
- P1 run mainline
- routing fairness follow-up
- legacy capability migration follow-up
