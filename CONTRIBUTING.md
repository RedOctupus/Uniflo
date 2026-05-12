# 贡献指南

本文档说明 Uniflo 团队如何协作、规划版本、创建任务、管理分支、提交变更和评审代码。目标是让每个变更都有清楚的问题背景、明确的验收标准、可复现的验证方式和可维护的实现范围。

## 协作原则

* 先明确问题，再讨论实现。Issue 应说明背景、目标、范围、验收标准和影响范围。
* 小步提交。优先把功能、重构、文档、测试拆成容易评审的小 PR。
* 保持主线可运行。合入前应至少完成与变更范围匹配的本地验证。
* 尊重已有结构。优先沿用当前模块边界、命名方式、配置方式和测试风格。
* 不提交密钥、令牌、私有路径、本地机器专有配置或无关生成文件。
* 不把调研、架构设计和具体实现混在同一个任务里，除非任务范围很小且目标非常明确。

## 开发流程

所有开发工作应尽量遵循下面的流程：

1. 创建或选择一个 Issue，确认它有清楚的背景、目标、范围和验收标准。
2. 设置 Issue 的优先级、分类、模块、工作量大小、Estimate、Labels、Assignee 和 Milestone。
3. 将 Issue 从 Backlog 移动到 Ready，表示它已经准备好进入开发。
4. 从 `develop` 创建开发分支，分支名称应能反映任务类型、Issue 编号和主题。
5. 完成实现后打开 Pull Request，并关联对应 Issue。
6. 将 Issue 移动到 In review，表示代码已经进入评审阶段。
7. PR 通过评审并完成必要验证后合并。
8. 将 Issue 移动到 Done，确认该任务已经完成并关闭相关上下文。
9. 如果变更对项目有长期意义，应同步更新 `CHANGELOG.md` 或相关文档。

如果任务很小，也可以合并部分步骤，但仍应保留 Issue、PR、验证记录和最终状态。

推荐流程可以简化理解为：

```text
Issue → Branch → PR → Review → Merge → Done
```

## 版本规划与 Milestone

版本用于描述 Uniflo 在不同阶段的能力边界。Milestone 用于承载某个版本或阶段目标下的具体 Issue。Issue 用于拆分可执行任务，PR 用于提交具体实现，CHANGELOG 用于记录有长期意义的变化。

推荐流程：

1. 先定义版本目标，例如 `v0.1 Prototype`。
2. 为该版本创建对应 Milestone。
3. 将版本目标拆成多个 Issue。
4. 每个 Issue 通过一个或少量 PR 完成。
5. PR 合并后更新 Issue 状态。
6. 重要变化记录到 `CHANGELOG.md`。
7. 当 Milestone 中的核心 Issue 完成后，确认该版本是否可以标记为完成。

### 版本命名规则

当前推荐使用语义化版本思路，但不必过早追求正式发布流程。

* `v0.1 Prototype`：最小可运行原型。
* `v0.2 Core Refactor`：核心架构重构与迁移准备。
* `v0.3 MVP`：相对完整的 MVP 功能闭环。
* `v1.0`：稳定的公开版本或正式演示版本。

在 `v1.0` 之前，版本号主要用于阶段管理，不代表完全稳定的公开发布。

### 版本范围定义

每个版本应尽量说明：

* 这个版本要证明什么。
* 必须完成哪些核心能力。
* 明确不包含哪些能力。
* 完成后如何验收。
* 是否需要 Demo、文档或发布说明。

例如，`v0.1 Prototype` 的重点不是功能完整，而是验证 Uniflo 的最小端到端流程是否跑通。

### Milestone 使用规则

Milestone 用于管理阶段性目标，而不是记录零散任务。每个 Milestone 应代表一个明确的版本、原型阶段或重要技术阶段。

当前推荐使用：

* `v0.1 Prototype`：最小可运行原型，聚焦基础 UI、核心流程和端到端验证。
* `v0.2 Core Refactor`：核心架构整理与迁移准备，包括 Agent Loop、Runner、状态模型等底层结构调整。

