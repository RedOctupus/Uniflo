# 计划推导的临时权限 envelope

## 摘要

计划推导的临时权限 envelope 是一种面向 Agent 工具执行的动态权限机制。它在任务执行前根据 workflow plan 自动推导本次任务真正需要的权限范围，例如可读路径、可写路径、可调用工具、可访问网络域和敏感数据等级。执行过程中如果工具调用超出这个范围，系统才触发二次确认或拒绝。

`envelope` 原意是信封、封套。放在这里可以通俗理解成“给本次任务临时套上的权限边界袋”：袋子里是本次任务预计要用的资源，袋子外的操作不能悄悄发生。

该机制的目标不是默认放权，而是让权限从“全局配置”变成“由计划解释出来的本次任务边界”。

## 背景问题

Agent 工具权限如果只靠静态配置，会出现两类问题：

- 配置太窄：用户让 Agent 整理桌面或写回本地文档时，系统只能失败或让用户手动处理。
- 配置太宽：一旦开放本地目录、exec 或外部工具，Agent 可能在任务不需要时也拥有过大权限。

当前很多系统采用“工具级开关”或“目录级白名单”，但这不能表达本次任务的真实意图。例如用户只要求“把这份报告保存到桌面”，系统不应因此开放整个桌面的删除权限，也不应允许访问 Downloads 中所有文件。

计划推导的临时权限 envelope 试图解决这个差距：先从计划中识别需要的资源，再把它编译成可执行的临时策略。

## 跨领域相似机制

该机制与以下已有机制存在相似性：

- Zanzibar / ReBAC：根据关系和上下文判断资源访问权限。
- Kubernetes admission controller：请求进入系统前先由准入控制器校验。
- 操作系统权限弹窗：应用访问相机、文件夹或定位前需要用户授权。
- CI/CD job token：一次任务只拥有本 job 需要的临时权限。
- 数据库 transaction scope：事务边界内的操作被统一约束。

Uniflo 的差异化改进在于：权限边界不是用户手工逐项配置，也不是固定角色，而是从 Agent workflow plan 和任务意图推导出来，并在工具执行时与 trace、授权弹窗和快照机制联动。

## 核心机制

### 1. 计划解析

Agent 在执行前生成结构化计划。系统从计划中抽取资源意图：

```json
{
  "task": "把生成的 PDF 保存到桌面",
  "steps": [
    {
      "intent": "generate_pdf",
      "expected_output": "workspace/report.pdf"
    },
    {
      "intent": "apply_workspace_to_local",
      "target": "~/Desktop/report.pdf"
    }
  ]
}
```

计划不直接等于权限，但它提供了权限推导的依据。

### 2. 资源意图归一化

系统把计划中的自然语言资源转换成规范结构：

- 路径范围：workspace、Desktop、Documents、Library、指定文件。
- 操作类型：read、search、write、move、delete、exec、library_import。
- 工具集合：`file_manage`、`local_document_apply`、`library_import`、exec 等。
- 风险等级：普通、敏感、高危。
- 有效期：当前工具调用、当前步骤、当前会话。

### 3. envelope 生成

系统根据资源意图生成临时权限 envelope。

```json
{
  "envelope_id": "env_001",
  "scope": "current_task",
  "allow": [
    {
      "tool": "local_document_apply",
      "operation": "save_as",
      "path": "~/Desktop/report.pdf"
    }
  ],
  "deny": [
    {
      "path_pattern": "*.env",
      "reason": "secret"
    }
  ],
  "expires_at": "2026-05-20T12:30:00Z"
}
```

`deny` 必须优先。通俗说，即使计划想访问某个目录，如果里面碰到密钥、系统目录或真实 Library 存储，也不能被 envelope 放行。

### 4. 编译到工具访问策略

临时 envelope 被编译成运行时策略：

- `read_file`、`grep`、`glob` 获得计划允许的只读来源。
- `file_manage` 只允许 envelope 中列出的整理动作。
- `local_document_apply` 只允许指定 workspace 结果贴回指定本地目标。
- exec 必须独立授权，不从普通文件权限继承。
- Library 写入只能走 Library API，不允许普通文件工具直接写目录。

### 5. 运行时越界处理

如果执行中出现 envelope 外的操作，系统根据风险处理：

| 越界类型 | 处理 |
| --- | --- |
| 普通读搜越界 | 返回可请求授权 |
| 本地写改越界 | 弹出授权并要求快照 |
| exec 越界 | 弹出高危命令授权 |
| secret/system/library direct access | 直接拒绝，不可授权 |
| 计划未覆盖但用户明确追加 | 生成新的 envelope 版本 |

### 6. envelope 审计与失效

每个 envelope 都应写入 trace：

- 由哪个计划 step 推导。
- 放行了哪些工具和路径。
- 用户是否批准。
- 是否发生越界。
- 何时失效。

任务结束后 envelope 自动失效，避免临时权限变成长期隐式权限。

## Uniflo 中的落点

该机制可以与现有 Uniflo 能力结合：

- `ToolAccessPolicy`：作为 envelope 的执行层。
- session grant：承载用户批准后的临时授权。
- `file_manage` 和 `local_document_apply`：作为受控本地文件操作 broker。
- workspace search scope：只扩展 read/search，不扩展 write/manage/exec。
- Library：通过 `library_import`、`library_search` 等专用能力接入。
- trace/events：记录 envelope 生成、批准、越界和失效。

`broker` 原意是中介或经纪人。这里可以理解成“Agent 不直接摸用户文件，而是把请求交给 Uniflo 这个中介，由它检查、授权、快照和执行”。

## 与普通权限弹窗的区别

| 对比项 | 普通权限弹窗 | 计划推导 envelope |
| --- | --- | --- |
| 权限来源 | 用户点击或系统固定规则 | workflow plan 推导 |
| 粒度 | 应用级、目录级或工具级 | 任务级、步骤级、路径级、操作级 |
| 有效期 | 可能长期有效 | 默认临时失效 |
| 越界处理 | 通常再次弹窗或失败 | 根据 plan 差异、风险和 deny 规则处理 |
| 审计 | 记录授权结果 | 记录从计划到权限再到执行的链路 |

## 可量化指标

- 任务执行中权限越界次数。
- 用户重复授权次数。
- envelope 覆盖率：计划内操作占全部工具操作比例。
- 本地文件操作误授权率。
- 高危 exec 授权触发次数。
- 因权限不足导致任务失败的比例。

## 可作为权利要求的技术特征

- 一种从 Agent workflow plan 自动推导临时权限 envelope 的方法。
- 一种将自然语言计划中的资源意图归一化为路径、工具、操作和风险等级的方法。
- 一种把临时 envelope 编译到多工具访问策略的方法。
- 一种 envelope 越界时按风险等级触发授权、拒绝或计划修订的方法。
- 一种将 envelope 生成、批准、越界和失效写入 trace 的审计方法。

## 风险与边界

- 计划本身可能不完整，不能把计划当作绝对真实意图。
- 过细的 envelope 会导致频繁弹窗，需要支持批量操作和当前会话授权。
- exec 不能继承普通 envelope，否则会绕过受控文件工具。
- envelope 不是操作系统级沙箱，仍需要更底层的运行期拦截或 OS broker 做长期增强。

## 下一步原型

1. 在 workflow plan 中增加资源意图字段。
2. 为 `local_document_apply` 和 `file_manage` 生成最小 envelope。
3. 将 envelope 编译到 `ToolAccessPolicy` 和 session grant。
4. 在 trace 中记录 envelope 事件。
5. 用“保存到桌面”“整理 Downloads”“导入 Library”三个任务验证授权次数和安全边界。
