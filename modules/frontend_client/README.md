# Frontend Client Module

## 目标

负责前端页面、状态管理和 API 对接，把后端能力变成用户可直接使用的产品界面。

对应团队中的“前端 / 客户端模块”负责人。

## 负责范围

- 页面结构
- 组件
- 状态管理
- API 调用封装
- 任务状态和结果展示
- trace 展示

## 不负责

- 不负责平台抓取
- 不负责 workflow 编排本体
- 不负责数据库或 trace store 实现

## 输入 / 输出

### 输入

- `apps/api/main.py` 提供的 HTTP API
- 审计和 workflow 相关结构化结果

### 输出

- 首页 / 输入页 / 结果页 / 轨迹页等 UI
- 用户可见的任务状态、结果和过程展示

## 当前目录说明

- `web/`
  真实前端源码、页面、样式和构建配置

根目录 [frontend](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/frontend) 只是兼容壳，不是实际实现目录。

## 当前实现状态

当前真实前端源码和 Vite 配置已经迁到：

- [modules/frontend_client/web](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/frontend_client/web)

当前默认前端已不再是最小联调页，而是迁入 `feature/FBR-v1` 后的整套聊天式 UI：

- 聊天页
- 工作流与 Skills 页
- 轨迹与审计页
- 后台运行页
- 市场页
- 设置页

MCP 包装服务则在：

- [integrations/skillsmp-mcp](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/integrations/skillsmp-mcp)

## 本模块关注的大功能

相关文档：

- [模块分工](../../docs/architecture/module_ownership.md)
- [详细功能拆解](../../docs/architecture/feature_breakdown_by_module.md)

### 主责大功能

- 前端产品化交互

### 配合大功能

- 跨平台信息采集与整理
- Skill 管理与注册
- 自动补齐缺失 skill
- 自动创建缺失 skill
- 自动工作流编排
- 工作流复用与沉淀
- 在线任务运行
- 调用轨迹与审计
- MCP 接入与自动补齐
- 真实场景验收

### 本模块重点功能点

- 产品交互闭环
  - 负责请求输入、结果展示、trace 展示和任务状态流转。
- workflow 固化确认
  - 负责让用户决定是否把 ad-hoc workflow 沉淀成模板。
- skill / 补齐过程可视化
  - 负责展示“搜索 skill / 安装 skill / 创建 skill / 接入 MCP”等中间状态。
- 前端接口适配
  - 负责消费后端稳定 API，而不依赖内部运行细节。

### 本模块常见工作项

- 增加新场景页面或结果卡片
  - 例如酒店方案、天气建议、比价结果。
- 增加任务流转页面
  - 例如任务状态页、错误页、重试入口。
- 增加 trace 时间线展示
  - 把后台执行过程转成用户可读页面。
- 增加 workflow 确认交互
  - 让用户确认是否保存当前 workflow 模板。
- 增加 skill 管理页
  - 让用户或开发者查看当前能力资产。

## 迁移规则

如果成员之前的代码在旧结构里，按下面规则迁：

- 根 `frontend/src/*`
  迁到 `modules/frontend_client/web/src/*`
- 根 `frontend` 下的配置壳
  原则上保留，不继续承载页面源码

如果你的代码当前在旧前端目录里，请区分：

1. 页面 / 组件 / 样式 / API hook
   迁到 `modules/frontend_client/web`
2. package manager / 兼容脚本
   保留在根 `frontend/`

## 开发约定

- 页面、组件、样式和状态逻辑统一放在 `modules/frontend_client/web`
- 不把真实实现再放回根 `frontend/`
- 文案里不要继续把后端叫作 `backend` 服务壳，统一按 `apps/api` / HTTP API 解释

## 自测方式

前端联调时，推荐直接在真实前端目录启动：

```bash
cd modules/frontend_client/web
npm install
npm run dev
```

兼容壳方式仍可保留：

```bash
cd frontend
npm run dev
```

后端同时运行：

```bash
.venv/bin/python apps/api/main.py
```