只有当一组任务服务于同一个阶段性目标时，才需要创建新的 Milestone。不要为单个小任务创建 Milestone。

适合创建 Milestone 的情况：

* 一个新的原型版本。
* 一个明确的发布版本。
* 一组核心架构重构。
* 一组迁移任务。
* 一个可以被验收的阶段性 Demo。

不适合创建 Milestone 的情况：

* 单个 Bug 修复。
* 单个 UI 调整。
* 临时调研。
* 没有明确边界的想法。

### Milestone 归属原则

* 与最小可运行原型相关的任务放入 `v0.1 Prototype`。
* 与核心架构重构、语言迁移、Agent Loop、Runner、状态模型相关的任务放入 `v0.2 Core Refactor`。
* 暂时无法确定阶段归属的任务先放在 Backlog，不强行绑定 Milestone。
* 不要为了让看板看起来完整而强行给所有任务绑定 Milestone。

### CHANGELOG 记录规则

`CHANGELOG.md` 用于记录对项目有长期意义的变化，而不是记录每一次小提交。

应该记录：

* 新增用户可见功能。
* 重要架构调整。
* 重要接口变化。
* 迁移、重构或兼容性变化。
* 修复影响主要流程的问题。
* 新增或移除重要依赖。
* 发布相关变化。

不一定记录：

* 小的文案调整。
* 纯格式化。
* 不影响行为的内部清理。
* 临时实验代码。
* 中间过程中的无关提交。

在正式版本发布前，所有变化先记录在：

```md
## [Unreleased]
```

当某个版本完成后，再把对应内容整理到新的版本标题下，例如：

```md
## [0.1.0] - 2026-05-xx
```

## Issue 使用

所有开发、调研、重构、文档和缺陷修复都应尽量通过 Issue 记录。Issue 是任务管理的基本单位，应说明为什么做、做什么、不做什么、怎么验收和谁负责。

### Issue 模板

新建 Issue 时优先选择 `.github/ISSUE_TEMPLATE/` 下的模板：

* `bug_report.md`：可复现缺陷。
* `feature_request.md`：用户可见的新能力或体验改进。
* `tech_task.md`：重构、工程化、测试、CI、维护任务。
* `research_task.md`：方案调研、技术选型、PoC 或证据收集。

### Issue 创建原则

Issue 应尽量包含：

* 背景和目标。
* 任务范围。
* 不包含的范围。
* 影响范围。
* 验收标准。
* 相关日志、截图、链接或复现命令。
* 风险和兼容性注意事项。

创建 Issue 时需要尽量补充：

* Type
* Status
* Priority
* 分类
* 模块
* Size
* Estimate
* Labels
* Milestone
* Assignee

如果暂时无法确定，可以先放在 Backlog，并在后续整理时补全。

### Issue 字段填写规则

推荐填写方式：

| 字段        | 用途                                               |
| --------- | ------------------------------------------------ |
| Type      | GitHub Issue 类型，例如 Bug、Feature、Task              |
| Status    | 当前进度，例如 Backlog、Ready、In progress、In review、Done |
| Priority  | 优先级，例如 P0、P1、P2、P3                               |
| 分类        | 工作性质，例如 产品、架构、迁移、重构、研究、文档、设计、基础设施、维护             |
| 模块        | 影响模块，例如 前端、后端、Agent、运行时、文件系统、云同步、UI、文档           |
| Size      | 粗略任务大小，例如 XS、S、M、L、XL                            |
| Estimate  | 数字化工作量估计，例如 1、2、3、5、8                            |
| Labels    | 便于搜索和跨项目筛选                                       |
| Milestone | 所属版本或阶段目标                                        |
| Assignee  | 当前负责人                                            |

Priority 建议含义：

| Priority | 含义               |
| -------- | ---------------- |
| P0       | 阻塞项目或核心流程，必须尽快处理 |
| P1       | 当前阶段重要任务         |
| P2       | 有价值但不紧急          |
| P3       | 低优先级或未来考虑        |

