# Second-level Skill Minimum Assembly / Execution

## Purpose

本文档说明 `P2-3` 的二级 skill 最小组装 / 执行闭环。

本切片的目标不是检索二级 skill，而是先让二级 skill 成为正式、可引用、可执行、可审计的本地对象。

## What P2-3 Adds

`P2-3` 新增一条最小但真实可用的闭环：

1. 接收已存在 runnable 一级 skill，或 P2-2 成功产出的 `SkillAcquisitionResult`
2. 组装一个二级 skill 定义
3. 保存到 `skills/second_level/<second_level_skill_id>/definition.json`
4. 通过二级 skill 执行入口运行
5. 执行时按定义中的显式顺序调用其引用的一级 skill
6. 写入 execution run、result artifact 和 audit relation refs

正式入口：

- `shared/schemas/second_level_skill.py`
- `modules/data_ingest/skill_registry/second_level_service.py`
- `modules/data_ingest/public_api.py::assemble_second_level_skill`
- `modules/data_ingest/public_api.py::execute_second_level_skill`
- runtime tools: `second_level_skill_assemble`, `second_level_skill_execute`

## Contract Summary

### Definition

`SecondLevelSkillDefinition` 至少包含：

- `second_level_skill_id`
- name / description
- user goal / intent
- composed first-level skill refs
- input contract
- output contract
- execution policy
- source run / source acquisition refs
- created_at / updated_at / created_by / status

### Assembly

`SecondLevelSkillAssemblyRequest` 支持：

- `first_level_skill_ids`
- `acquisition_result`
- `acquisition_results`
- `execution_policy`

本切片支持两种受控策略：

- `single_first_level_skill`：兼容最小单 skill 二级对象。
- `explicit_sequential_first_level_skills`：显式顺序执行调用方提供的多个 runnable 一级 skill ref。本切片真实场景验收使用 3 个 ref，分别来自本地检索、远程安装和直接创建。

组装只接受调用方显式给出的 skill id / acquisition result；不会自动搜索二级 skill、不会自动选择一级 skill、不会拆任务、不会构造依赖图。

### Execution

`SecondLevelSkillExecutionRequest` 使用 `second_level_skill_id` 和 `inputs` 运行。

执行成功后会产生：

- run: `entry_type=second_level_skill_execution`
- artifact: result artifact ref
- audit relations:
  - run uses second-level skill
  - second-level skill uses each first-level skill
  - run produced artifact
  - optional source run / acquisition provenance

## Object Boundary

二级 skill 定义不是：

- 一级 skill bundle：一级 skill 仍在 `skills/default` 或 `skills/user`
- 普通 run record：run 是一次执行，二级 skill 是可复用定义
- workflow record：本切片不保存通用 workflow / pipeline
- asset record：个人空间保存、列表、详情属于后续资产化切片

## Explicit Non-goals

本切片不包含：

- 完整二级 skill 检索与获取闭环
- 先检索二级 skill、未命中再回退一级 skill 获取链的用户主交互
- Market 远程二级 skill 检索、发布、安装、治理
- Scheduler
- 完整个人空间资产化
- 自动拆任务、自动选择多个 skill、自动排依赖图、自动 pipeline
- memory / recommendation / feedback / self-learning
- P1 run mainline rewrite
- P2-1 / P2-2 语义改写

## Roadmap Boundary

完整二级 skill 检索必须是完整链路，不能只做本地一半。因此 P2 后续顺序调整为：

1. `P2-3`：二级 skill 最小组装 / 执行
2. `P2-4`：最小资产化 / 个人空间
3. `P2-5`：Market / Scheduler 最小扩展
4. `P2-6`：完整二级 skill 检索与获取闭环

这样先有正式二级 skill 对象，再有本地资产池，再有 Market/Scheduler 基础，最后再做完整 retrieval/acquisition。
