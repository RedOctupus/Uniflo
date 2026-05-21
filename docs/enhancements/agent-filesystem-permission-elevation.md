# Agent 文件系统权限与提权模型

## 摘要

本文完成 [#29](https://github.com/OpenUniflo/Uniflo/issues/29) 的研究结论：
Uniflo 需要为本地文件系统访问和权限提升建立一套一等公民的权限模型。

推荐方案是保持保守默认值。升级后默认不应扩大默认 workspace 之外的写入权限，
`exec` 也应继续限制在默认 workspace 内，除非单独的 shell 策略显式允许更宽
访问。外部目录能力应通过显式配置和会话级权限 grant 逐步开放。

## 当前限制点

当前行为分散在 runtime 工具注册、文件系统工具、shell 执行和 API 请求级 scope
override 中。

### 1. AgentLoop 硬编码 workspace 边界

`AgentLoop._register_default_tools()` 中设置了：

```python
enforce_workspace_boundary = True
```

这个值会让 `allowed_dir` 始终解析为默认 workspace，即使
`tools.restrict_to_workspace` 是 `false`。它还会把
`restrict_to_workspace=True` 传给 `ExecTool`。因此，当前配置字段已经不能准确描述
真实运行时行为。

### 2. 文件系统工具通过 `allowed_dir` 执行边界校验

`filesystem._resolve_path()` 会先解析相对路径，然后拒绝访问 `allowed_dir`、媒体目录
和额外只读目录之外的路径。`write_file`、`edit_file`、`list_dir`、`glob`、`grep`
和其他文件系统工具都依赖这个 resolver。

当外部路径被拒绝时，工具会返回普通错误文本，例如
`Error: Path ... is outside allowed directory ...`。这对人类可读，但不足以让前端或
runner 把失败转换成权限请求。

### 3. `file_manage` 继承同一边界

`file_manage` 已经具备可审计操作所需的基本形态：

- 针对 `mkdir`、`copy`、`move`、`delete` 和 `stat` 的 action-specific 行为
- 对高风险删除和覆盖操作返回确认块
- 在 workspace metadata 下记录审计日志

但它仍依赖 `_FsTool._resolve()`，因此不能管理边界之外的文件。它当前的确认流程解决
的是操作风险，而不是访问权限。

### 4. `exec` 有独立限制

`ExecTool` 执行自己的 shell 边界：

- 当 `restrict_to_workspace` 为 true 时，用户传入的 `working_dir` 不能逃出配置的
  workspace
- 命令中的绝对路径如果指向 working directory 或 media directory 之外会被拒绝
- 危险命令模式会被 shell guard 拦截
- `allow_exec_for_file_ops=false` 可以阻止常见的可变更文件系统的 shell 命令

这和文件 metadata 操作属于不同风险级别。文件系统 `full` 模式不能自动变成无限制
shell 访问。

### 5. API scoped storage roots 目前只支持读和搜索

当 chat request 选择非默认 `workspace_root_id` 或 `workspace_subpath` 时，API 会克隆
tool registry，并且只重新注册：

- `read_file`
- `list_dir`
- `glob`
- `grep`

随后它会禁用本次请求中的 `exec`。这是合理的保守第一版，但它没有为 selected
external roots 提供显式写入或管理权限的路径。

## 推荐模型

引入专门的 tool access policy，不要继续复用 `restrict_to_workspace`，也不要把
`allowed_dir=None` 当作宽权限的隐式 grant。

### 持久文件系统访问模式

- `workspace`：默认模式。工具只能在默认 agent workspace 内读、搜、写和管理文件；
  现有明确允许的只读目录，例如 media、library、builtin skills，在适用场景中继续保留。
- `browser_roots`：工具可以对已选择或已配置的 storage roots 做读和搜索。默认
  workspace 之外的写入和管理操作需要权限 grant。
- `full`：文件系统工具可以根据 tool policy 访问本机文件系统路径。该模式不授予
  unrestricted shell execution。

第一版实现应保持当前默认行为：缺省配置映射到 `workspace`。

### 权限类别

policy 应按操作建模，而不是只按目录建模：

- `read_search`：`read_file`、`list_dir`、`glob`、`grep`
- `write_edit`：`write_file`、`edit_file`、`notebook_edit`、
  `write_chinese_document`
- `manage`：`file_manage` 的 `mkdir`、`copy`、`move`、`delete` 和 `stat`
- `exec`：`ExecTool`

这种拆分允许 Uniflo 让 storage roots 可读，但不自动可写；也允许扩大文件工具能力，
同时不开放 shell execution。

### Shell 策略

`exec` 应拥有独立策略，例如：

- `workspace`：默认；shell 在默认 workspace 边界内运行
- `disabled_in_scoped_roots`：选择 storage root 时沿用当前 API 行为
- `elevated`：只有在针对命令、working directory 和路径 scope 的特定 grant 存在时
  才允许

不要让 `filesystem_access=full` 推导出 `exec_access=full`。

## 权限提升流程

权限提升应该由系统强制执行，而不是依赖 prompt 文本或自然语言 `ask_user` 回复。

### 权限请求结果

当工具因为路径或操作缺少权限而被阻止时，应该返回 runner 和 API 能识别的结构化结果：

```json
{
  "type": "permission_request",
  "request_id": "perm_...",
  "operation": "manage.move",
  "paths": [
    "/Users/example/Documents/source",
    "/Users/example/Documents/target"
  ],
  "required_scope": "external_manage",
  "risk": "Can move files outside the default agent workspace",
  "allowed_responses": ["allow_once", "allow_session", "deny"]
}
```

面向用户的文案可以本地化，但机器可读字段应保持稳定。

### Grant 结构

批准后的 grant 应包含：

- `grant_id`
- `session_key`
- 操作类别，例如 `write_edit` 或 `manage.move`
- 路径前缀或精确路径
- grant 类型：`once` 或 `session`
- 过期时间
- 一次性 grant 的消费时间
- 可选的来源 request id

第一版实现可以把 grant 存在 session metadata 中。如果后续产品需求要求 grant 在
server 重启后继续存在，再增加持久化 workspace metadata。

### 操作确认仍然独立

访问权限和操作确认是两个不同检查：

- 权限检查：这个 session 是否可以在默认 workspace 外操作？
- 确认检查：这个破坏性或覆盖性操作是否被批准？

对于外部 `delete`、recursive delete、overwrite 或大规模 move/copy，即使已经存在权限
grant，`file_manage` 也应继续要求现有高风险确认流程。

## API 和前端行为

API 应通过一等公民的 streaming event 或结构化 final payload 暴露权限请求。前端应展示
权限卡片，包含：

- 操作类型
- 明确的源路径和目标路径
- scope 与持续时间选项
- 风险文案
- `Allow once`、`Allow this session` 和 `Deny`

批准请求后，应使用已验证的 grant 恢复 pending operation。不能信任模型自己生成或复用
grant id；runner 或 tool registry 应负责注入或校验。

Settings 应把持久访问模式作为高级 runtime/security 设置暴露。默认文案应明确说明：
更宽的本地访问只适合可信本地部署。

## 推荐实现顺序

### Issue 1：`[Tech]: 引入工具访问策略并移除 workspace 边界硬编码`

- Type：`type: chore`
- Labels：`area: agent`、`area: runtime`、`area: backend`、
  `area: file-system`、`priority: P1`
- Size：`L`
- Estimate：`5`

验收标准：

- 默认行为仍是 workspace-only。
- `AgentLoop` 不再硬编码 `enforce_workspace_boundary = True`。
- policy 对象可以表达 `workspace`、`browser_roots` 和 `full`。
- read/search、write/edit、manage 和 exec 权限分别建模。
- Runtime status 返回有效访问策略。
- 现有 filesystem、API scoped-root 和 shell restriction 测试继续通过，或更新为断言新
  policy。

### Issue 2：`[Feature]: 支持文件系统操作缺权限时的用户提权请求`

- Type：`enhancement`
- Labels：`area: agent`、`area: runtime`、`area: frontend`、
  `area: backend`、`area: file-system`、`priority: P1`
- Size：`L`
- Estimate：`5`

验收标准：

- 文件系统和文件管理工具可以返回结构化 permission request。
- API 可以把 permission request 暴露给 Web UI。
- Web UI 可以选择允许一次、允许本会话或拒绝。
- 批准后的 grant 按 session、operation、paths 和 expiry 限定。
- 一次性 grant 使用后会被消费。
- 外部破坏性操作仍要求现有高风险确认流程。
- 权限批准和拒绝可审计。

暂不单独创建 `exec` hardening issue。只有前两个 issue 无法在 L 级范围内覆盖 shell
execution 风险时，再创建 `[Tech]: Harden external exec permission and audit policy`。

## 已考虑但不推荐的方案

### 把 `allowed_dir=None` 当作 full access

不推荐。这样很容易混淆“没有配置边界”和“用户授予了完整本地访问”。Full access 应显式
配置，并在 runtime status 和 settings 中可见。

### 用 `ask_user` 做权限提示

不推荐。自然语言确认不是安全边界。系统需要结构化请求、系统生成的 grant id、路径校验、
过期时间和审计能力。

### 在 browser-root scoped request 中重新启用 `exec`

不推荐作为默认行为。Browser roots 是 storage browsing 概念，不是 shell sandbox。
`exec` 需要单独 policy 和更强提示。

### 让 full filesystem access 隐含 full shell access

不推荐。文件工具可以直接校验路径和 action；shell 命令可以组合路径访问、网络访问、
环境访问和进程执行，更难审计。

## 风险

- 本地数据丢失：外部 delete、overwrite 和 recursive operation 可能影响真实用户文件。
- Prompt injection：从外部 roots 读取的文件可能影响模型；这和写权限是不同问题，但扩大
  读范围时也需要考虑。
- 远程暴露：如果 API 暴露到 localhost 之外，权限提示和持久 full access 的风险会显著
  增加。
- Token 泄露：shell execution 和宽文件读取默认不能暴露 secrets。
- 产品语言混淆：当前 "workspace" 同时指 storage root 和 task workspace。权限 UI 应明确
  使用 "default agent workspace" 和 "selected storage root"，不要依赖一个过载词。

## 研究结论

继续推进 policy-driven permission model 和 session-scoped elevation。默认保持保守，
文件系统操作和 shell execution 分开建模，并把 permission grant 作为结构化 runtime state，
而不是 chat text。第一步应先让当前边界显式化、可配置，再实现交互式提权 UI。