### Issue 拆分原则

一个 Issue 应该足够小，能够在一次 PR 或少量 PR 中完成。避免把多个不同目标混在同一个 Issue 中。

适合保留为一个 Issue 的情况：

* 目标单一。
* 影响范围清楚。
* 验收标准明确。
* 可以在较短周期内完成。
* 一个 PR 可以清楚覆盖主要改动。

应该拆分的情况：

* 同时包含前端、后端、Agent、文档等多个独立方向。
* 既包含调研又包含实现。
* 既包含架构设计又包含具体代码迁移。
* 验收标准过多，难以一次完成。
* Estimate 达到 8 或更高。
* 一个 PR 难以清楚覆盖全部改动。

### 推荐任务大小

| Size | Estimate | 含义                   |
| ---- | -------: | -------------------- |
| XS   |        1 | 很小的改动，例如文案、配置、小修复    |
| S    |        2 | 小任务，例如简单组件、明确 Bug 修复 |
| M    |        3 | 中等任务，例如一个完整小功能或模块调整  |
| L    |        5 | 较大任务，例如架构调整、跨模块改动    |
| XL   |        8 | 过大任务，通常应继续拆分         |

原则上，`XL` 任务不应直接进入开发，应先拆成多个 `S`、`M` 或 `L` 任务。

### 调研任务与实现任务分离

如果一个问题还没有明确方案，应先创建 Research Issue，而不是直接创建实现任务。

例如：

* Web 应用如何访问本地文件。
* 云盘同步策略如何设计。
* Agent Loop 是否需要重构。
* 语言迁移前哪些模块需要保留或重写。

Research Issue 的产出应包括：

* 技术结论。
* 推荐方案。
* 风险说明。
* 后续可执行 Issue 拆分。

调研完成后，再创建对应的 Tech Task、Feature 或 Bug Issue。

### Issue 完成标准

一个 Issue 进入 Done 前，应至少满足：

* 验收标准已经完成或有明确说明。
* 相关 PR 已合并，或者任务本身不需要代码变更。
* 必要的测试或手动验证已经记录。
* 相关文档已经同步更新。
* 后续遗留问题已经创建新的 Issue 或在当前 Issue 中说明。

## 分支管理

Uniflo 使用轻量 Git Flow 分支模型。分支管理的目标是：让日常开发有清晰的集成主线，让稳定版本有明确的发布记录，同时避免过多长期分支带来的维护成本。

### 分支类型

当前推荐使用以下分支：

| 分支类型         | 用途                       | 是否长期存在 |
| ------------ | ------------------------ | ------ |
| `main`       | 稳定发布分支，只保留已经发布或可演示的稳定版本  | 是      |
| `develop`    | 日常开发主线，集成当前阶段的开发任务       | 是      |
| `feature/*`  | 新功能开发分支                  | 否      |
| `fix/*`      | Bug 修复分支                 | 否      |
| `tech/*`     | 技术任务、重构、工程化、CI、测试、维护分支   | 否      |
| `docs/*`     | 文档、说明、示例更新分支             | 否      |
| `research/*` | 调研、PoC、实验验证分支            | 否      |
| `chore/*`    | 依赖更新、配置清理、非功能性维护分支       | 否      |
| `release/*`  | 发布准备分支，用于版本冻结、发布前修复和文档整理 | 阶段性存在  |
| `hotfix/*`   | 已发布版本的紧急修复分支             | 短期存在   |

### 长期分支规则

`main` 是稳定发布分支，不用于日常开发。

`main` 应满足：

* 不直接提交代码。
* 不直接用于日常任务开发。
* 只接收经过验证的 `release/*` 或 `hotfix/*` 分支合并。
* 每个正式发布节点都应在 `main` 上创建 Git tag。
* 应尽量保持可运行、可演示、可回滚。

`develop` 是日常开发主线。

`develop` 应满足：

