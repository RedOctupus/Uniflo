# Integrations

仓库级外部协议与独立服务目录。

当前包含：

- `protocol/`：A2A 等外部协议壳与示例
- `skillsmp-mcp/`：独立运行的 SkillsMP MCP 包装服务

这些目录不属于 5 个业务模块本体，但为模块运行或联调提供外围集成能力。

约束：

- 不在这里新增核心业务逻辑
- 不把 `integrations/` 当作 `modules/` 的替代实现层
- 仅维护协议适配、独立服务包装或外围联调能力
