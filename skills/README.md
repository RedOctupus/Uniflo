# Skills Directory

仓库级 skill 资产目录。

当前策略：
- `skills/default/`：仓库默认提供的内置 skill。当前只有 `meituan-travel`。
- `skills/user/`：用户个人安装、导入或通过 Skill Factory 生成的 skill。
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

本切片明确不包含：

- 本地检索 -> 远程检索/安装 -> 创建 fallback 闭环
- 二级 skill 组装 / 执行
- 二级 skill 检索
- 资产化 / 个人空间 / Market / Scheduler 扩展
- 自动编排 / memory / feedback / recommendation / learning
