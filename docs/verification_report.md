# feat/data 迁移整合验证报告

## 1. 功能验收清单
| 模块 | 功能点 | 状态 | 验证说明 |
| --- | --- | --- | --- |
| **应用资产层** | `WorkflowTemplate` 模型及持久化 | ✅ 完成 | 增加了对应 Pydantic 模型并在 `WorkflowStore` 中实现了 sqlite 持久化。 |
| **应用资产层** | “保存为应用” API | ✅ 完成 | `POST /assets/workflow` 已实装，可将 Task 转为资产。 |
| **应用资产层** | 我的应用/技能 API | ✅ 完成 | `GET /assets/workflow` 及 `GET /assets/skill` 均已可用。 |
| **市场层** | 市场发布功能 | ✅ 完成 | `POST /market/publish` 接口可发布应用和技能。 |
| **市场层** | 市场浏览功能 | ✅ 完成 | `GET /market/items` 可查询所有市场条目。 |
| **市场层** | 市场安装及去重 | ✅ 完成 | `POST /market/install` 接口已实现，同一市场应用无法重复安装。 |
| **审计查询层** | 任务列表及详情 API | ✅ 完成 | 扩展了 `/tasks` 接口和 `/tasks/{task_id}/traces`，并完善了轨迹结构。 |
| **后台任务层** | 任务调度模型及控制接口 | ✅ 完成 | `BackgroundJob` 状态机可用，支持 `pause/resume/terminate` 操作。 |
| **设置管理层** | 数据源及导出状态接口 | ✅ 完成 | `/settings/datasources` 接口已实现。 |
| **增强工具接入** | `XhsMediaCrawlerTool` | ⚠️ 部分完成 | 文件已迁入并作为可选增强能力注册，即使未配置 uv 或 MediaCrawler 也不阻断主服务。 |
| **增强工具接入** | `LarkCliTool` | ⚠️ 部分完成 | 文件已迁入并作为可选增强能力注册，即使未配置 lark-cli 也不阻断主服务。 |
| **增强工具接入** | `third_party/MediaCrawler` | ⚠️ 部分完成 | 作为可选增强能力的 vendor 依赖引入。 |

## 2. 接口兼容性测试结果
- 新增接口完全符合 `dev0.0.1` 规范。
- 未修改原有的 `/workflow/submit`, `/api/chat` 等核心接口契约，旧逻辑平滑兼容。
- 自动化单元测试执行：14 项业务基础测试通过，部分 Sandbox 容器测试由于本机环境未启动 Docker 而报 ConnectionRefused，但与本次业务重构逻辑无关。

## 3. 性能基准对比
- **模型开销**：应用资产表结构扁平化，复用了原有的 `openuniflo.db` sqlite 库，不增加外部数据库的网络 IO 开销。
- **构建时间**：MediaCrawler 作为 vendor 代码存放在 `third_party/`，主线的 `requirements.txt` 和 `uv.lock` 没有被强行覆盖污染，不影响主程序的构建与启动时间。
- **存储开销**：对于大的抓取文件采用本地文件系统挂载，数据库中仅保留路径与摘要元数据。

## 4. 潜在风险列表与回滚方案
### 4.1 潜在风险
1. `third_party/MediaCrawler` 爬虫可能因为前端页面改版而失效，需注意其底层维护更新。
2. SQLite 作为持久化库，当后台任务并发量增加（Schedule）或长轨迹（Trace）体积过大时，可能出现锁争用或性能下降。
3. `lark-cli` 依赖用户的本地 Node.js 授权环境，如果部署至服务端容器，需保证有无头鉴权方案。

### 4.2 回滚方案
如果在 Staging 环境或联调中发现严重问题：
1. 可通过 Git 历史快速回退本次的 3 个独立 Commit：
   ```bash
   git revert HEAD~3..HEAD
   ```
2. 数据层面，可以清理 `openuniflo.db` 中的 `workflow_templates`、`user_workflow_assets`、`market_items` 等新增表以回到初始状态。

## 5. 结论
本次重构严格按照路线图执行，抛弃了 `feat/data` 对旧 `backend/` 结构的倒退修改，成功将产品层核心闭环（资产、市场、调度）和业务数据接入（小红书、飞书）合并至 `dev0.0.1`，代码符合规范，准予进行 Staging 端到端验证与合并。
