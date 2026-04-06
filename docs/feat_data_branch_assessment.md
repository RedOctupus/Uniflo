# `feat/data` 分支评估

## 1. 评估范围

- 当前主分支基线：`dev0.0.1`
- 对比分支：`origin/feat/data`
- 评估目标：
  - 判断 `feat/data` 是否补充了原型所需功能
  - 判断其改动应归类为“可合并功能补充”还是“架构回退/平行分支能力”

## 2. 分支概况

### 2.1 提交概览

`origin/feat/data` 相对 `dev0.0.1` 只有两条直接提交：

- `30635262`
  - add Lark CLI integration and Introduced XhsMediaCrawlerTool for extracting data from Xiaohongshu.
- `fba2db8d`
  - fix: vendor MediaCrawler as plain files, drop broken gitlinks

### 2.2 总体判断

这个分支的有效主题不是“产品功能补齐”，而是：

- 引入 `Lark CLI` 工具
- 引入 `XhsMediaCrawlerTool`
- vendoring `third_party/MediaCrawler`
- 将仓库重新组织为旧 `backend/` 结构

因此它更像一个“数据接入增强 + 旧结构分支”，不是当前正式主线上的产品功能补充分支。

## 3. 实际新增能力

### 3.1 小红书抓取能力增强

分支新增：

- `backend/app/tool/xhs_mediacrawler_tool.py`
- `third_party/MediaCrawler/` 整体 vendored 代码

能力特点：

- 在 agent tool 层封装 `MediaCrawler`
- 支持 `detail` 和 `search` 两种模式
- 支持输出到 `json/jsonl/sqlite/excel/...`
- 返回新增输出文件路径和执行摘要

价值：

- 明显增强了小红书数据采集能力
- 对“跨平台公开数据接入”这个底层目标有帮助
- 对后续旅行规划、种草参考、内容抽取等场景有正向价值

限制：

- 这是 tool 级能力，不是稳定的业务接口
- 依赖本地 `uv`、浏览器登录、MediaCrawler 运行环境
- 输出仍偏“爬虫产物”，没有直接变成 `Uniflo` 当前主线的稳定结构化服务接口

### 3.2 飞书/Lark 工具接入

分支新增：

- `backend/app/tool/lark_cli_tool.py`

能力特点：

- 封装本机 `lark-cli`
- 支持消息、日历、文档、表格、任务等飞书能力
- 提供缺少 binary / 配置 / scope 时的错误提示

价值：

- 对企业协作、通知、文档同步、任务写回有帮助
- 适合作为 agent 可调用的外部协作工具

限制：

- 依赖用户本机手工完成 `lark-cli` 初始化与授权
- 不属于原型中当前最核心的功能缺口
- 更偏“外部协作集成”，不是“产品核心闭环”

## 4. 对原型缺口的覆盖情况

下表按我们此前识别出的关键缺口判断 `feat/data` 是否有补充。

| 缺口 | `feat/data` 是否补充 | 说明 |
|---|---|---|
| 对话后保存为应用 | 否 | 没有 workflow template 保存能力 |
| 我的应用 / 我的技能 | 否 | 无用户资产层 |
| 市场浏览 / 安装 / 发布 | 否 | 无市场实体和 API |
| 后台长期任务 | 否 | 无 scheduler / task management |
| 轨迹列表与详情查询层 | 否 | 没有新增面向前端的 trace query API |
| 设置页管理功能 | 否 | 无导出/清理/状态页管理接口 |
| 数据接入能力 | 是 | 主要补强点，尤其是小红书抓取 |
| 外部办公协作接入 | 是 | Lark CLI 是新能力 |

结论：

- `feat/data` 对原型闭环的帮助很有限。
- 它补的是“数据采集工具能力”，不是“产品层功能缺口”。

## 5. 与当前主线的关系判断

### 5.1 正向价值

- 小红书抓取能力值得参考
- `MediaCrawler` 的接入方式可作为数据接入模块的候选实现
- `LarkCliTool` 可作为未来“通知/同步/协作输出”方向的补充能力

### 5.2 风险与问题

- 分支把当前仓库重新组织回 `backend/` 结构，和主线模块化架构冲突较大
- 当前主线强调：
  - `apps/`
  - `modules/`
  - `shared/`
  - `modules/frontend_client/web`
- `feat/data` 反而删除这些正式结构，回到旧 layout
- 前端不是增强，反而退回到最小联调页
- 没有保留当前主线已有的正式前端页和 API 结构演进成果

结论：

- 不适合整体合并
- 适合做“能力摘取”

## 6. 建议的处理方式

### 建议 1：不要把 `feat/data` 视为产品主线候选

原因：

- 它没有补齐原型所需产品闭环
- 它会把当前主线架构拉回旧结构
- 它会丢失当前已形成的模块化落点和前端迁移成果

### 建议 2：只抽取其中有价值的能力

优先可抽取：

- `XhsMediaCrawlerTool` 的设计思路
- `MediaCrawler` 作为第三方依赖的集成方式
- `LarkCliTool` 的封装逻辑

抽取时应迁移到当前主线结构：

- `modules/orchestration/runtime/tools/`
- 或 `modules/data_ingest/` 下面的 connector / tool 体系

### 建议 3：把它定义为“数据接入参考分支”

更准确的定位是：

- 这个分支提供了数据采集方向的实验成果
- 尤其是小红书抓取和外部协作工具能力
- 但不提供当前原型落地所需的产品层实现

## 7. 最终判断

`feat/data` 的价值结论如下：

- 对当前原型目标的价值：低到中
- 对数据接入模块的价值：中到高
- 对当前正式主线的可直接合并性：低
- 推荐策略：只做 selective cherry-pick / 设计迁移，不做整分支合并

一句话总结：

`feat/data` 不是在补“产品”，而是在补“抓取工具和外部工具接入”；它可以为后续数据接入方案提供素材，但不能解决我们当前最核心的原型落地缺口。
