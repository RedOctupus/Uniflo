# 贡献指南

本文档说明 Uniflo 团队如何协作、提交变更和评审代码。目标是让每个变更都有清楚的问题背景、可复现的验证方式和可维护的实现范围。

## 协作原则

- 先明确问题，再讨论实现。Issue 应说明背景、目标、验收标准和影响范围。
- 小步提交。优先把功能、重构、文档、测试拆成容易评审的 PR。
- 保持主线可运行。合入前应至少完成与变更范围匹配的本地验证。
- 尊重已有结构。优先沿用当前模块边界、命名方式、配置方式和测试风格。
- 不提交密钥、令牌、私有路径或本地机器专有配置。

## 开发流程

所有开发工作应尽量遵循下面的流程：

1. 创建或选择一个 Issue，确认它有清楚的背景、目标和验收标准。
2. 设置 Issue 的优先级、类别、影响区域、工作量大小和里程碑。
3. 将 Issue 从 Backlog 移动到 Ready，表示它已经准备好进入开发。
4. 从该 Issue 创建开发分支，分支名称应能反映任务类型和主题。
5. 完成实现后打开 Pull Request，并关联对应 Issue。
6. 将 Issue 移动到 In review，表示代码已经进入评审阶段。
7. PR 通过评审并完成必要验证后合并。
8. 将 Issue 移动到 Done，确认该任务已经完成并关闭相关上下文。

如果任务很小，也可以合并部分步骤，但仍应保留 Issue、PR、验证记录和最终状态。

## Issue 使用

新建 Issue 时优先选择 `.github/ISSUE_TEMPLATE/` 下的模板：

- `bug_report.md`：可复现缺陷。
- `feature_request.md`：用户可见的新能力或体验改进。
- `tech_task.md`：重构、工程化、测试、CI、维护任务。
- `research_task.md`：方案调研、技术选型、PoC 或证据收集。

Issue 应尽量包含：

- 背景和目标。
- 影响范围。
- 验收标准。
- 相关日志、截图、链接或复现命令。
- 风险和兼容性注意事项。

## 分支与提交

推荐分支命名：

```text
feature/<short-name>
fix/<short-name>
tech/<short-name>
docs/<short-name>
research/<short-name>
```

提交信息建议使用简洁的动词开头，例如：

```text
Add workspace root validation
Fix web storage selection sync
Update local startup docs
```

一次提交应聚焦一个明确变更。避免把格式化、重构和功能改动混在同一个提交里。

## Pull Request 要求

PR 应使用 `.github/PULL_REQUEST_TEMPLATE.md` 并说明：

- 本次变更解决什么问题。
- 影响哪些模块。
- 运行了哪些测试或手动验证。
- 是否存在迁移、兼容性、性能、安全或发布风险。

评审前请确认：

- 代码范围与 Issue 或 PR 目标一致。
- 行为变化已更新文档或示例。
- 关键路径有测试或明确的手动验证说明。
- 没有提交密钥、令牌、私有路径或无关生成文件。

## 本地开发流程

安装依赖：

```bash
uv sync --extra dev
```

初始化配置：

```bash
uv run uniflo onboard
```

启动 API 与 Web UI：

```bash
uv run python -m uniflo serve --host 127.0.0.1 --port 8900 --build-web
```

前后端分离开发：

```bash
uv run python -m uniflo serve --host 127.0.0.1 --port 8900
cd web
npm install
npm run dev
```

## 测试与检查

根据变更范围选择验证命令：

```bash
uv run pytest
uv run ruff check .
cd web && npm run build
cd web && npm run test
```

如果没有运行某项测试，需要在 PR 中说明原因和剩余风险。

## 文档维护

- README 面向项目入口、安装和启动。
- CONTRIBUTING 面向团队协作方式。
- ARCHITECTURE 面向系统结构和设计索引。
- CHANGELOG 记录版本变化。
- `docs/` 存放更细的设计、排障和专项说明。

涉及用户行为、启动方式、配置方式或架构边界的变更，应同步更新相关文档。
