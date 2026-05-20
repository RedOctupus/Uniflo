# Uniflo Patent Ideas

本文档用于沉淀 Uniflo 可进一步评估、检索和撰写专利交底书的机制创新点。这里的筛选标准不是“Agent/RAG 领域是否有人做过”，而是放到更宽的软件系统范围内比较同类功能，包括缓存、权限、审计、搜索排序、数据血缘、工作流引擎、IDE、CI/CD、数据库优化器和安全策略系统等。

表格中的“可专利化判断”不是法律结论，只是技术侧初筛。进入正式申请前，需要继续做现有技术检索、竞品比对和权利要求收窄。

## Ideas

| ID | 创新点 | 简单说明 | 跨领域相似机制 | Uniflo 需要突出的差异化改进 | 可专利化判断 | 文档 |
| --- | --- | --- | --- | --- | --- | --- |
| P-001 | 任务意图指纹式文件读取缓存 | 不是只记住“文件读过了”，而是记住“为了什么任务、从这个文件里找过什么信息”。 | HTTP Vary 缓存键、Bazel action cache、数据库 plan cache、IDE/代码索引缓存 | 缓存键包含任务目标、提取意图、输出形态、文件版本和 token 预算；缓存对象是面向任务的证据片段与摘要，而不是通用文件内容或普通 chunk | 优先推进 | [task-intent-file-read-cache.md](./task-intent-file-read-cache.md) |
| P-002 | 基于 trace 的自然语言声明证据闭环 | 回答里的每个重要事实都能回查到它来自哪个文件、工具结果、网页或用户输入。 | OpenLineage/DataHub 数据血缘、审计系统、RAG citation、论文引用检查 | 将最终回答中的事实声明逐项映射到 Agent 执行 trace，包括文件、工具、网页、用户输入和历史 run；无来源声明降级为推断或触发改写 | 可保留 | [nl-claim-trace-evidence-loop.md](./nl-claim-trace-evidence-loop.md) |
| P-003 | 计划推导的临时权限 envelope | 执行前先根据计划圈定本次能读什么、写什么、访问哪里，超出范围才再次确认。 | Zanzibar/ReBAC、Kubernetes admission controller、操作系统权限弹窗、工具调用确认 | 从 workflow plan 自动推导本次任务的临时权限边界，包括可读路径、可写路径、网络域、工具集合和数据敏感级别；运行时越界才二次确认 | 可保留 | [plan-derived-permission-envelope.md](./plan-derived-permission-envelope.md) |
| P-004 | Skill/Application 适用性反证机制 | 不只判断某个 Skill 像不像适用，还记录“哪些情况千万别用它”。 | Feature flag exclusion、搜索 negative boost、规则引擎、推荐系统负反馈 | 每个 Skill/Application 维护 `not_applicable_when`；路由同时计算正向匹配和反证，失败 trace 可自动沉淀反证条件 | 优先推进 | [skill-applicability-counterevidence.md](./skill-applicability-counterevidence.md) |
| P-005 | 工具结果可信等级控制后续推理 | 工具返回的结果如果不完整、过期或来源弱，后续回答就不能把它当成铁证。 | Great Expectations 数据校验、OpenTelemetry span attributes、Sentry breadcrumbs、输出 guardrail | 工具结果的完整度、新鲜度、权威性和可恢复性直接控制其在后续上下文中的可用等级，低等级结果不能支撑最终事实声明 | 可保留 | [tool-result-trust-gating.md](./tool-result-trust-gating.md) |
| P-006 | 工具参数确定性修复与 schema alias 沉淀 | 模型把工具参数名写错时，系统能安全地自动改正，并把常见错法记成别名规则。 | Kubernetes mutating admission、API schema coercion、Pydantic 校验重试、LLM structured output retry | 不只重试失败调用，而是在工具执行前确定性修复字段别名和结构差异，记录原参数/修复参数/置信度，并把高频修复沉淀为 schema alias | 中等 | 待补充 |
| P-007 | 证据优先上下文裁剪 | 上下文太长时优先保留能支撑结论的证据，而不是简单按时间或长度截断。 | 搜索 rerank、日志采样、上下文压缩、数据库优化器 | 按证据角色裁剪上下文；被裁掉的内容仅能作为摘要背景，不能再作为事实来源引用 | 偏弱，需收窄 | 待补充 |
| P-008 | 语义中间产物冻结与结论级 lineage | 多步骤任务中把关键中间结论冻结成版本，最终结果能追溯到每一步结论。 | Git、DVC、Bazel artifact cache、workflow checkpoint | 冻结的对象不是普通文件快照，而是多工具任务中的语义中间结论；最终答案可回溯到每个结论 snapshot 和派生关系 | 偏弱，需验证差异 | 待补充 |
| P-009 | 用户拒绝信号的 task-local 反向路由 | 用户在某个任务里拒绝过的资料或应用，系统下次在同类任务里少推荐它。 | 推荐系统 dislike、搜索 relevance feedback、Elastic negative boost | 拒绝信号绑定到当前 task workspace、任务类型和资产类型，带时间衰减，避免全局误伤用户偏好或资产排序 | 偏弱，作为产品优化 | 待补充 |
| P-010 | 自然语言承诺追踪与跨轮对账 | 模型说过“我接下来会做什么”后，系统把这句话变成待兑现事项，下一轮检查有没有完成。 | Todo、issue tracker、workflow task、Agent task list/checkpoint | 从模型自然语言回复中抽取“我将检查/生成/继续处理”的承诺项，并在下一轮或输出前强制对账完成状态 | 弱，需明显改进 | 待补充 |
| P-011 | Agent 编辑意图驱动的代码影响半径估计 | 改代码前先估计这次修改会影响哪些模块和测试，避免盲目全量测试或漏测。 | Bazel 依赖图、GitLab `rules:changes`、IDE call graph、测试选择系统 | 根据编辑意图、代码依赖、历史 trace 和实际 diff 动态选择验证集合，而不是静态依赖图或全量测试 | 弱，需更多差异 | 待补充 |
| P-012 | task workspace 内局部资产别名消歧 | 用户确认“这个方案文档”指的是哪一个后，当前任务里再说这个名字就自动指向同一份资料。 | 搜索 facet、最近使用、IDE symbol disambiguation、文件别名 | 用户一次消歧后，将自然语言别名绑定到当前 task workspace 的确认资产；后续只在该任务域内自动解析 | 弱，作为体验优化 | 待补充 |
| P-013 | 工作空间源文件引用的多锚点重定位与证据一致性校验 | 文件移动后，不只是找回文件，还要确认 Agent 之前引用的那段证据是否仍然存在、是否被修改。 | Windows Distributed Link Tracking、macOS security-scoped bookmarks、IPFS CID、Obsidian link update、Zotero linked attachments | 同时保存路径、平台文件标识、内容 hash、片段 hash、语义签名和 run trace；重定位后校验证据片段状态，并影响后续回答能否继续引用该来源 | 优先推进 | [workspace-source-ref-relocation.md](./workspace-source-ref-relocation.md) |

