# Skill Routing Residual Hardcoding Follow-up

## Background

`005-skill-capability-driven-routing` 已经把 skill selection 的主路径从平台特判推进到了以 manifest capability metadata 为主的路由模型。

这意味着以下问题已经被收缩：

1. 主评分路径不再对 `meituan`、`taobao`、`weather`、`ctrip` 等平台做直接 domain 加分。
2. 主支持范围推导不再把平台名当作主要能力来源。
3. `meituan-travel` 的真实命中已改为依赖 manifest 中显式声明的 capability metadata。

但这并不意味着路由层已经完全无硬编码。当前实现仍保留若干兼容性和策略性硬编码，它们短期可接受，但长期仍会影响可扩展性、可解释性和治理性。

## Problem Statement

当前 skill routing 中仍存在三类残余硬编码：

1. **兼容层硬编码**
   为支持旧 manifest 或旧 skill 资产，代码仍会根据历史字段或文本内容推断 capability。

2. **排序策略硬编码**
   为了保持当前真实链路稳定，代码中仍写死了 source class 优先级和部分 tie-break 规则。

3. **评分与阈值硬编码**
   路由分值权重、最小匹配分数、歧义阈值等仍直接写在代码中，而不是外部化或显式治理。

## Where The Remaining Hardcoding Lives

### 1. Legacy manifest fallback inference

文件：  
[modules/business_logic/services/skill_router.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/business_logic/services/skill_router.py:123)

当前 `_profile_from_legacy_manifest(...)` 仍包含基于旧字段和文本的能力推断逻辑，例如：

- `platform == "weather"` 推断 `weather/forecast`
- 文本包含 `travel` 推断 `travel` 与 `hotel/attraction/content`
- 文本包含 `local` / `leisure` 推断 `local_life/leisure`
- 文本包含 `restaurant` / `food` 推断 `food`
- 文本包含 `product` / `deal` / `shop` 推断 `product/shop`
- 某些 `category` 会被映射成默认 `domain`

这些规则不再是主逻辑的中心，但它们仍然是兼容层中的手工知识。

### 2. Source type tie-break ranking

文件：  
[modules/business_logic/services/skill_router.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/business_logic/services/skill_router.py:91)

当前 `_source_rank(...)` 对 source class 做了固定排序：

- `local_default`
- `local_factory`
- `github`
- 其他

这不是平台硬编码，但它仍然是写死在代码中的优先级策略。

### 3. Required executable mode constant

文件：  
[modules/business_logic/services/skill_router.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/business_logic/services/skill_router.py:25)

当前仍存在：

- `REQUIRED_EXECUTABLE_MODE = "single_skill_run"`

并且只有包含这个 mode 的 skill 才会被当前主链视为显式 executable。

这使得 `executable_modes` 虽然已进入 schema，但实际消费仍只识别一个硬编码模式。

### 4. Score weights and thresholds

文件：  
[modules/business_logic/services/skill_router.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/business_logic/services/skill_router.py:197)  
[modules/business_logic/services/run_skill_selector.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/business_logic/services/run_skill_selector.py:25)

当前仍直接写死：

- domain match 加分
- resource coverage ratio 权重
- full coverage bonus
- executable / workflow compatibility / declared capability bonus
- 文本匹配弱提示分值
- `MIN_MATCH_SCORE`
- `AMBIGUITY_DELTA`
- `MAX_CANDIDATE_SUMMARIES`

这些常量可工作，但缺少统一治理和外部可见性。

### 5. Legacy list-shaped capability coercion

文件：  
[modules/data_ingest/skill_registry/models.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/data_ingest/skill_registry/models.py:46)

当前 `_coerce_legacy_capabilities(...)` 仍会把旧的列表型 `capabilities` 自动转换成新结构，并默认补：

- `executable_modes = ["single_skill_run"]`

这也是兼容性硬编码的一部分。

## Why This Matters

这些残余硬编码虽然已经比 `004` 时期的平台主路径特判轻得多，但仍有几个风险：

1. **新增 skill 的可预测性仍不完全由 manifest 决定**
   新 skill 若能力声明不完整，行为仍会被兼容层或 source rank 影响。

2. **排序策略的治理性仍不足**
   现在的 tie-break 规则存在，但它们主要存在于代码中，缺少独立治理和清晰说明。

3. **未来扩展多执行模式会受限**
   `executable_modes` 已有结构，但真正消费仍只认 `single_skill_run`。

4. **调参与回归成本会持续增加**
   打分权重和阈值都在代码里，未来迭代时很难判断哪些是产品规则、哪些只是历史实现细节。

## Current Acceptability

当前状态仍可接受，原因是：

1. `005` 已经把最关键的平台偏置从主路径移除。
2. 当前兼容层保证了 `003` / `004` 主链和历史 skill 资产不回归。
3. 真实场景已能通过显式 capability metadata 命中并执行。

因此，这些问题更适合作为下一轮架构治理项，而不是要求在 `005` 内继续扩 scope。

## Recommended Follow-up Direction

后续可以按下面顺序继续收缩硬编码：

1. **先治理 legacy fallback**
   逐步减少 `_profile_from_legacy_manifest(...)` 中的启发式推断，把更多能力声明收回 manifest。

2. **再治理旧 capability coercion**
   完成仓库内 manifest 迁移后，缩小或删除列表型 `capabilities` 自动转换逻辑。

3. **把排序策略显式化**
   将 source rank、歧义阈值、最小命中分数等整理成可审计的 routing policy。

4. **扩展 executable mode 治理**
   在真正支持更多执行模式前，不要继续堆字符串常量；应先定义模式语义和消费边界。

## Suggested Acceptance Criteria For Future Slice

后续专门处理该问题的切片，至少应满足：

1. Legacy fallback 规则进一步减少，新增 skill 的行为主要由 manifest 显式能力声明决定。
2. 列表型 `capabilities` 不再依赖长期兼容转换。
3. 排序与阈值策略形成统一的、可解释的 routing policy，而不是散落在 router 和 selector 中。
4. 若引入新 `executable_modes`，必须有明确语义、消费方和回归测试，而不是只增加字符串。

## Non-goals For Current Work

以下内容不属于本 follow-up 当前要解决的范围：

1. 在本轮立即删除所有兼容层
2. 立即外部化全部分值与阈值
3. 立即引入多 skill pipeline 或新的 execution mode 消费链
4. 立即重做整个 selector architecture

## Status

当前状态建议标记为：

- Functional status: acceptable after `005`
- Architecture status: partially improved by `P2-11`; further routing-policy de-hardcoding still recommended
- Priority: medium
- Scope owner: post-`005` routing policy cleanup

## P2-11 Update

`P2-11` did not rewrite the skill router, but it moved dialog, tool argument,
skill input, provider config, acquisition verification input, trigger input, and
remote command placeholder mapping into a unified policy/evidence path. This
reduces pressure to add provider-specific city, phrase, and parameter rules to
routing or chat helpers.

Remaining routing-specific hardcoding in legacy manifest fallback, source
ranking, executable mode constants, and scoring thresholds is still a separate
follow-up and should not be conflated with P2-11.
