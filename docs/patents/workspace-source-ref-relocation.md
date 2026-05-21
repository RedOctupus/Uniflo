# 工作空间源文件引用的多锚点重定位与证据一致性校验

## 摘要

工作空间源文件引用的多锚点重定位与证据一致性校验，是一种面向 Agent 工作空间的源资料引用恢复机制。它解决的不是单纯“文件移动后还能找到路径”，而是“Agent 曾经引用的源文件和证据片段在文件移动、重命名或部分修改后，是否仍能被可靠定位和验证”。

该机制为每个源文件引用保存多个定位锚点，包括路径、工作区根、文件系统标识、内容 hash、片段 hash、语义签名和历史 run 信息。文件位置失效后，系统按多锚点候选匹配找回源文件，并进一步校验原先引用的证据片段是否仍然存在、是否被修改，最终将重定位过程写入 trace。

## 背景问题

Uniflo 的工作空间会保留对源文件、文件片段、读取结果和输出结论的引用。用户整理文件夹、移动资料、重命名项目目录或同步到另一台设备后，原始路径可能失效。

如果只保存路径，会出现以下问题：

- 文件移动后，任务工作空间无法继续引用原始资料。
- 文件名相同的多个候选文件可能被错误绑定。
- 文件虽然找回了，但原先引用的关键段落已经被修改。
- 历史结论继续引用已变化的证据，导致回答不可审计。
- 用户需要手工重新定位每个文件，复杂任务的上下文链断裂。

对 Agent 工作空间而言，恢复引用不应止步于“找到一个疑似文件”。系统还必须判断原来支撑结论的证据是否仍然有效。

## 跨领域相似机制

该机制与以下已有机制存在相似性：

- Windows Distributed Link Tracking：用于跟踪 shortcut 指向的文件在移动或重命名后的新位置。
- macOS security-scoped bookmarks / URL bookmarks：应用保存 bookmark data 后可解析回文件 URL，并用于沙盒访问。
- IPFS CID / content addressing：通过内容标识符引用内容，而不是引用路径。
- Obsidian 内部链接自动更新：在 vault 内移动或重命名文件时更新笔记链接。
- Zotero linked attachment base directory：通过相对路径和 base directory 缓解跨设备附件路径变化。
- 文件同步系统的 move/rename detection：识别同步目录中的移动或重命名，避免重新传输文件。

Uniflo 的差异化改进在于：重定位对象不是普通文件链接，而是 Agent 任务中的源证据引用。系统在恢复路径后，还要验证证据片段、更新引用状态，并影响后续回答是否还能继续把该证据作为事实来源。

## 核心机制

### 1. 多锚点源引用

每个 source ref 不只保存路径，而是保存多个可独立参与恢复的锚点。

示例：

```json
{
  "source_id": "src_123",
  "last_path": "docs/customer/interview.md",
  "workspace_root": "project_a",
  "file_system_anchor": {
    "kind": "platform_file_id",
    "value": "inode-or-bookmark-data"
  },
  "content_hash": "sha256:file...",
  "partial_hashes": [
    {
      "span_id": "span_001",
      "start_line": 12,
      "end_line": 18,
      "hash": "sha256:span..."
    }
  ],
  "semantic_signature": {
    "title": "客户访谈",
    "keywords": ["报价", "审批慢", "客户痛点"],
    "mime_type": "text/markdown"
  },
  "source_run_id": "run_001",
  "last_seen_at": "2026-05-18T10:30:00Z"
}
```

可用锚点包括：

- 原始路径和相对路径。
- 工作区根目录。
- macOS bookmark、Windows file id、POSIX inode 等平台文件标识。
- 文件级内容 hash。
- 片段级 hash。
- 文件名、大小、修改时间。
- 文档标题、关键词、MIME 类型、用户确认标签。
- 历史 run 和 trace event。

### 2. 分层重定位

当原路径失效时，系统按优先级尝试恢复：

| 层级 | 方法 | 说明 |
| --- | --- | --- |
| L1 | 平台文件标识 | 通过 OS bookmark、file id、inode 等恢复 |
| L2 | 工作区路径索引 | 在 workspace 内查找相同相对路径、移动记录或文件名 |
| L3 | 内容 hash | 查找完全相同内容的文件 |
| L4 | 片段 hash | 查找包含原证据片段的文件 |
| L5 | 元数据相似 | 基于文件名、大小、mtime、标题、关键词生成候选 |
| L6 | 用户确认 | 多候选或置信度不足时让用户选择 |

系统不应把低置信候选自动绑定为可信来源。重定位结果需要带置信度和匹配方法。

### 3. 证据一致性校验

重定位成功后，系统进一步校验证据状态：

