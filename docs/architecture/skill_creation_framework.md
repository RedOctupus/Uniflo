# Skill Creation Framework

## Purpose

本文档说明 `P2-1` 的正式 Skill Creation Framework，以及它与后续 `P2-2` 及之后切片的边界。

## What P2-1 Adds

`P2-1` 把仓库中原先分散的一级 skill 创建相关能力，收敛为一个正式的受控创建流程：

1. 接收结构化 `SkillCreationRequest`
2. 用受控模板生成一级 skill bundle
3. 写入并注册到本地 skill library
4. 做本地 eligibility / runnable 校验
5. 做一次最小执行验证
6. 返回结构化 `SkillCreationResult` 或 `SkillCreationFailure`

正式入口：

- `modules/data_ingest/skill_registry/creation_service.py`

主要复用的既有能力：

- `modules/data_ingest/skill_registry/factory.py`
- `modules/data_ingest/skill_registry/registry.py`
- `modules/data_ingest/skill_registry/sources/local.py`
- `modules/orchestration/skill_runtime/tools.py`

## Contract Summary

### Request

`SkillCreationRequest` 至少包含：

- `creation_mode`
- `platform`
- `category`
- `name`
- `description`
- `adapter_name`
- `verification_inputs`
- `capabilities` 或最小能力声明补齐输入
- `target_root`，默认受控本地 root

### Success

`SkillCreationResult` 至少包含：

- `status`
- `manifest`
- `skill_path`
- `registration`
- `eligibility_check`
- `execution_verification`
- `created_files`

### Failure

`SkillCreationFailure` 至少包含：

- `error_code`
- `message`
- `stage`
- `details`
- `recoverable`

失败阶段固定分类为：

- `contract_validation_failed`
- `template_generation_failed`
- `registration_failed`
- `eligibility_failed`
- `execution_verification_failed`

## Controlled Sample

本切片的最小样例是**受控创建样例**，不是开放式自动创建能力。

当前固定样例：

- `platform=weather`
- `category=forecast`
- `adapter_name=mock`
- `single_skill_run`

这个样例用于证明 framework 已经真实具备：

- bundle 生成
- registry 正式识别
- runnable 判定
- 最小执行验证

## Explicit Non-goals

以下能力明确留给后续切片：

- `P2-2`：一级 skill 检索与获取闭环
- `P2-3`：二级 skill 最小组装 / 执行闭环
- `P2-4`：最小资产化 / 个人空间
- `P2-5`：Market / Scheduler 最小扩展
- `P2-6`：完整二级 skill 检索与获取闭环
- `P2-6`：Market / Scheduler 最小扩展
- `P3`：自动编排、更广 recovery lifecycle、memory、feedback、recommendation、learning

本文档不重新定义：

- P1 run mainline
- routing fairness follow-up
- legacy capability migration follow-up
- checkpoint lifecycle expansion follow-up
