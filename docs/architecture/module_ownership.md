# Module Ownership

## Five Modules

1. `modules/data_ingest`
   - 平台 connector、adapter、采集 skill、`DataResult`
2. `modules/business_logic`
   - 清洗、标准化、聚合、排序、结果构建
3. `modules/orchestration`
   - agent/runtime、workflow、task worker、API、skill factory
4. `modules/audit_trace`
   - task/trace store、查询、回放结构
5. `modules/frontend_client`
   - 前端页面、状态管理、API 对接

## Shared

- `shared/` 只放公共 schema、config、utils
- 禁止跨模块直接依赖私有实现

## Runtime Shell

- `apps/` 只放运行入口
- `config/` 只放全局配置
- `tests/` 只放统一测试入口
- 根 `.venv/` 是唯一默认 Python 虚拟环境

## Non-Module Directories

- `frontend/`
  兼容壳；真实前端实现位于 `modules/frontend_client/web`
- `integrations/`
  外部协议与独立集成服务，不承载 5 个核心模块业务逻辑
- `legacy/`
  冻结兼容代码，只读不扩展
- `workspace/`、`logs/`
  运行产物目录，不放源码
