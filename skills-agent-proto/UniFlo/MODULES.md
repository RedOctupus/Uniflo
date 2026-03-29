# UniFlo 模块化目录说明

此文档用于描述当前目录的模块职责边界，帮助快速定位代码，减少“所有文件都堆在一起”的阅读成本。

## 1) 入口层（Entry）

- `main.py`：主入口。
- `run_mcp.py`：MCP 运行入口。
- `run_mcp_server.py`：MCP Server 入口。
- `run_flow.py`：Flow 运行入口。
- `sandbox_main.py`：Sandbox 入口。
- `web_scraper.py`：独立网页抓取入口脚本。

> 约束建议：入口层只负责参数接入、流程编排，不承载业务细节。

## 2) 应用层（Application）

- `app/agent/`：Agent 相关能力。
- `app/flow/`：流程编排。
- `app/llm/`：模型调用和适配。
- `app/schema/`：数据结构定义。
- `app/prompt/`：提示词模板。
- `app/tool/`：工具能力（含搜索、沙箱、可视化等）。
- `app/utils/`：通用工具与日志能力。

> 约束建议：应用层对外暴露清晰接口，内部实现尽量解耦。

## 3) 协议层（Protocol）

- `protocol/`：外部协议/交互适配（如 A2A）。

> 约束建议：协议层与核心业务隔离，避免协议细节渗透到业务实现。

## 4) 配置层（Configuration）

- `config/`：示例配置、MCP 配置模板。
- `requirements.txt`、`requirements-crawl4ai.txt`：依赖定义。
- `setup.py`：打包与安装配置。
- `Dockerfile`：容器化构建配置。

> 约束建议：环境与依赖配置集中管理，不混入业务代码。

## 5) 测试与示例层（Tests & Examples）

- `tests/`：自动化测试。
- `examples/`：使用示例与演示资产。

> 约束建议：测试覆盖核心模块边界；示例与生产代码分离。

## 6) 文档与治理层（Docs & Governance）

- `README*.md`：多语言使用说明。
- `CODE_OF_CONDUCT.md`、`LICENSE`：治理与许可文档。
- `.github/`：协作模板与流程支持。

## 7) 当前整理结果

- 已清理非核心产物文件：`test_output.txt`、`installed_skills_summary.json`。
- 未改动任何 Python 代码逻辑与模块导入关系。

