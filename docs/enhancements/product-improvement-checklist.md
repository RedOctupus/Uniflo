# Uniflo MVP 产品优化清单

关联 issue：[OpenUniflo/Uniflo#15](https://github.com/OpenUniflo/Uniflo/issues/15)

状态：草稿

这份清单整理了从前端界面、代码层面和端到端体验检查中发现的产品缺口。范围聚焦在 MVP 对齐：让核心用户旅程清晰、连贯，并且如实呈现当前实现真正能做到什么。

## 产品原则

- Chat 是主要执行入口。它应该展示工作目录、绑定的 Flow 状态、执行进度、工具调用，以及可复用 Application 的保存提示，而不是要求用户理解内部 runs。
- Flow 是面向目标的工作空间。它围绕一个具体目标组织上下文、跨目录文件引用、计划、工作流执行、文件、runs 和结果。
- File Hub 是文件操作中心。本地文件、已接入云盘、搜索、资料库/导入、摘要和整理能力都应该汇聚在这里。
- Apps 管理可复用 Applications、二级 skill，以及外部应用或 skill 来源。Apps 应该区分本地 Applications 和外部市场条目。
- Runs 主要是工程和历史记录基础设施。它应该支持审计和追踪，但不应成为主要用户旅程。

## P0 核心旅程

### File Hub 能力整理

- [ ] 将文件摘要能力从独立的 Insights 页面移动到 File Hub，作为一等的 Summarize 标签页或操作。
- [ ] 将 Browse Files、Mounted Drives、Search、Library、Import Sources、Source Search 和 Organize 放在统一的 File Hub 信息架构下。
- [ ] 让文件操作可以组合：浏览 -> 选择文件 -> 摘要/搜索/导入/整理 -> 可选择将选中文件上下文发送到 Chat 或 Flow。
- [ ] 清晰展示本地根目录、挂载根目录、资料库文件和云盘文件的能力边界。
- [ ] 保留被 Chat、Flow 和生成的 Applications 使用过的文件来源信息。

### 云盘接入

- [ ] 优先接入 Google Drive，作为第一个云盘集成。
- [ ] 支持 Google OAuth 授权、token 状态、断开连接、文件浏览、文件搜索、元数据展示，以及导入/链接到 File Hub。
- [ ] 明确 MVP 阶段云盘文件是复制到本地 Library、按需流式读取，还是作为远程上下文引用。
- [ ] 在添加更多云盘前，先定义共享的 cloud-drive provider contract。
- [ ] 在 Google Drive 之后，基于同一 provider contract 接入 OneDrive。
- [ ] 在 Google Drive/OneDrive 之后，基于同一 provider contract 接入 Dropbox。
- [ ] 在 File Hub 中显式展示授权错误、token 过期、scope 缺失和 rate limit，而不是静默失败。
- [ ] 明确 MVP 中哪些操作只读，哪些操作允许修改远程文件。

### Chat ReAct 执行展示

- [ ] 在 Chat 中为复杂任务加入可见的执行时间线。
- [ ] 用面向用户的语言展示计划、工具调用、观察/结果、阻塞状态、重试和下一步推理。
- [ ] 保留详细 trace，但为普通用户提供摘要视图。
- [ ] 允许用户在 Chat 执行界面中暂停、取消、批准高风险操作，或调整计划。
- [ ] 复用现有 runs/trace/tool-call 数据，不额外发明一套执行后端。

### 二级 Skill / Application 保存闭环

- [ ] 在一次成功且可复用的任务完成后，在 Chat 中展示结构化卡片，询问是否将这次经验保存为 Application。
- [ ] 不要求用户为了从 Chat 保存二级 skill 而创建 Flow 工作空间。
- [ ] 保存卡片应包含建议名称、描述、触发场景、预期输入、预期输出、依赖、权限和来源 run。
- [ ] 支持“保存”、“继续在 Chat 中编辑”和“忽略”操作。
- [ ] 允许用户通过自然语言在 Chat 中修改 Application 提案。
- [ ] 保存来源元数据，使已保存的 Application 可以回指来源 chat run；如果适用，也可以回指来源 Flow 工作空间。
- [ ] 避免把 Flow 和二级 skill 设计成一对一关系。一个 Flow 可以使用多个 Applications，也可以产出零个、一个或多个 Applications。

## P1 产品连贯性

### Apps 管理

- [ ] Apps 管理聚焦在查看、删除、禁用、发布状态、来源元数据、依赖元数据和最近使用情况。
- [ ] 不要把 Apps 管理变成第二个 Flow 编辑器。
- [ ] 为 Application 迭代提供“在 Chat 中编辑”的入口。
- [ ] 区分本地 Applications、手动创建的二级 skills、资产索引中的 Applications 和外部市场条目。
- [ ] 确保资产索引中的二级 Applications 和 skill-management APIs 不展示互相矛盾的空状态。

### 第三方 Skill 安装

- [ ] 明确外部条目是真安装，还是工作空间书签。
- [ ] 如果当前只是书签，将 Install 改名为 Add to workspace 或 Bookmark。
- [ ] 如果需要真安装，补齐下载、校验、权限审查、本地写入、激活、更新、卸载和回滚流程。
- [ ] 将安装状态和发现/搜索状态分开展示。
- [ ] 在启用第三方 skill 前展示来源可信度、权限和依赖要求。

### Flow 工作空间整理

- [ ] 围绕用户旅程重排 Flow：目标 -> 上下文 -> 计划 -> 执行 -> 结果 -> 可复用 Application 候选。
- [ ] 将 Runs 保持为高级/历史视图，而不是进度解释的主入口。
- [ ] 将上下文确认和计划确认展示为明确状态。
- [ ] 允许一个 Flow plan 调用多个一级 skills、二级 Applications、MCP tools 和文件操作。
- [ ] 允许一个 Flow 从稳定子流程中产出多个可复用 Application 候选。

## P2 支撑产品界面

### 频道管理

- [ ] 增加频道管理页面。
- [ ] 展示可用频道、启用状态、缺失配置、登录/授权状态、允许的发送者/房间、最近错误和测试发送操作。
- [ ] 将频道特定的设置细节从主 Chat 页面中移出。
- [ ] 将定时任务投递设置和已配置频道关联起来。

### 定时任务

- [ ] 扩展 Scheduled Tasks，不只停留在列表/启用/删除/运行。
- [ ] 增加创建/编辑 schedule、投递目标、运行历史、失败原因、下次运行、上次运行、暂停/恢复和手动运行控制。
- [ ] 让周期性 Chat/Flow 任务说明它会使用哪些上下文和 Application。

### 设置

- [ ] 围绕运行时健康状态重组 Settings：模型/API keys、MCP、文件权限、云盘、频道、定时任务、存储、账号/DBMS 和安全。
- [ ] 标记哪些设置需要重启服务。
- [ ] 让 Chat 中的 API/model 健康状态和后端健康检查保持一致。
- [ ] 在相关产品界面展示转录配置和云盘授权健康状态，而不只是在设置里展示。

## P3 质量门槛

- [ ] 修复 Chat session recovery 和 Storage route mounting 的前端测试。
- [ ] 明确 full-repo Ruff 是硬性门槛，还是只作用于核心包和新增代码。
- [ ] 减少 aiohttp AppKey warnings，或明确接受它们作为当前阶段的已知状态。
- [ ] 为 Chat、Flow、File Hub、Apps、Settings 和 Scheduled Tasks 增加浏览器级 smoke checks。
- [ ] 为 Application 保存提示和外部 skill 安装语义增加回归检查。

## 待决策问题

- [ ] 云盘 MVP 深度：复制到本地 Library、远程引用，还是混合模式。
- [ ] 第三方市场语义：先做书签，还是先做真实安装。
- [ ] Application 编辑范围：MVP 只保留 Chat 编辑，之后再考虑结构化定义编辑器。
- [ ] Flow/Application 关系：保持多对多，避免一个 Flow 等于一个 Application。
- [ ] MVP 频道范围：哪些频道必须先支持从 UI 配置。

## MVP 验收标准

- [ ] 新用户可以理解五个主要界面：Chat、Flow、File Hub、Apps 和 Settings。
- [ ] 一个以文件为中心的任务可以从 File Hub 开始，使用本地或云盘文件，并继续进入 Chat 或 Flow，同时不丢失来源信息。
- [ ] 一个复杂 Chat 任务会展示足够的执行状态，让用户可以信任并干预 agent。
- [ ] 一个成功且可复用的任务可以从 Chat 保存为 Application，不需要创建 Flow 工作空间。
- [ ] 一个复杂 Flow 可以使用多个 skills/Applications/MCP tools，并产出可复用 Application 候选。
- [ ] Apps 不夸大第三方安装语义。
- [ ] 可以从 UI 检查频道和定时任务配置。
- [ ] 运行时健康状态和配置问题会出现在用户遇到问题的位置，而不只是在日志里。
