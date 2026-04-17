# Repository Migration Map

| Current Path | Target Path | Module | Notes |
|---|---|---|---|
| `backend/app/data_ingest/` | `modules/data_ingest/core/` | data_ingest | connector、模型、服务 |
| `backend/app/tool/data_ingest_tool.py` | `modules/data_ingest/tools/data_ingest_fetch.py` | data_ingest | 采集 tool |
| `backend/skills/` | `skills/` | data_ingest | 已切换到仓库根目录 |
| `backend/app/skill_library/` | `modules/data_ingest/skill_registry/` | data_ingest | skill 资产扫描与注册 |
| `backend/app/tool/data_processing_tool.py` | `modules/business_logic/tools/normalize.py` | business_logic | 数据归一化 |
| `backend/app/workflow/` | `modules/orchestration/workflow/` | orchestration | 数据 workflow |
| `backend/app/flow/` | `modules/orchestration/planning/` | orchestration | 计划编排 |
| `backend/app/agent/` | `modules/orchestration/agents/` | orchestration | agent 层 |
| `backend/app/tool/` | `modules/orchestration/runtime/tools/` | orchestration | 通用 runtime 工具 |
| `backend/app/skill/` | `modules/orchestration/skill_runtime/` | orchestration | skill engine/parser |
| `backend/app/service/api.py` | `modules/orchestration/api/` | orchestration | 常驻 API |
| `backend/app/service/store.py` | `modules/audit_trace/store/` | audit_trace | task/trace store |
| `backend/main.py` | `apps/agent_cli/main.py` | orchestration | 主 CLI 入口 |
| `backend/run_flow.py` | `apps/workflow_cli/main.py` | orchestration | workflow CLI 入口 |
| `backend/run_mcp.py` | `apps/mcp_cli/main.py` | orchestration | MCP CLI 入口 |
| `backend/run_service.py` | `apps/api/main.py` | orchestration | service 入口 |
| `backend/app/mcp/` | `modules/orchestration/runtime/mcp/` | orchestration | MCP runtime |
| `backend/app/llm.py` | `modules/orchestration/runtime/` | orchestration | LLM runtime |
| `backend/app/config.py` | `shared/config/backend_config.py` | shared | 配置桥接 |
| `backend/app/schema.py` | `shared/schemas/runtime_messages.py` | shared | 通用消息模型 |
| `backend/app/logger.py` | `shared/utils/logger.py` | shared | 日志桥接 |
| `backend/app/exceptions.py` | `shared/utils/exceptions.py` | shared | 公共异常 |
| `backend/app/sandbox/` | `modules/orchestration/runtime/sandbox/` | orchestration | 沙箱能力 |
| `backend/app/daytona/` | `modules/orchestration/runtime/daytona/` | orchestration | Daytona runtime |
| `backend/protocol/a2a/` | `integrations/protocol/a2a/` | integration shell | 仓库级外部协议壳 |
| `frontend/` | `modules/frontend_client/web/` | frontend_client | 保留旧路径，后续迁移 |
| `src/app/src/main.py` | `legacy/src/app/src/main.py` | legacy shell | 已标 legacy |
| `src/app/src/mcp_skillsmp.py` | `legacy/src/app/src/mcp_skillsmp.py` | legacy shell | 已标 legacy |
| `skillsmp-mcp/` | `integrations/skillsmp-mcp/` | integration shell | 外部能力接入服务 |
