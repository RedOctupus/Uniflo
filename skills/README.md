# Skills Directory

仓库级 skill 资产目录。

当前策略：
- `skills/default/`：仓库默认提供的内置 skill。当前只有 `meituan-travel`。
- `skills/user/`：用户个人安装、导入或通过 Skill Factory 生成的 skill。
- `skills/second_level/`：P2-3 本地二级 skill 定义。这里保存 `definition.json`，不是一级 skill bundle，也不是个人空间 asset。
- `modules/data_ingest/skill_registry/registry.py` 默认把新建/导入的 skill 写入 `skills/user/`，并在查询时同时扫描 `skills/user/` 与 `skills/default/`。

## P2-1 Skill Creation Framework

`P2-1` 现在为一级 skill 创建建立了正式的受控创建框架：

- 正式入口位于 `modules/data_ingest/skill_registry/creation_service.py`
- 输入是结构化 `SkillCreationRequest`
- 输出是结构化 `SkillCreationResult` 或 `SkillCreationFailure`
- 成功路径必须穿透：
  - 创建
  - 注册
  - eligibility / runnable 校验
  - 最小执行验证

该框架复用现有的：

- `SkillFactory` 作为受控模板 bundle builder
- `LocalSkillLibrary` 作为本地注册/扫描/加载层
- `LocalSkillSource` 作为本地 eligibility/runnable 事实查询层
- `SkillEngineExecuteTool` 作为最小执行验证入口

## Controlled Sample Boundary

`P2-1` 包含一个受控最小一级 skill 创建样例，用于证明 framework 真实可用。

当前受控样例固定为：

- `platform=weather`
- `category=forecast`
- `adapter_name=mock`

它的目标是证明 framework 可用，不是提供“任意需求驱动自动 skill 生成”。

## Mock Skill Cleanup And Real Validation Policy

`adapter_name=mock` 只允许作为开发期受控样例或临时调试手段使用。

真实场景验证不得生成新的 mock skill，也不得把 mock skill 的执行结果当作真实 provider 验证成功。真实验证应优先使用真实可用的 skill / provider，例如 weather 场景应优先使用 `open_meteo` 或已验证的远程真实 skill。

开发调试如果临时生成了 mock skill，调试完成后必须清理：

- 删除 `skills/user/` 下临时生成的 mock 一级 skill bundle。
- 删除 `skills/second_level/` 下引用这些 mock 一级 skill 的临时二级 skill definition。
- 清理 personal space 中指向这些临时二级 skill 的资产记录。

候选展示和验收记录必须明确标注数据源是 `mock`、真实 provider、remote skill 还是 personal space asset。后续主链路真实可用性收尾应降低 mock/demo skill 的候选优先级，除非用户明确要求使用 mock/demo 数据。

本切片明确不包含：

- 本地检索 -> 远程检索/安装 -> 创建 fallback 闭环
- 二级 skill 组装 / 执行
- 二级 skill 检索
- 资产化 / 个人空间 / Market / Scheduler 扩展
- 自动编排 / memory / feedback / recommendation / learning

## P2-2 First-level Skill Retrieval And Acquisition

`P2-2` 现在为一级 skill 供给建立正式闭环：

1. 输入可以是用户自然语言需求，例如“我想查询某个城市未来几天的天气预报”
2. `allow_local_search`、`allow_remote_search`、`allow_create_fallback` 三路开关可独立控制
3. 本地 runnable 一级 skill 命中时直接返回 `local_hit`，不会调用远程或创建
4. 远程 hit 后先返回 `remote_confirmation_required`，用户确认后才下载/安装
5. 确认安装后必须通过本地 eligibility/runnable、依赖就绪和最小执行验证，成功才返回 `remote_install`
6. 缺失 allowlist 外部依赖时先返回 `dependency_confirmation_required`，用户确认后才安装依赖并继续验证
7. 远程 miss、用户拒绝、安装失败、依赖拒绝或执行验证失败时，只有允许 fallback 才复用 `P2-1` controlled creation framework 创建本地一级 skill
8. 返回结构化 explanation，覆盖 `local_hit`、`local_miss`、`local_disabled`、`remote_hit`、`remote_confirmation_required`、`remote_install`、`remote_install_rejected`、`dependency_confirmation_required`、`dependency_install`、`dependency_install_rejected`、`execution_verification`、`execution_verification_failed`、`remote_miss`、`remote_disabled`、`local_create_fallback`、`create_disabled`、`failure`

正式入口：

- `modules/data_ingest/skill_registry/acquisition_service.py`
- `modules/data_ingest/public_api.py::acquire_first_level_skill`
- runtime tool: `skill_first_level_acquire`

默认远程顺序是 `skillsmp -> skillhub`。`github` 只在调用方提供显式 source ref / URL 时参与。

远程安装成功不等于直接可用。`P2-2` 的 usability gate 会检查外部命令依赖并执行最小 smoke verification。初始可确认安装的外部依赖 allowlist 只包含 `agent-browser`，安装前必须由用户确认；非 allowlist 依赖缺失或执行验证失败不会被伪装成 `remote_install`。

本切片仍不包含二级 skill 组装、二级 skill 检索、资产化、Market/Scheduler 或 P3 自动编排能力。

## P2-3 Second-level Skill Minimum Assembly / Execution

`P2-3` 现在为二级 skill 建立最小正式对象闭环：

1. 输入已存在 runnable 一级 skill id，或 P2-2 成功产出的 `SkillAcquisitionResult`
2. 组装一个 `SecondLevelSkillDefinition`
3. 保存到 `skills/second_level/<second_level_skill_id>/definition.json`
4. 通过 `second_level_skill_execute` 或 public API 执行
5. 执行时按定义中的显式顺序调用底层一级 skill
6. 写入 execution run、result artifact 和 audit relation refs

正式入口：

- `modules/data_ingest/skill_registry/second_level_service.py`
- `modules/data_ingest/public_api.py::assemble_second_level_skill`
- `modules/data_ingest/public_api.py::execute_second_level_skill`
- runtime tools: `second_level_skill_assemble`, `second_level_skill_execute`

二级 skill 定义与其他对象边界如下：

- 不是一级 skill：一级 skill 仍是 `SKILL.md` / `skill.json` / `manifest.json` bundle。
- 不是普通 run：run 是一次执行记录，二级 skill 是可复用定义。
- 不是 workflow record：P2-3 不做 pipeline 或自动编排。
- 不是个人空间 asset：保存、列表、详情和复用管理属于后续最小资产化。

P2-3 支持 `single_first_level_skill` 兼容最小对象，也支持 `explicit_sequential_first_level_skills` 受控顺序执行。后者只执行调用方已经明确提供的一级 skill refs；不会自动检索二级 skill、自动选择一级 skill、自动拆任务或自动排依赖图。真实三来源验证使用：

- `skills/default/meituan-travel`：本地检索获取的内置一级 skill。
- `skills/user/<remote-installed-skill>/`：P2-2 远程确认安装并通过 usability gate 的一级 skill。
- `skills/user/<created-skill>/`：P2-1 受控直接创建并验证通过的一级 skill。

本切片仍不包含完整二级 skill 检索、Market、Scheduler、自动 pipeline、自动拆任务、memory、recommendation、feedback 或 learning。
