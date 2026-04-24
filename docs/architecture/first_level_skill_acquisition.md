# First-level Skill Retrieval And Acquisition

## Purpose

本文档说明 `P2-2` 的一级 skill 检索与获取闭环，以及它和后续 `P2-3` 及之后切片的边界。

## What P2-2 Adds

`P2-2` 把已有的本地 source、远程 source、安装骨架和 `P2-1` creation framework 串成一条正式一级 skill supply 链：

1. 先检索本地 runnable 一级 skill
2. 本地未命中时检索远程一级 skill
3. 远程命中时安装并通过本地 eligibility 验证
4. 远程也无法提供 runnable skill 时，调用 `P2-1` controlled creation fallback
5. 返回结构化 explanation，说明每一步为什么命中、未命中、下载、创建或失败

正式入口：

- `modules/data_ingest/skill_registry/acquisition_service.py`
- `modules/data_ingest/public_api.py::acquire_first_level_skill`
- runtime tool: `skill_first_level_acquire`

## Contract Summary

`SkillAcquisitionRequest` 至少包含：

- `query`
- 可选 `platform` / `category`
- 可选 `remote_sources`
- 可选 `remote_source_ref`
- 可选 `creation_request`

`SkillAcquisitionResult` 至少包含：

- `status`
- `skill_id`
- `manifest`
- `installed_path`
- `source_type`
- `source_ref`
- `explanation`

explanation stage 固定覆盖：

- `local_hit`
- `local_miss`
- `remote_hit`
- `remote_install`
- `remote_miss`
- `local_create_fallback`
- `failure`

## Remote Source Boundary

默认远程顺序是：

1. `skillsmp`
2. `skillhub`

`github` 不做关键词搜索；只有调用方提供显式 `remote_source_ref` 时才参与。

必跑验证使用 deterministic fake remote source，不依赖外网或凭据。真实 SkillsMP / SkillHub 验证只作为环境允许时的补充记录。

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