| 状态 | 含义 | 后续处理 |
| --- | --- | --- |
| unchanged | 文件和证据片段均未变化 | 可继续作为事实来源 |
| file_changed_span_unchanged | 文件整体变化，但引用片段未变 | 可继续引用该片段，但记录文件已变 |
| span_changed | 找到文件，但引用片段变化 | 需要重新读取或标记为历史证据 |
| candidate_only | 找到候选但证据无法确认 | 需要用户确认或降级使用 |
| missing | 无法找到源文件 | 保留历史快照，禁止当作当前事实来源 |

这一步是 Uniflo 与普通文件链接恢复的关键区别：恢复路径不等于恢复证据。

### 4. 引用状态影响后续推理

源引用状态应影响 Agent 的上下文注入：

- `unchanged`：可作为当前事实来源。
- `file_changed_span_unchanged`：可引用片段，但应提示文件版本变化。
- `span_changed`：不能继续引用旧结论，必须重新读取或改写。
- `candidate_only`：只能作为待确认候选。
- `missing`：只能作为历史记录，不能支撑新的事实性回答。

### 5. Trace 记录

每次重定位都写入 trace。

示例：

```json
{
  "event": "source_ref_relocated",
  "source_id": "src_123",
  "old_path": "docs/customer/interview.md",
  "new_path": "archive/2026/interview.md",
  "match_method": "partial_hash",
  "confidence": 0.93,
  "evidence_status": "file_changed_span_unchanged",
  "affected_spans": ["span_001"],
  "requires_user_confirmation": false
}
```

这让用户和系统都能知道：源文件为什么被重绑定、是否可信、哪些结论受影响。

## Uniflo 中的落点

建议落点：

1. 在 workspace source ref 或 asset metadata 中加入多锚点字段。
2. 为文件浏览、文件读取和任务上下文确认生成 source ref。
3. 建立 workspace file index，记录路径、hash、mtime、size、标题和片段 hash。
4. 在上下文注入前检查 source ref 状态，失效时触发重定位。
5. 将重定位结果写入 trace，并影响最终回答的引用可信度。
6. 前端任务详情展示源文件状态：正常、已移动、片段未变、片段变化、缺失、待确认。

## 与普通文件链接恢复的区别

| 维度 | 普通文件链接恢复 | Uniflo 源文件引用重定位 |
| --- | --- | --- |
| 目标 | 找回文件路径 | 找回 Agent 引用的源证据 |
| 锚点 | 路径、文件 ID、shortcut metadata | 路径、平台 ID、内容 hash、片段 hash、语义签名、run trace |
| 校验粒度 | 文件级 | 文件级 + 证据片段级 |
| 失败处理 | 提示文件缺失或让用户定位 | 降级引用状态，阻止旧证据支撑新结论 |
| 审计 | 通常较弱 | 每次重定位写入 trace |
| Agent 影响 | 无 | 控制上下文注入和最终事实引用 |

## 可量化指标

原型验证时建议记录：

- 文件移动后的 source ref 自动恢复率。
- 多候选情况下的正确匹配率。
- 错误重绑定率。
- 证据片段一致性检测准确率。
- 用户手动重新定位次数下降比例。
- 因源文件移动导致的任务失败率下降比例。
- 找回文件但证据片段已变的检测比例。
- 历史回答中可追溯源引用的有效率。

## 可作为权利要求的技术特征

可考虑围绕以下组合特征撰写：

1. 为 Agent 工作空间中的源文件引用保存路径、平台文件标识、内容 hash、片段 hash、语义签名和历史 run 信息。
2. 当原始路径失效时，按平台标识、路径索引、内容 hash、片段 hash、元数据相似度和用户确认的顺序进行多锚点重定位。
3. 在找到候选文件后，对原始证据片段执行一致性校验。
4. 根据一致性校验结果将 source ref 标记为可用、文件变化但片段未变、片段变化、候选待确认或缺失。
5. 将 source ref 状态用于控制后续上下文注入和最终回答中的事实引用。
6. 将重定位方法、置信度、证据状态和受影响片段写入执行 trace。

## 风险与边界

- 内容 hash 会增加索引成本，大文件需要分块或懒计算。
- 文件重写后行号可能变化，片段 hash 需要支持模糊定位或上下文窗口。
- 语义相似匹配只能作为候选，不能直接作为高可信重绑定依据。
- 平台文件标识跨设备不一定可用，必须有跨设备 fallback。
- 用户没有权限访问新位置时，系统不能绕过权限恢复引用。
- 旧证据快照可能涉及隐私和存储策略，需要配置保留期限。

## 下一步原型

1. 先为 source ref 保存 `last_path`、`workspace_root`、`content_hash`、`span_hash` 和 `source_run_id`。
2. 在 workspace 内建立轻量 file index。
3. 支持路径失效时通过内容 hash 和片段 hash 找候选。
4. 将重定位结果写入 trace。
5. 在上下文注入时根据 source ref 状态决定是否可引用。