* 所有常规任务分支都从 `develop` 创建。
* 功能、修复、重构、文档、调研实现完成后通过 PR 合并回 `develop`。
* `develop` 应尽量保持可运行，但它不代表正式发布版本。
* `develop` 始终代表“下一个正在开发的版本”。

日常开发不应从 `main` 创建任务分支，除非是处理已发布版本的紧急修复。

### develop 与版本分支的关系

`develop` 是滚动开发主线，不对应某一个固定版本。它始终承载当前正在开发的下一个阶段。

例如：

```text
develop 开发 v0.1
→ 创建 release/v0.1
→ release/v0.1 合并到 main
→ main 打 tag v0.1.0
→ develop 继续开发 v0.2
```

因此，Uniflo 默认不创建：

```text
develop/v0.1
develop/v0.2
develop/v0.3
```

版本状态由以下内容保存：

```text
release/v0.1
main
tag v0.1.0
```

只有在多个版本需要长期并行开发时，才考虑引入 `develop/vX.Y` 这类版本专属开发分支。当前阶段不建议使用，以避免增加同步、合并和发布管理复杂度。

### 历史开发分支

项目早期曾使用：

```text
dev0.0.1
dev0.0.2
dev0.0.3
```

这些分支用于记录早期阶段性开发状态，可以保留作为历史参考。

后续不再继续创建：

```text
dev0.0.4
dev0.0.5
dev0.0.6
```

如果当前最新代码仍在 `dev0.0.3`，应基于它创建或更新 `develop` 分支。之后日常开发统一从 `develop` 创建任务分支。

推荐处理方式：

1. 确认 `dev0.0.3` 是否包含当前最新代码。
2. 如果是，从 `dev0.0.3` 创建或更新 `develop`。
3. 将 `develop` 作为日常开发基线。
4. 保留 `dev0.0.1`、`dev0.0.2`、`dev0.0.3` 作为历史参考。
5. 后续不再使用 `dev0.0.x` 作为新的开发阶段分支。

### 日常任务分支规则

所有常规开发任务都应从 `develop` 创建短期分支。

流程：

```text
develop → feature/fix/tech/docs/research/chore 分支 → PR → develop
```

创建分支前，先同步最新的 `develop`：

```bash
git checkout develop
git pull origin develop
```

然后创建任务分支：

```bash
git checkout -b tech/24-agent-loop-refactor
```

任务完成后，打开 Pull Request，目标分支选择：

```text
develop
```

PR 合并后，应删除对应任务分支。

### 任务分支命名格式

推荐命名格式：

```text
<type>/<issue-number>-<short-name>
```

其中：

* `<type>` 表示变更类型。
* `<issue-number>` 表示对应 Issue 编号。
* `<short-name>` 使用简短英文描述。
* 单词之间使用 `-` 连接。
* 分支名使用小写英文、数字和连字符。
* 不使用空格、中文、下划线或特殊符号。

示例：

```text
feature/12-workspace-file-list
fix/18-storage-selection-sync
tech/24-agent-loop-refactor
docs/30-update-contributing
research/36-local-file-access
chore/42-update-dev-dependencies
```

### 分支类型选择

| 类型         | 使用场景                 | 示例                                 |
| ---------- | -------------------- | ---------------------------------- |
| `feature`  | 用户可见的新功能或体验改进        | `feature/12-workspace-file-list`   |
| `fix`      | Bug 修复或错误行为修正        | `fix/18-storage-selection-sync`    |
| `tech`     | 技术任务、重构、工程化、测试、CI、维护 | `tech/24-agent-loop-refactor`      |
| `docs`     | 文档、注释、示例、说明更新        | `docs/30-update-contributing`      |
| `research` | 调研、PoC、实验性验证或方案比较    | `research/36-local-file-access`    |
| `chore`    | 依赖更新、配置清理、非功能性维护     | `chore/42-update-dev-dependencies` |

如果不确定属于哪一类，优先使用：

```text
tech/<issue-number>-<short-name>
```

### 分支命名示例

推荐：

