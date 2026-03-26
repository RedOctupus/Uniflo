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

MCP 包装服务则在：

- [integrations/skillsmp-mcp](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/integrations/skillsmp-mcp)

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

前端联调时：

```bash
cd frontend
npm run dev
```

后端同时运行：

```bash
.venv/bin/python apps/api/main.py
```
