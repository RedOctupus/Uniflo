# Skill Selection Router Fairness Follow-up

## Background

`004-skill-selection-and-run-binding` 修复了真实 LLM plan 在 `local_life` 场景下无法自动绑定 `skills/default/meituan-travel` 的阻塞问题，使 `003-approved-plan-execution-bridge` 可以在不手工设置 `run.second_level_skill_id` 的情况下继续执行。

这次修复同时暴露出一个更深层的问题：当前 skill selection 仍然依赖显式路由启发式和平台规则。它现在能工作，但还不是最终期望的“完全公平、仅基于需求与能力声明进行选择”的形式。

## Problem Statement

当前实现不是把 `skills/default/meituan-travel` 直接写死成唯一输出，但选择结果仍然受平台预设影响。更准确地说，系统当前是：

- 按需求选择
- 但选择器内部带有平台特判

而不是：

- 完全按需求和 skill 能力声明公平选择

## Where The Current Bias Comes From

问题不是抽象层面的，而是来自具体代码位置。

### 1. Platform-specific domain scoring

文件：
[modules/business_logic/services/skill_router.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/business_logic/services/skill_router.py:34)

当前 `_score_manifest(...)` 中包含显式平台加分逻辑：

- `domain == "local_life" and manifest_platform == "meituan"` 时直接加分
- `domain == "shopping" and manifest_platform == "taobao"` 时直接加分
- `domain == "travel"` 时对部分平台直接加分

这意味着路由器不是纯粹根据 skill 声明的能力来评分，而是先天知道某些平台更适合某些 domain。

### 2. Platform-specific supported-needs expansion

文件：
[modules/business_logic/services/skill_router.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/business_logic/services/skill_router.py:99)

当前 `_supported_needs(...)` 中包含显式平台能力映射：

- `platform == "meituan"` 时，直接把 skill 视为支持：
  - `hotel`
  - `attraction`
  - `food`
  - `leisure`
  - `shop`
  - `product`
- `platform == "taobao"` 时直接支持 `product`
- `platform == "weather"` 时直接支持 `forecast`
- `platform == "ctrip"` 时直接支持 `hotel` / `attraction`

这意味着 candidate 的可覆盖范围，不完全来自 manifest 自身声明，而部分来自代码中对平台的预设知识。

### 3. Selector gating depends on router-produced supported scope

文件：
[modules/business_logic/services/run_skill_selector.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/business_logic/services/run_skill_selector.py:109)

当前 `select_for_input(...)` 会在路由后继续使用 `_covers_requested_scope(...)` 做单 skill 覆盖判定：

- 如果 candidate 的 `supported_needs` 不能覆盖 `selection_input.resource_needs`
- 就返回 `unsupported_for_execution`

而 `supported_needs` 本身又是由 `SkillRouterService._supported_needs(...)` 生成的，所以这里虽然不是硬编码 `meituan-travel`，但依然继承了平台预设能力模型。

### 4. Current successful meituan selection still depends on platform heuristics

文件：
[skills/default/meituan-travel/manifest.json](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/skills/default/meituan-travel/manifest.json:1)

`meituan-travel` 当前能在真实场景下成功命中，一部分当然来自它的 manifest：

- `platform = "meituan"`
- `category = "food"`
- `workflow_compatible = true`
- `status = "active"`

但另一部分来自 `skill_router.py` 中对 `meituan` 平台的显式 domain 加分和 supported-needs 扩展。
因此，当前命中并不是“只由 manifest capability metadata 自然导出”的结果。

## Why This Matters

这种实现有几个问题：

1. 可扩展性差
   新增同域 skill 时，往往需要继续往路由器里补平台规则，而不是仅通过 manifest 或 capability metadata 生效。

2. 公平性不足
   如果未来存在多个能满足 `local_life` / `food` / `product` 的 skill，当前规则会天然偏向 `meituan`，即使其他 skill 的能力声明同样成立。

3. 解释性不彻底
   当前 selection success/failure 虽然已有 event 和 audit，但选择原因仍部分依赖代码中的隐式平台知识，而不是完全由显式能力模型驱动。

4. 维护成本高
   每新增一个平台，就可能继续向 `skill_router.py` 追加平台分支，选择器会逐渐退化成平台白名单逻辑。

## Current Acceptability

在当前 P1 阶段，这种实现是可接受的，原因是：

1. 它已经修复真实场景阻塞。
2. 它没有破坏 `001` / `002` / `003` / `004` 已建立的 shared contracts 和 execution bridge。
3. 它让“真实 planner -> 自动 skill 绑定 -> approve -> 真实执行”这条主链已经可用。

因此，这个问题应被记录为后续架构改进项，而不是要求在当前修复中继续扩 scope。

## Target State

后续目标应是把 skill selection 改进为更公平的能力驱动模式：

1. 选择器不应依赖平台预设加分。
2. 选择器不应在代码里维护平台到资源类型的显式映射表。
3. 候选 skill 的可覆盖能力应优先来自 skill manifest / capability metadata / declared contracts。
4. 相同需求下，多个 skill 应基于统一评分与能力覆盖规则参与竞争，而不是先天偏向某个平台。
5. `meituan-travel` 是否命中，应该由它声明“自己支持哪些需求”，而不是因为代码知道“meituan 应该支持什么”。

## Recommended Follow-up Direction

后续切片可以沿以下方向改进：

1. 在 manifest 中引入明确、结构化的能力声明字段。
   例如：
   - `supported_domains`
   - `supported_resources`
   - `supported_intents`
   - `executable_modes`

2. 让 `SkillRouterService` 从 manifest capability metadata 构建候选，而不是从 `platform` 名称推断能力。

3. 把当前平台特判逐步下沉为迁移兼容层。
   即：
   - 短期允许旧 manifest 没有能力声明时做 fallback 推断
   - 长期删除平台硬编码规则

4. 增加公平性回归测试。
   至少覆盖：
   - 两个同域 skill 同时存在时不会固定命中 `meituan-travel`
   - 同等能力下会进入 ambiguity 或统一评分排序
   - 去掉平台预设后，真实 `meituan-travel` 仍能靠 manifest 能力声明命中

## Suggested Acceptance Criteria For Future Slice

后续专门处理该问题的切片，至少应满足：

1. `SkillRouterService` 不再依赖 `platform == "meituan"`、`platform == "taobao"` 等显式能力映射来决定支持范围。
2. `meituan-travel`、其他本地 skill、未来新增 skill 都通过统一 capability schema 暴露可覆盖需求。
3. 当仓库中存在多个同域 skill 时，selector 的结果能体现公平排序或明确 ambiguity，而不是平台预设优先。
4. 真实场景验证仍能通过：
   - 真实 planner -> 自动选择 skill -> approve -> 执行成功
5. 现有 `003` / `004` 事件、审计、隐私和兼容面不回归。

## Non-goals For Current Work

以下内容不属于当前修复范围：

1. 完整重做 `004` 的 selector architecture
2. 去掉所有平台启发式规则
3. 为所有现有和未来 skill 补齐完整 capability schema
4. 实现多 skill 公平编排或 skill graph 组装

## Status

当前状态建议标记为：

- Functional status: resolved for current real scenario
- Architecture status: follow-up required
- Priority: medium
- Scope owner: post-`004` routing fairness improvement
