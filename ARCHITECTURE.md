# 架构说明

本文档先作为 Uniflo 架构文档的目录。后续可以随着模块稳定逐步补充细节、图示和设计约束。

## 目录

1. 项目目标与边界
2. 总体架构
3. Runtime 启动流程
4. Agent Loop
5. 模型供应商与路由
6. 工具系统
7. MCP 集成
8. 技能系统
9. 工作区与文件访问
10. API 服务
11. Web UI
12. 渠道接入
13. 配置系统
14. 数据存储与 DBMS
15. 安全与权限边界
16. 日志、追踪与调试
17. 测试策略
18. 打包与部署
19. 已知限制
20. 后续演进计划

## 当前模块地图

- `uniflo/agent/`：Agent 循环、上下文、记忆与工具调用。
- `uniflo/api/`：HTTP API 服务和 Web UI 后端接口。
- `uniflo/cli/`：命令行入口、初始化、启动和交互式聊天。
- `uniflo/config/`：配置 schema、加载、路径解析。
- `uniflo/channels/`：WebSocket、Telegram、DingTalk、WeCom、Slack 等渠道接入。
- `uniflo/providers/`：模型供应商适配与 OpenAI 兼容接口。
- `uniflo/workspaces/`：工作区、会话和文件访问上下文。
- `uniflo/dbms/`：数据库模型与迁移。
- `web/`：React + Vite 前端。
- `skills/`：技能目录与运行时可发现能力。

## 待补充

- 关键请求链路图。
- Agent Loop 状态机。
- 配置加载优先级。
- Web/API 接口契约。
- 工作区权限模型。
- DBMS 表关系。
- 部署拓扑。