```text
feature/15-agent-chat-panel
fix/21-api-health-check-error
tech/24-agent-loop-refactor
docs/30-update-contributing
research/36-cloud-sync-strategy
chore/42-update-github-templates
```

不推荐：

```text
new-feature
fix-bug
jojo-test
修改前端
agent_loop_refactor
feature/workspace file list
```

原因：

* 没有关联 Issue 编号。
* 语义过于模糊。
* 使用了中文、空格或下划线。
* 无法判断变更类型。
* 后续难以追踪到具体任务。

### Issue 编号使用规则

原则上，每个开发分支都应包含对应 Issue 编号。

如果是非常小的文档修正或临时验证，暂时没有 Issue，也可以使用：

```text
docs/minor-readme-fix
chore/local-dev-check
```

但只要变更会影响功能、架构、配置、依赖、测试或协作流程，就应先创建 Issue，再创建分支。

### 分支范围规则

一个分支应尽量只解决一个明确问题。不要在同一个分支里混入多个无关改动。

适合放在同一个分支的情况：

* 同一个 Issue 下的实现、测试和必要文档更新。
* 同一个 Bug 修复所需的代码和测试。
* 同一个功能所需的前端、后端接口和说明文档，但范围必须可控。

不适合放在同一个分支的情况：

* 同时重构 Agent Loop 又修改 UI。
* 同时更新依赖又实现新功能。
* 同时修 Bug、格式化全项目代码和调整架构。
* 为了顺手处理，把多个无关问题放进同一个 PR。

如果开发过程中发现新的问题，应优先创建新的 Issue 和分支，而不是不断扩大当前分支范围。

### 分支同步规则

开发过程中，如果 `develop` 有较多更新，应及时同步，避免 PR 产生大量冲突：

```bash
git checkout develop
git pull origin develop
git checkout tech/24-agent-loop-refactor
git merge develop
```

如果团队熟悉 rebase，也可以使用 rebase：

```bash
git checkout tech/24-agent-loop-refactor
git fetch origin
git rebase origin/develop
```

但应避免对已经多人协作的远程分支随意 force push。

### Release 分支规则

当某个 Milestone 的核心 Issue 基本完成，并准备进入 Demo、测试或发布冻结阶段时，可以从 `develop` 创建 release 分支。

命名格式：

```text
release/v<major>.<minor>
```

示例：

```text
release/v0.1
release/v0.2
release/v1.0
```

创建方式：

```bash
git checkout develop
git pull origin develop
git checkout -b release/v0.1
git push origin release/v0.1
```

Release 分支创建后，原则上只允许合入：

* Bug 修复。
* 文档修正。
* 配置修正。
* 发布相关修改。
* 不改变版本范围的小调整。

Release 分支不应继续合入：

* 新功能。
* 大规模重构。
* 技术选型变化。
* 与当前版本目标无关的实验性代码。

发布完成后，应将 release 分支合并到 `main`，并在 `main` 上创建 tag。

同时，release 分支上的必要修复应同步回 `develop`，避免发布修复在后续开发中丢失。

发布流程：

```text
develop → release/vX.Y
release/vX.Y → main
main → tag vX.Y.Z
release/vX.Y → develop
```

### Hotfix 分支规则

如果 `main` 上已经发布的版本出现紧急问题，可以从 `main` 创建 hotfix 分支。

命名格式：

```text
hotfix/v<major>.<minor>.<patch>
```

示例：

```text
hotfix/v0.1.1
hotfix/v1.0.1
```

流程：

```text
main → hotfix/vX.Y.Z
hotfix/vX.Y.Z → main
main → tag vX.Y.Z
hotfix/vX.Y.Z → develop
```

Hotfix 只用于修复已发布版本中的紧急问题，不应用于普通功能开发、重构或实验性修改。

### Tag 规则

正式标记一个版本时，使用 Git tag。

命名格式：

```text
v<major>.<minor>.<patch>
```

示例：

```text
v0.1.0
v0.1.1
v0.2.0
v1.0.0
```