## 推荐优先级

优先进入交底书草稿的方向：

1. P-001 任务意图指纹式文件读取缓存。
2. P-004 Skill/Application 适用性反证机制。
3. P-003 计划推导的临时权限 envelope。
4. P-002 基于 trace 的自然语言声明证据闭环。
5. P-005 工具结果可信等级控制后续推理。
6. P-013 工作空间源文件引用的多锚点重定位与证据一致性校验。

其中 P-001 的优势最容易量化：减少重复文件读取、降低上下文 token 消耗、减少错误复用摘要，并保留读取原因和证据片段。

## 初始化状态

已初始化为独立交底草稿的优先方向：

- P-001：[任务意图指纹式文件读取缓存](./task-intent-file-read-cache.md)。
- P-002：[基于 trace 的自然语言声明证据闭环](./nl-claim-trace-evidence-loop.md)。
- P-003：[计划推导的临时权限 envelope](./plan-derived-permission-envelope.md)。
- P-004：[Skill/Application 适用性反证机制](./skill-applicability-counterevidence.md)。
- P-005：[工具结果可信等级控制后续推理](./tool-result-trust-gating.md)。
- P-013：[工作空间源文件引用的多锚点重定位与证据一致性校验](./workspace-source-ref-relocation.md)。

这里的 `/init` 按“初始化交底材料”处理：先把优先级靠前的想法补成可继续检索、评估和改写权利要求的技术草稿。正式申请前仍需要现有技术检索、竞品比对、可实施原型和律师侧权利要求收窄。
