# feat/data 迁移与整合计划

## 1. feat/data 分支新增功能点与业务逻辑分析
- **新增功能点**：
  1. `XhsMediaCrawlerTool`：支持小红书 detail/search 模式的数据抓取，支持输出多种格式，基于 `uv` 运行本地的 `MediaCrawler`。
  2. `LarkCliTool`：基于本地 `lark-cli`，支持飞书消息、日历、文档、任务等操作。
  3. `third_party/MediaCrawler`：完整引入了第三方爬虫引擎，支持多平台（小红书、抖音、B站等）。
- **数据模型变更**：
  - 依赖本地文件系统（`data/xhs`）存储抓取结果，没有定义与主线一致的 `DataResult` 或统一中间结果。
  - LarkCliTool 主要通过 CLI 命令行参数和标准输出进行数据交互。
- **接口变更**：
  - 没有新增 API 接口，主要是通过 `BaseTool` 接口规范新增了两个 Tool。
- **旧架构冲突**：
  - `feat/data` 删除了 `apps/`, `modules/`, `shared/`，将代码回退到旧的 `backend/` 结构。
  - 前端回退到了最小联调页。

## 2. 功能迁移映射表
| 旧架构 (feat/data) | 新架构 (dev0.0.1) | 迁移策略 |
| --- | --- | --- |
| `backend/app/tool/xhs_mediacrawler_tool.py` | `modules/orchestration/runtime/tools/xhs_mediacrawler_tool.py` | 迁移代码，兼容新版 Tool 注册方式，补齐输出标准化（转换为 `DataResult`）并打通 Trace。 |
| `backend/app/tool/lark_cli_tool.py` | `modules/orchestration/runtime/tools/lark_cli_tool.py` | 迁移代码，作为增强工具可选接入。 |
| `third_party/MediaCrawler/` | `third_party/MediaCrawler/` | 保留作为 vendor 依赖，在文档中明确环境要求，不强依赖。 |
| `backend/` 其他代码 | - | **丢弃**。禁止回退架构。 |

## 3. 冗余代码与冲突消除
- **丢弃的依赖/代码**：丢弃 `feat/data` 中所有对 `apps/`, `modules/`, `shared/` 的删除操作以及旧 `backend/` 的恢复操作。
- **冲突配置**：主线 `requirements.txt` 和 `uv.lock` 需要与 `MediaCrawler` 的依赖做隔离或可选合并。

## 4. 实施子任务拆解
根据 `implementation_task_breakdown_for_ai.md`，实施阶段分为：
- **Task Group A**: 定义产品层数据契约（资产、市场、后台任务、审计查询）。
- **Task Group B**: 补齐应用资产层（模板持久化、我的应用 API）。
- **Task Group C**: 补齐市场层（发布、安装、去重）。
- **Task Group D**: 补齐审计查询层（任务列表、详情、Trace 扩展）。
- **Task Group E**: 补齐后台任务层（任务模型、调度配置、状态流转）。
- **Task Group F**: 补齐设置与管理层（数据源状态、导出清理）。
- **Task Group G**: 接入数据增强能力（XHS, Lark）。