Tag 应对应 `main` 上的稳定提交，不用于临时开发状态。

创建 tag 前应确认：

* 对应 Milestone 的核心任务已经完成。
* 关键启动流程可以运行。
* 必要文档已经更新。
* `CHANGELOG.md` 已整理对应版本记录。
* release 分支上的必要修复已经同步回 `develop`。

### 分支删除规则

PR 合并后，应删除对应短期任务分支，避免长期堆积无用分支。

可以在 GitHub PR 页面点击删除，也可以使用命令：

```bash
git branch -d tech/24-agent-loop-refactor
git push origin --delete tech/24-agent-loop-refactor
```

长期保留的分支应尽量少。除 `main`、`develop` 和必要的 `release/*` 分支外，不建议随意创建长期分支。确实需要长期分支时，应在团队内说明用途和维护方式。

## 提交规范

提交信息用于说明每一次代码变更的目的。清晰的提交信息可以帮助团队理解变更历史、定位问题、回滚修改和整理版本记录。

### 提交信息格式

推荐使用以下格式：

```text
<Type>: <Summary>
```

其中：

* `<Type>` 表示提交类型。
* `<Summary>` 用一句简短英文描述本次提交做了什么。
* `Type` 首字母大写。
* `Summary` 使用英文动词开头，尽量保持简洁。
* 结尾不需要句号。

示例：

```text
Feat: Add workspace file list panel
Fix: Resolve storage selection sync issue
Docs: Update contributing workflow
Refactor: Simplify agent loop state handling
Test: Add workspace root API tests
Chore: Update GitHub issue templates
```

### 推荐 Type

| Type       | 用途                            |
| ---------- | ----------------------------- |
| `Feat`     | 新增用户可见功能或能力                   |
| `Fix`      | 修复 Bug 或错误行为                  |
| `Docs`     | 文档、注释、示例或说明更新                 |
| `Refactor` | 不改变外部行为的代码结构调整                |
| `Test`     | 新增或更新测试                       |
| `Chore`    | 依赖、配置、模板、维护类改动                |
| `Build`    | 构建系统、打包流程、依赖构建相关改动            |
| `CI`       | GitHub Actions、自动化检查、持续集成相关改动 |
| `Style`    | 代码格式、排版、lint 自动修复，不改变逻辑       |
| `Perf`     | 性能优化                          |
| `Research` | 调研、PoC、实验验证相关提交               |
| `Revert`   | 回滚之前的提交                       |

### Type 选择规则

常见选择方式：

* 新增功能：使用 `Feat`。
* 修复错误：使用 `Fix`。
* 修改 README、CONTRIBUTING、ARCHITECTURE、CHANGELOG：使用 `Docs`。
* 调整内部结构但不改变功能：使用 `Refactor`。
* 添加或修改测试：使用 `Test`。
* 修改 GitHub 模板、开发配置、依赖版本：使用 `Chore`。
* 修改打包、构建、前端 build 配置：使用 `Build`。
* 修改 GitHub Actions 或 CI 流程：使用 `CI`。
* 只做格式化或 lint 修复：使用 `Style`。
* 做实验性验证或调研代码：使用 `Research`。

如果一个提交同时涉及多个类型，应优先选择最能代表主要目的的 Type。
如果变更范围过大，说明应该拆成多个提交。

### Summary 编写规则

`Summary` 应该说明“做了什么”，而不是只写笼统词语。

推荐：

```text
Feat: Add agent chat panel
Fix: Handle missing workspace root
Docs: Document release branch workflow
Refactor: Split runner strategy logic
Test: Add agent loop state transition tests
CI: Add minimal pull request checks
```

不推荐：

```text
update
fix
test
wip
change stuff
Docs
修改文档
临时提交
```

原因：

* 看不出具体改了什么。
* 无法判断影响范围。
* 不利于后续查找、回滚和整理 CHANGELOG。

### 提交语言

提交信息推荐使用英文，保持和 GitHub、PR、CHANGELOG 的常见格式一致。

Issue、PR 描述和文档内容可以使用中文。Commit message 建议使用英文，格式更统一，也方便后续工具解析。

### 提交范围规则

一次提交应聚焦一个明确变更。避免把格式化、重构和功能改动混在同一个提交里。

推荐做法：

* 功能实现单独提交。
* Bug 修复单独提交。
* 测试补充单独提交。
* 文档更新单独提交。
* 纯格式化或依赖更新单独提交。
* 大规模重构应尽量拆成多个可理解的提交。

示例：

```text
Feat: Add workspace root API
Test: Add workspace root API tests
Docs: Update workspace documentation
```

不推荐：

```text
Feat: Add workspace root API and refactor agent and update docs and fix lint
```

### 临时提交规则

开发过程中可以出现临时提交，例如：

```text
Chore: Save intermediate agent loop refactor
```

但在打开 PR 前，应尽量整理提交，让提交历史更容易理解。

如果暂时不整理提交，也必须确保：

* PR 标题清楚。
* PR 描述完整。
* PR 中说明主要变更和验证方式。
* 没有混入无关改动。

### 回滚提交规则

如果需要回滚某个提交，使用 `Revert` 类型。

示例：

```text
Revert: Revert agent loop state refactor
```

回滚提交应在 PR 或 commit body 中说明：

* 回滚哪个变更。
* 为什么需要回滚。
* 是否有后续修复计划。

### 提交与 Issue 的关系

Commit message 不强制包含 Issue 编号，因为 PR 会负责关联 Issue。

如果某个提交需要直接说明关联 Issue，可以在提交正文中补充：

```text
Related to #123
```

但常规情况下，Issue 关联应写在 PR 描述中，例如：

```text
Closes #123
```

## Pull Request 要求

PR 应使用 `.github/PULL_REQUEST_TEMPLATE.md` 并说明：

* 本次变更解决什么问题。
* 关联哪个 Issue。
* 影响哪些模块。
* 运行了哪些测试或手动验证。
* 是否存在迁移、兼容性、性能、安全或发布风险。

PR 描述中应使用下面任意一种方式关联 Issue：

```text
Closes #123
Fixes #123
Related to #123
```

其中：

* `Closes` / `Fixes` 适用于 PR 合并后 Issue 可以关闭的情况。
* `Related to` 适用于 PR 只完成 Issue 的一部分，或只是相关改动。

评审前请确认：

* 代码范围与 Issue 或 PR 目标一致。
* 行为变化已更新文档或示例。
* 关键路径有测试或明确的手动验证说明。
* 没有提交密钥、令牌、私有路径或无关生成文件。
* 如果没有运行某项测试，已经说明原因和剩余风险。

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

推荐检查方式：

| 变更范围                 | 推荐验证                                               |
| -------------------- | -------------------------------------------------- |
| Python / Agent / API | `uv run pytest`、`uv run ruff check .`              |
| Web UI               | `cd web && npm run build`、`cd web && npm run test` |
| 文档                   | 检查链接、命令、路径和示例是否仍然准确                                |
| 配置 / 启动流程            | 至少完成一次本地启动验证                                       |
| 架构 / 重构              | 补充相关测试或提供明确的手动验证说明                                 |

如果没有运行某项测试，需要在 PR 中说明原因和剩余风险。

## 文档维护

* `README.md` 面向项目入口、安装和启动。
* `CONTRIBUTING.md` 面向团队协作方式。
* `ARCHITECTURE.md` 面向系统结构和设计索引。
* `CHANGELOG.md` 记录版本变化。
* `docs/` 存放更细的设计、排障和专项说明。

涉及以下内容的变更，应同步更新相关文档：

* 用户行为。
* 启动方式。
* 配置方式。
* API 或 CLI 使用方式。
* 架构边界。
* 模块职责。
* 版本规划。
* 开发流程。

文档更新也应通过 Issue 和 PR 进行，除非只是极小的错别字或格式修正。
